// Acquire exactly the cover used for this cut. Never reads credentials or private configuration.
import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
const root=fileURLToPath(new URL('../../',import.meta.url)), file=path.join(root,'music','cover-154710970.jpg');
const expected='f7b6ebbf048c6ae0ebb627820c331ca2d050b44ebacb906453aa6b13ecf68263';
const hash=b=>createHash('sha256').update(b).digest('hex');
let ready=false;
try{const b=await fs.readFile(file);if(hash(b)!==expected)throw Error('Local cover fingerprint differs. Move it aside before fetching.');ready=true;}catch(e){if(e.code!=='ENOENT')throw e;}
if(!ready){
  const req=url=>fetch(url,{headers:{Referer:'https://music.163.com/'},signal:AbortSignal.timeout(30000)});
  const resp=await req('https://music.163.com/api/v1/album/154710970');if(!resp.ok)throw Error(`Album: ${resp.status}`);
  const j=await resp.json();if(j.album?.id!==154710970 || j.album.name!=='此间')throw Error('Wrong album');
  const u=new URL(j.album.picUrl);if(!/(^|\.)music\.126\.net$/.test(u.hostname))throw Error('Unexpected artwork host');u.protocol='https:';
  const r=await req(u);if(!r.ok)throw Error(`Cover: ${r.status}`);const buf=Buffer.from(await r.arrayBuffer());if(hash(buf)!==expected)throw Error('The official cover has changed; this edition was not silently replaced.');
  await fs.mkdir(path.dirname(file),{recursive:true});await fs.writeFile(file,buf,{flag:'wx'});
}
console.log('Album artwork: verified 154710970 / SHA-256 '+expected.slice(0,12));
const rev='406197b91ff39a93061c2c2eeaee67ddf2ae1f0d',sub=path.join(root,'local-assets','v2','mashanzheng');
const fonts={'MaShanZheng-Regular.ttf':'6d2546bb189c732a8ca29af9e22457b152387d158aa459e4ac2ce1e51788b7fb','OFL.txt':'d7bdb1cee215b689e23c2f95672a6084c790542170648267a55114103d756a08'};
await fs.mkdir(sub,{recursive:true});
for(const [name,pin] of Object.entries(fonts)){
  const dst=path.join(sub,name);try{if(hash(await fs.readFile(dst))!==pin)throw Error(`Font package fingerprint mismatch: ${name}`);continue;}catch(e){if(e.code!=='ENOENT')throw e;}
  const res=await fetch(`https://raw.githubusercontent.com/google/fonts/${rev}/ofl/mashanzheng/${name}`,{signal:AbortSignal.timeout(45000)});if(!res.ok)throw Error(`Font: ${res.status}`);
  const b=Buffer.from(await res.arrayBuffer());if(hash(b)!==pin)throw Error(`Invalid font package: ${name}`);await fs.writeFile(dst,b,{flag:'wx'});
}
console.log('Brush title typeface: verified Ma Shan Zheng / OFL.');
