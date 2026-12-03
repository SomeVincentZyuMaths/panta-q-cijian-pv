// Shared, isolated environment for the liner-note editions. Historical movies are not render inputs.
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {spawnSync} from 'node:child_process';
import os from 'node:os';
import path from 'node:path';
import {fileURLToPath} from 'node:url';

const root=fileURLToPath(new URL('../',import.meta.url));

async function fontKit(){
  const rev='4becfb4d5cf0c92cfdb60a6e9b504bda43315325',dir=path.join(root,'local-assets/v3.3/lxgw');
  const kit=[['fonts/TTF/LXGWWenKai-Medium.ttf','f4b8a34d1f838fe411540cb7c97b1c384ac9738a876c4104500bc42508b2312a'],['OFL.txt','1a25e35da1031c6c3436fde545bb9cb5aca954e9873afe510c834b8b79bd21a0']];
  const hash=b=>createHash('sha256').update(b).digest('hex');await fs.mkdir(dir,{recursive:true});
  for(const [file,pin] of kit){
    const dest=path.join(dir,path.basename(file));
    try{if(hash(await fs.readFile(dest))!==pin)throw Error('Font kit fingerprint mismatch: '+dest);continue;}catch(e){if(e.code!=='ENOENT')throw e;}
    const u=`https://raw.githubusercontent.com/lxgw/LxgwWenKai/${rev}/${file}`;
    const r=await fetch(u,{signal:AbortSignal.timeout(120000)});if(!r.ok)throw Error(`Font download: ${r.status}`);
    const b=Buffer.from(await r.arrayBuffer());if(hash(b)!==pin)throw Error('Unexpected upstream font contents: '+file);
    await fs.writeFile(dest,b,{flag:'wx'});
  }
}
export async function runNotes(id, args=process.argv.slice(2)) {
  if(!['v3.3','v3.4'].includes(id)) throw Error('Unknown notes edition');
  const usage=`node scripts/${id}/full.mjs [--proof | --verify-only] [--cpu-encoder]`;
  if(args.length===1&&['--help','-h'].includes(args[0])){console.log(usage);return;}
  if(args.some(a=>!['--proof','--verify-only','--cpu-encoder'].includes(a))||new Set(args).size!==args.length||args.includes('--proof')&&args.includes('--verify-only'))throw Error(usage);
  return runArt(id,'scripts/v2.2/full/requirements.txt','pagefilm.py',['--step',args.includes('--proof')?'proof':args.includes('--verify-only')?'verify':'all',...(args.includes('--cpu-encoder')?['--encoder','libx264']:[])]);
}

export async function runCover(args=process.argv.slice(2)) {
  const usage='node scripts/v3.4/cover.mjs  # Render the Bilibili sleeve from the locked artwork; no MP4 or audio needed.';
  if(args.length===1&&['--help','-h'].includes(args[0])){console.log(usage);return;}
  if(args.length)throw Error(usage);
  return runArt('v3.4','scripts/v2/requirements.txt','cover.py',[]);
}

export async function runArt(id,requirements,script,options) {
  const windows=process.platform==='win32';
  const base=path.resolve(process.env.PV_TMP||(windows?'D:/temp/codex/20261203Panta此间':path.join(os.tmpdir(),'cijian-pv')));
  const realRoot=await fs.realpath(root);
  function outsideRepo(p){const rel=path.relative(realRoot,p);if(!rel||(!path.isAbsolute(rel)&&rel.split(path.sep)[0]!=='..'))throw Error('PV_TMP must be outside the material repository');}
  outsideRepo(base);await fs.mkdir(base,{recursive:true});const parent=await fs.realpath(base);outsideRepo(parent);
  const prefix=`notes${id.slice(1).replace('.','')}-`, work=await fs.mkdtemp(path.join(parent,prefix));
  const env={...process.env,TEMP:work,TMP:work,TMPDIR:work,PYTHONDONTWRITEBYTECODE:'1',PYTHONUTF8:'1'};
  if(windows&&!env.UV_CACHE_DIR)env.UV_CACHE_DIR='D:/cache/uv';
  function run(bin,argv){const p=spawnSync(bin,argv,{cwd:root,env,stdio:'inherit',windowsHide:true});if(p.error)throw p.error;if(p.status!==0)throw Error(`${path.basename(bin)} exited ${p.status??p.signal}`);}
  try{
    run(process.execPath,['scripts/v2/artwork.mjs']);await fontKit();
    const st=await fs.statfs(work);console.log(`${id} scratch: ${(st.bavail*st.bsize/2**30).toFixed(1)} GiB free`);
    let py=env.PV_PYTHON;
    if(!py){const v=path.join(work,'venv');py=path.join(v,windows?'Scripts/python.exe':'bin/python');
      run('uv',['venv','--python','3.12',v]);run('uv',['pip','install','--python',py,'--index-url','https://pypi.org/simple','-r',requirements]);}
    run(py,['-B','-X','utf8',`scripts/${id}/${script}`,'--work',work,...options]);
  }finally{
    const actual=await fs.realpath(work);
    if(path.dirname(actual)!==parent||path.basename(actual)!==path.basename(work)||!path.basename(actual).startsWith(prefix))throw Error('Unsafe scratch directory');
    await fs.rm(actual,{recursive:true,force:true,maxRetries:4,retryDelay:300});
  }
}
