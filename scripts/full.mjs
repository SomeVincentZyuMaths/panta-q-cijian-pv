// Local v2.2 full-album master. Preview editions and their cut offsets are never touched.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const args = process.argv.slice(2);
const usage = 'Usage: node scripts/full.mjs [--verify-only | --cpu-encoder]';
if (args.length === 1 && ['-h','--help'].includes(args[0])) { console.log(usage); process.exit(0); }
if (args.length > 1 || args.some(a => !['--verify-only', '--cpu-encoder'].includes(a))) throw Error(usage);
const win = process.platform === 'win32';
const repo = fileURLToPath(new URL('../', import.meta.url));
const parent = path.resolve(process.env.PV_TMP || (win ? 'D:/temp/codex/20261203Panta此间' : path.join(os.tmpdir(), 'cijian-pv')));
await fs.mkdir(parent, {recursive:true});
const base = await fs.realpath(parent), root = await fs.realpath(repo), rel = path.relative(root, base);
if (!rel || (!path.isAbsolute(rel) && rel.split(path.sep)[0] !== '..')) throw Error('PV_TMP must be outside the material repository');
const work = await fs.mkdtemp(path.join(base, 'full22-'));
const env = {...process.env, TMP:work, TEMP:work, TMPDIR:work, PYTHONDONTWRITEBYTECODE:'1', PYTHONUTF8:'1'};
if (win && !env.UV_CACHE_DIR) env.UV_CACHE_DIR='D:/cache/uv';
function run(cmd, argv) {
  const r = spawnSync(cmd, argv, {cwd:repo, env, stdio:'inherit', windowsHide:true});
  if (r.error) throw r.error;
  if (r.status !== 0) throw Error(`${path.basename(cmd)} exited ${r.status ?? r.signal}`);
}
try {
  if (!args.includes('--verify-only')) {
    const freeGiB = async p => { const st=await fs.statfs(p); return (st.bavail*st.bsize/2**30).toFixed(1); };
    console.log(`Space available: scratch ${await freeGiB(work)} GiB; project volume ${await freeGiB(repo)} GiB.`);
  }
  run(process.execPath, ['scripts/v2/artwork.mjs']);
  let py = env.PV_PYTHON;
  if (!py) {
    const venv = path.join(work,'venv');
    py = path.join(venv, win ? 'Scripts/python.exe' : 'bin/python');
    run('uv', ['venv','--python','3.12',venv]);
    run('uv', ['pip','install','--python',py,'--index-url','https://pypi.org/simple','-r','scripts/v2.2/full/requirements.txt']);
  }
  run(py, ['-B','-X','utf8','scripts/v2.2/full/master.py','--work',work,
           ...(args.includes('--verify-only') ? ['--verify-only'] : []),
           ...(args.includes('--cpu-encoder') ? ['--encoder','libx264'] : [])]);
} finally {
  const actual = await fs.realpath(work);
  if (path.dirname(actual) !== base || path.basename(actual) !== path.basename(work) || !path.basename(actual).startsWith('full22-')) throw Error('Unsafe scratch path');
  await fs.rm(actual, {recursive:true,force:true,maxRetries:4,retryDelay:350});
}
