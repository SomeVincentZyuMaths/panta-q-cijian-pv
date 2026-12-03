// Independent offline audit: hashes, timed lyrics, chapters, and the eight actual sound excerpts.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import assert from 'node:assert/strict';
import { edition } from './versions.mjs';

const root=fileURLToPath(new URL('../',import.meta.url)), at=(...x)=>path.join(root,...x);
const rd=(...x)=>JSON.parse(fs.readFileSync(at(...x),'utf8'));
const album=rd('music','album.json'), ed=rd('scripts','v1','edition.json'), pins=rd('scripts','sources.lock.json');
const sec=ed.secondsPerTrack*ed.tracks.length,sr=8000;
const version=edition(), film=at(version.movie(sec));
function probe(f){return JSON.parse(execFileSync('ffprobe',['-v','error','-show_streams','-show_format','-show_chapters','-of','json',f],{encoding:'utf8'}));}
function excerpt(file,start){
  const b=execFileSync('ffmpeg',['-v','error','-nostdin','-ss',start.toFixed(6),'-i',file,'-map','0:a:0','-t','2.8','-ac','1','-ar',String(sr),'-f','f32le','pipe:1']);
  assert(b.length>=sr*4*2.7,'short audio excerpt');return new Float32Array(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength));
}
function match(x,y){
  let best=-2,lag=0;const len=Math.min(x.length,y.length)-720;
  for(let k=-480;k<=480;k++){
    let dot=0,l=0,r=0;
    for(let j=720;j<len;j+=5){const a=x[j],b=y[j+k];dot+=a*b;l+=a*a;r+=b*b;}
    const score=dot/Math.max(1e-16,Math.sqrt(l*r));if(score>best){best=score;lag=k;}
  }
  return [best,lag/sr];
}
const v=probe(film);const video=v.streams.find(s=>s.codec_type==='video'),audio=v.streams.find(s=>s.codec_type==='audio');
assert.equal(album.albumId,ed.albumId);assert.equal(album.tracks.length,8);assert.equal(v.chapters.length,8);
assert.deepEqual([video.codec_name,video.width,video.height,+video.nb_frames],[ 'h264',1920,1080,sec*ed.fps]);
assert.deepEqual([audio.codec_name,+audio.sample_rate,audio.channels],['aac',48000,2]);assert(Math.abs(+audio.duration-sec)<.04);assert(Math.abs(+video.duration-sec)<.001);
let nYrc=0;
for(const [i,m] of album.tracks.entries()){
  const s=ed.tracks[i];assert.equal(m.id,s.id);assert.equal(m.no,i+1);assert.equal(v.chapters[i].tags.title,`${String(i+1).padStart(2,'0')} · ${m.name}`);
  assert(Math.abs(+v.chapters[i].start_time-i*ed.secondsPerTrack)<.002);assert(Math.abs(+v.chapters[i].end_time-(i+1)*ed.secondsPerTrack)<.002);
  const f=at('music',m.stem+'.mp3');const pin=pins.tracks[m.id];const hash=p=>createHash('sha256').update(fs.readFileSync(p)).digest('hex');
  assert.equal(hash(f),m.sha256);assert.equal(m.sha256,pin.audio);assert.equal(hash(at('lyric',m.stem+'.lrc')),pin.lrc);
  assert(Math.abs(+probe(f).format.duration-m.durationMs/1000)<1.5);assert(/\[\d+:\d+/.test(fs.readFileSync(at('lyric',m.stem+'.lrc'),'utf8')));
  assert.equal(!!m.yrc,!!pin.yrc);if(m.yrc){assert.equal(hash(at('lyric',m.stem+'.yrc')),pin.yrc);assert(/\[\d+,\d+\]\(\d+,\d+,/.test(fs.readFileSync(at('lyric',m.stem+'.yrc'),'utf8')));nYrc++;}
  const off=Math.min(3,ed.secondsPerTrack*.3);const [r,lag]=match(excerpt(f,s.start+off),excerpt(film,i*ed.secondsPerTrack+off));
  assert(r>.90 && Math.abs(lag)<=1/ed.fps,`${m.name}: wrong/unsynced audio: r=${r}, lag=${lag}s`);
  console.log(`${m.stem}: SHA256 OK | excerpt r=${r.toFixed(4)} | lag ${(lag*1000).toFixed(1)} ms`);
}
console.log(`OK: 8 full MP3s, 8 LRC, ${nYrc} YRC; ${sec} seconds, 8 original excerpts in the right order.`);
if(version.id==='v2.1') {
  const side=s=>at('output','v2.1','此间·云起时-v2.1-'+s);
  for(const [name,w,h] of [['主视觉.jpg',1920,1080],['八帧一览.jpg',1820,2162],['逐字细看.jpg',1050,442]]) {
    const pic=probe(side(name)).streams[0];assert.deepEqual([pic.codec_name,pic.width,pic.height],['mjpeg',w,h]);
  }
  const close=side('动作近看.mp4'), demo=probe(close), s=demo.streams[0], duration=Math.min(8,ed.secondsPerTrack-1.4);
  assert.equal(demo.streams.length,1);assert.deepEqual([s.codec_name,s.width,s.height,+s.nb_frames],['h264',1280,720,Math.round(ed.fps*duration)]);
  assert(Math.abs(+s.duration-duration)<.001);execFileSync('ffmpeg',['-v','error','-nostdin','-xerror','-i',close,'-map','0:v:0','-f','null','-']);
  console.log(`OK: three decoded preview-image headers; ${duration}s silent native-speed motion close-up decodes.`);
}
if(version.id==='v2.2') {
  const side=s=>at('output',version.id,`此间·云起时-${version.id}-${s}`);
  function decode(file,maps){execFileSync('ffmpeg',['-v','error','-nostdin','-xerror','-i',file,...maps.flatMap(m=>['-map',m]),'-f','null','-']);}
  for(const [name,w,h] of [['主视觉.jpg',1920,1080],['八帧一览.jpg',1820,2162],['逐字六帧.jpg',1176,548]]) {
    const pic=probe(side(name)).streams[0];assert.deepEqual([pic.codec_name,pic.width,pic.height],['mjpeg',w,h]);decode(side(name),['0:v:0']);
  }
  const close=side('逐字近看.mp4'), meta=probe(close), vid=meta.streams.find(s=>s.codec_type==='video'), snd=meta.streams.find(s=>s.codec_type==='audio');
  const start=11.25,dur=8;assert(vid && snd);assert.equal(meta.chapters.length,0);
  assert.deepEqual([vid.codec_name,vid.width,vid.height,+vid.nb_frames,vid.avg_frame_rate],['h264',1280,540,ed.fps*dur,`${ed.fps}/1`]);
  assert.deepEqual([snd.codec_name,+snd.sample_rate,snd.channels],['aac',48000,2]);assert(Math.abs(+vid.duration-dur)<.001 && Math.abs(+snd.duration-dur)<.04);
  decode(film,['0:v:0','0:a:0']);decode(close,['0:v:0','0:a:0']);
  for(const off of [.625,4.375]) {
    const [r,lag]=match(excerpt(film,start+off),excerpt(close,off));assert(r>.97 && Math.abs(lag)<.012,`Close-up audio mismatch: ${r} / ${lag}`);
  }
  // A plausible soundtrack is not enough: the enlarged glyphs must be the same sung frame as the master.
  function glyph(file,t,crop){return execFileSync('ffmpeg',['-v','error','-nostdin','-ss',String(t-.18/ed.fps),'-i',file,'-map','0:v:0','-frames:v','1','-vf',`crop=${crop},scale=300:58:flags=area,format=gray`,'-f','rawvideo','pipe:1']);}
  for(const t of [.5,3.25,6.5]){
    const a=glyph(film,start+t,'600:116:94:781'),b=glyph(close,t,'1184:228:48:296');let total=0,count=0;
    assert.equal(a.length,300*58);assert.equal(b.length,a.length);
    for(let i=0;i<a.length;i++)if(a[i]<165){total+=Math.abs(a[i]-b[i]);count++;}
    assert(count>60 && total/count<17,`Close-up glyph crop mismatch at +${t}s`);
  }
  console.log('OK: master and 8s close-up fully decode; enlarged glyph crops and stereo audio match the same native-speed master excerpt; three JPEGs decode.');
}
