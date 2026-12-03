// Node 22+, ffprobe. Uses only NetEase's first-party, anonymous album/lyric/player service.
import fs from 'node:fs/promises';
import { createReadStream, createWriteStream } from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';

const ROOT = fileURLToPath(new URL('../', import.meta.url));
const AID = 154710970;
const LOCK = JSON.parse(await fs.readFile(new URL('./sources.lock.json',import.meta.url),'utf8'));
const IDS = [2004691643,1997223350,2002635943,2004692647,2004690833,2004693685,1999621732,2004693959];
const HOST = 'https://music.163.com';
const headers = { Referer: HOST + '/', Accept: '*/*' };
const scratch = process.env.PV_TMP || (process.platform === 'win32' ? 'D:/temp/codex/20261203Panta此间' : path.join(os.tmpdir(), 'cijian-pv'));
const music = path.join(ROOT, 'music'), lyric = path.join(ROOT, 'lyric');
const wait = ms => new Promise(r => setTimeout(r, ms));
const exists = async p => {try{await fs.access(p);return true;}catch(e){if(e.code==='ENOENT')return false;throw e;}};

async function get(url) {
  for(let i=0;;i++) {
    let r;
    try { r = await fetch(url, {headers, signal: AbortSignal.timeout(60000)}); }
    catch(e) { if(i<2){await wait(600*(i+1));continue;} throw e; }
    if(r.ok) return r;
    await r.body?.cancel();
    if(i<2 && [502,503,504].includes(r.status)){await wait(1000*(i+1));continue;}
    throw Error(`HTTP ${r.status} from ${new URL(url).hostname}`);
  }
}
async function api(route, fields={}) {
  const u = new URL(route, HOST); for(const [k,v] of Object.entries(fields)) u.searchParams.set(k,v);
  const j = await (await get(u)).json(); if(Number(j.code)!==200) throw Error(`${route}: service code ${j.code}`);
  return j;
}
function probe(p, expected) {
  const d = JSON.parse(execFileSync('ffprobe',['-v','error','-show_entries','format=duration:stream=codec_name,codec_type,bit_rate','-of','json',p],{encoding:'utf8'}));
  const sec = Number(d.format?.duration), a=d.streams?.find(s=>s.codec_type==='audio');
  if(!a || a.codec_name!=='mp3' || !Number.isFinite(sec) || Math.abs(sec-expected/1000)>1.5) throw Error(`not a full matching MP3: ${p} (got ${sec}s; expected ${expected/1000}s)`);
  return {duration:sec, bitrate:Number(a.bit_rate)||null};
}
async function digest(p, algo) {const h=createHash(algo);for await(const buf of createReadStream(p))h.update(buf);return h.digest('hex');}
async function install(tmp, dst) {
  // The default scratch and project share D:. EXDEV is possible on other machines.
  try{await fs.rename(tmp,dst);}catch(e){if(e.code!=='EXDEV')throw e;await fs.copyFile(tmp,dst);await fs.unlink(tmp);}
}
async function putText(tmpDir,dst,s) {
  const t=path.join(tmpDir,path.basename(dst));await fs.writeFile(t,s.replace(/\r\n/g,'\n'),'utf8');await install(t,dst);
}
async function audio(tmpDir, song, file, expected) {
  if(await exists(file)) {
    const info=probe(file,song.dt);
    if((await digest(file,'sha256'))!==expected)throw Error(`Existing file differs from sources.lock.json: ${file}; move it aside before re-downloading.`);
    return info;
  }
  const j=await api('/api/song/enhance/player/url/v1',{ids:JSON.stringify([song.id]),level:'standard',encodeType:'mp3'});
  const a=j.data?.find(v=>v.id===song.id);
  if(!a?.url || Number(a.code)!==200 || a.freeTrialInfo || a.type?.toLowerCase()!=='mp3') throw Error(`NetEase did not offer a complete standard MP3 for ${song.name}; no preview or substitute was saved.`);
  const url=new URL(a.url);
  if(!['https:','http:'].includes(url.protocol)||!/(^|\.)(music\.126\.net|music\.163\.com)$/.test(url.hostname))throw Error('Unexpected audio host');
  url.protocol='https:';
  const t=path.join(tmpDir,`${song.id}.mp3`), r=await get(url); await pipeline(Readable.fromWeb(r.body),createWriteStream(t));
  const size=(await fs.stat(t)).size;if(a.size>0 && size!==a.size) throw Error(`size mismatch for ${song.id}`);
  if(/^[0-9a-f]{32}$/i.test(a.md5||'') && (await digest(t,'md5'))!==a.md5.toLowerCase())throw Error(`MD5 mismatch for ${song.id}`);
  if((await digest(t,'sha256'))!==expected)throw Error(`Official audio differs from the pinned first cut: ${song.name}`);
  const meta=probe(t,song.dt); await install(t,file); return meta;
}
async function main() {
  await Promise.all([music,lyric,scratch].map(p=>fs.mkdir(p,{recursive:true})));
  const parent=await fs.realpath(scratch), run=await fs.mkdtemp(path.join(parent,'fetch-'));
  try {
    if(LOCK.albumId!==AID)throw Error('Wrong source lock');
    const a=await api(`/api/v1/album/${AID}`);if(a.album?.id!==AID || a.album.name!=='此间')throw Error('Album mismatch');
    const rows=[];
    for(const [i,id] of IDS.entries()) {
      const s=a.songs.find(t=>t.id===id);if(!s || Number(s.no)!==i+1 || /伴奏/.test(s.name))throw Error(`Edition mismatch at track ${i+1}`);
      const stem=`${String(i+1).padStart(2,'0')} - ${s.name.replace(/[<>:"/\\|?*]/g,'_')}`;
      const file=path.join(music,stem+'.mp3'), lfile=path.join(lyric,stem+'.lrc');
      const j=await api('/api/song/lyric/v1',{id,cp:false,lv:-1,kv:-1,tv:-1,rv:-1,yv:-1,ytv:-1,yrv:-1});
      const pin=LOCK.tracks[id];if(!pin)throw Error(`Missing source lock for ${id}`);
      const lrc=j.lrc?.lyric, yrc=pin.yrc?j.yrc?.lyric:null;
      if(!lrc?.match(/\[\d+:\d+/) && !j.pureMusic && !j.nolyric)throw Error(`No timed LRC for ${s.name}`);
      for(const [ext,text] of [['lrc',lrc],['yrc',yrc]]){
        const h=text?createHash('sha256').update(text.replace(/\r\n/g,'\n'),'utf8').digest('hex'):null;
        if(h!==pin[ext])throw Error(`Official ${ext.toUpperCase()} differs from the pinned first cut: ${s.name}; local lyrics were not replaced.`);
      }
      if(lrc)await putText(run,lfile,lrc);if(yrc?.match(/\[\d+,\d+\]/))await putText(run,path.join(lyric,stem+'.yrc'),yrc);
      const info=await audio(run,s,file,pin.audio);
      const record={no:i+1,id,name:s.name,artists:s.ar.map(v=>v.name),durationMs:s.dt,stem,...info,sha256:await digest(file,'sha256'),lrc:!!lrc,yrc:!!yrc?.match(/\[\d+,\d+\]/)};
      rows.push(record);console.log(`${stem} | ${info.duration.toFixed(2)}s | ${info.bitrate/1000}k | ${record.lrc?'LRC':'instrumental'}${record.yrc?' + YRC':''}`);
    }
    await putText(run,path.join(music,'album.json'),JSON.stringify({albumId:AID,album:a.album.name,tracks:rows},null,2)+'\n');
    console.log(`OK: ${rows.length} complete tracks; ${(rows.reduce((n,t)=>n+t.durationMs,0)/1000).toFixed(3)} seconds.`);
  } finally {
    const actual=await fs.realpath(run);if(path.dirname(actual)!==parent || !path.basename(actual).startsWith('fetch-'))throw Error('Unsafe temporary path');
    await fs.rm(actual,{recursive:true,force:true});
  }
}
main().catch(e=>{console.error('Fetch failed:',e.message,e.cause?.code||'');process.exitCode=1;});
