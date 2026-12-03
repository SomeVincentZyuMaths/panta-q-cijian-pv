// Rebuild the sample from local music/lyric, with the disposable venv outside the repo.
import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { edition } from './versions.mjs';

const root=fileURLToPath(new URL('../',import.meta.url));
const cut=edition();
const parent=path.resolve(process.env.PV_TMP || (process.platform==='win32'?'D:/temp/codex/20261203Panta此间':path.join(os.tmpdir(),'cijian-pv')));
await fs.mkdir(parent,{recursive:true});const expected=await fs.realpath(parent);const work=await fs.mkdtemp(path.join(expected,'preview-'));
const env={...process.env,TMP:work,TEMP:work,TMPDIR:work,PYTHONDONTWRITEBYTECODE:'1',PYTHONUTF8:'1'};
function run(cmd,args) {
  const r=spawnSync(cmd,args,{cwd:root,env,stdio:'inherit'});
  if(r.error)throw r.error;if(r.status!==0)throw Error(`${path.basename(cmd)} exited ${r.status??r.signal}`);
}
try {
  const venv=path.join(work,'venv'),py=path.join(venv,process.platform==='win32'?'Scripts/python.exe':'bin/python');
  if(cut.id!=='v1')run(process.execPath,[path.join(root,'scripts','v2','artwork.mjs')]);
  run('uv',['venv','--python','3.12',venv]);
  run('uv',['pip','install','--python',py,'--index-url','https://pypi.org/simple','-r',path.join(root,cut.requirements)]);
  run(py,['-B','-X','utf8',path.join(root,cut.renderer),'--work',work]);
} finally {
  // Only our mkdtemp directory may be removed, never PV_TMP or the project itself.
  const actual=await fs.realpath(work);
  if(path.dirname(actual)!==expected || !path.basename(actual).startsWith('preview-'))throw Error('Unsafe temporary path');
  await fs.rm(actual,{recursive:true,force:true,maxRetries:4,retryDelay:300});
}
