"""Full-album source/sample clocks. The 80 s edition and its offsets are not the full edition."""
from hashlib import sha256
import json, subprocess as sp, sys
from pathlib import Path

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];FPS=24;SR=48000;W,H=1920,1080
sys.path[1:1]=[str(HERE.parent),str(HERE.parent.parent/'v2.1'),str(HERE.parent.parent/'v2')]
import film as cover
from flow import Flow
from lettering import Setting
from voice import Span,Line,cast,get_lines

TITLE='此间·云起时-v2.2-全专辑';DEST=ROOT/'output/v2.2'
def read(p):return json.loads(p.read_text('utf8'))
def digest(p):return sha256(p.read_bytes()).hexdigest()
def run(args):return cover.v1.run(args).stdout


def sources():
    album=read(ROOT/'music/album.json');pins=read(ROOT/'scripts/sources.lock.json');v=read(ROOT/'scripts/v2/direction.json');d=read(HERE.parent/'folio.json')['tracks'];ms=album['tracks']
    if not (album['albumId']==pins['albumId']==154710970 and len(ms)==8 and [m['id'] for m in ms]==[s['id'] for s in d]==[s['id'] for s in v['tracks']]):raise ValueError('wrong album/folio')
    for m in ms:
        p=pins['tracks'][str(m['id'])]
        for k,folder,ext in [('audio','music','mp3'),('lrc','lyric','lrc'),('yrc','lyric','yrc')]:
            if p[k] and digest(ROOT/folder/(m['stem']+'.'+ext))!=p[k]:raise ValueError('changed source: '+m['stem']+'.'+ext)
    src=ROOT/'music/cover-154710970.jpg'
    if digest(src)!=v['coverSha256']:raise ValueError('cover changed')
    return ms,[a|b for a,b in zip(v['tracks'],d)],src


def clocks(samples, fps=FPS):
    pos=0;out=[]
    for n in samples:
        begin=pos;pos+=n;f0=(fps*begin+SR-1)//SR;f1=(fps*pos+SR-1)//SR
        out.append(dict(start=begin,samples=n,frame=f0,frames=f1-f0))
    return out


def audio(work,ms,fps=FPS):
    pcm=work/'album.s24';ns=[]
    with pcm.open('wb') as dest:
        for m in ms:
            before=dest.tell()
            with sp.Popen(['ffmpeg','-v','error','-nostdin','-i',str(ROOT/'music'/(m['stem']+'.mp3')),'-map','0:a:0','-ar',str(SR),'-ac','2','-c:a','pcm_s24le','-f','s24le','pipe:1'],stdout=sp.PIPE) as dec:
                while block:=dec.stdout.read(1024*1024):dest.write(block)
                if dec.wait():raise RuntimeError('audio decode failed: '+m['name'])
            size=dest.tell()-before;n=size//6
            if size%6 or abs(n/SR-m['duration'])>1:raise ValueError('decoded length mismatch')
            ns.append(n)
    run(['ffmpeg','-v','error','-nostdin','-y','-f','s24le','-ar',str(SR),'-ac','2','-i',pcm,'-c:a','aac','-b:a','256k','-movie_timescale',str(SR),'-movflags','+faststart',work/'audio.m4a']);pcm.unlink()
    return clocks(ns,fps)


class FullFlow(Flow):
    def __init__(self,i,m,art,duration,*,credit_builder=cast):
        lyric=ROOT/'lyric';Setting.__init__(self,i,m,art,{'start':0},lyric);self.footer=credit_builder(i,m['artists'])
        if m['yrc']:self.timeline=get_lines(self.ink,m,lyric,0,duration)
        else:
            g=read(HERE/'butterfly-timing.json');rows={r['lrcMs']:r for r in g['lines']};self.timeline=[]
            if (g['trackId'],g['audioSha256'],g['lrcSha256'])!=(m['id'],m['sha256'],digest(lyric/(m['stem']+'.lrc'))):raise ValueError('unmatched full word timing')
            for j,(t,_,txt,_) in enumerate(self.ink.entries):
                r=rows.pop(round(t*1000));e=[*r['onsetsMs'],r['offMs']]
                if len(e)!=len(txt)+1 or any(a>=b for a,b in zip(e,e[1:])):raise ValueError(f'bad syllable clock at {t}')
                self.timeline.append(Line(j,tuple(Span(a,b,n,n+1) for n,(a,b) in enumerate(zip(e,e[1:])))))
            if rows:raise ValueError('timings without matching text')
        self.show=[];prev=-1000000
        for l in self.timeline:
            a=l.words[0].start
            if a<prev:raise ValueError('overlapping sung lines: '+m['stem'])
            self.show.append(min(a,max(a-190,prev)));prev=l.words[-1].end
        if prev>duration*1000+80:raise ValueError('word clock after end of recording')


def chapters(work,ms,plan):
    parts=[';FFMETADATA1','title=此间 · 云起时（v2.2 全专辑）','album=此间','artist=Panta.Q 郭曲','comment=非官方视觉习作 / 八首完整原版录音 / v2.2']
    for i,(m,c) in enumerate(zip(ms,plan)):
        parts+=['[CHAPTER]',f'TIMEBASE=1/{SR}',f'START={c["start"]}',f'END={c["start"]+c["samples"]}',f'title={i+1:02} · {m["name"]}']
    p=work/'chapters.ffmeta';p.write_text('\n'.join(parts)+'\n','utf8');return p
