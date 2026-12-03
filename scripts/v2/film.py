"""Offline second cut; shares audio and exact musical timecodes with v1, never its artwork."""
import argparse
from functools import lru_cache
import hashlib
import io
import json
import math
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw

HERE=Path(__file__).resolve().parent;sys.path.insert(1,str(HERE.parent/'v1'))
import render as v1
import objects
import pigment
from lettering import Setting,album_mark,brush,font,INK,SECOND

ROOT=HERE.parents[1];OUT=ROOT/'output/v2'
MOVIE='此间·云起时-v2-80秒样片.mp4';HERO='此间·云起时-v2-主视觉.jpg';BOARD='此间·云起时-v2-八帧一览.jpg'


def smooth(x):
    x=min(1,max(0,x));return x*x*(3-2*x)


class Film:
    typesetter=Setting
    version='V2'
    def __init__(self):
        _,self.meta,self.cuts,self.dt,self.fade,self.fps=v1.load();direction=json.loads((HERE/'direction.json').read_text('utf8'));self.art=direction['tracks']
        if [a['id'] for a in self.art]!=[s['id'] for s in self.cuts]:raise ValueError('v2 art and musical edition do not match')
        cover=ROOT/'music/cover-154710970.jpg';blob=cover.read_bytes()
        if hashlib.sha256(blob).hexdigest()!=direction['coverSha256']:raise ValueError('Source cover mismatch; run artwork.mjs')
        self.src=np.asarray(Image.open(io.BytesIO(blob)).convert('RGB'));self.paper=pigment.gesso(self.src);objects.configure(self.src)
        self.types=[self.typesetter(i,m,d,s,ROOT/'lyric') for i,(m,d,s) in enumerate(zip(self.meta,self.art,self.cuts))];self.n=len(self.art)

    @lru_cache(maxsize=2)
    def plate(self,i):return pigment.Painting(self.src,self.paper,i,self.art[i])

    def image(self,i,g):
        local=g-i*self.dt;im=self.plate(i).frame(local,self.dt);objects.render(im,i,self.art[i],local);return im

    def frame(self,t):
        edge=math.floor(t/self.dt+.5);u=(t-edge*self.dt+self.fade/2)/self.fade
        if 0<edge<self.n and 0<=u<1:
            a=self.image(edge-1,t);b=self.image(edge,t);out=pigment.crossing(a,b,smooth(u));old=u<.5;i=edge-1 if old else edge;strength=smooth(1-2*u if old else 2*u-1)
        else:
            i=min(self.n-1,int(t/self.dt));out=self.image(i,t);strength=1
        self.types[i].letters(out,t-i*self.dt,strength);album_mark(out);return out


def contact(images,version='V2'):
    w,h,margin,gap,top,foot=864,486,36,20,118,40
    result=Image.new('RGB',(2*w+2*margin+gap,top+4*h+3*gap+foot),(233,237,235));d=ImageDraw.Draw(result)
    d.text((margin,77),'此间',font=brush(65),anchor='ls',fill=INK);d.line((margin+155,57,margin+205,57),fill=(110,130,129),width=1)
    d.text((margin+230,72),'云起时',font=font('serif',35),anchor='ls',fill=INK)
    d.text((result.width-margin,69),'PANTA.Q    /    八曲分镜    /    '+version,font=font('sans',23),anchor='rs',fill=SECOND)
    for i,im in enumerate(images):result.paste(im.resize((w,h),Image.Resampling.LANCZOS),(margin+(i%2)*(w+gap),top+(i//2)*(h+gap)))
    return result


def save_jpg(im,file):im.save(file,'JPEG',quality=94,subsampling=0,optimize=True)


def still_time(movie,t):
    raw=v1.run(['ffmpeg','-v','error','-nostdin','-ss',f'{t:.4f}','-i',movie,'-map','0:v:0','-frames:v','1','-c:v','png','-f','image2pipe','pipe:1']).stdout
    with Image.open(io.BytesIO(raw)) as im:return im.convert('RGB')


def encode(p,work):
    wav=v1.audio_mix(work,p.meta,p.cuts,p.dt,p.fade);chap=v1.chapters(work,p.meta,p.dt);out=work/'v2.mp4';n=round(p.n*p.dt*p.fps);log=work/'ffmpeg.log'
    args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1920x1080','-r',str(p.fps),'-i','pipe:0','-i',str(wav),'-f','ffmetadata','-i',str(chap),'-map','0:v:0','-map','1:a:0','-map_metadata','2','-map_chapters','2','-metadata','title=此间 · 云起时 / '+p.version,'-metadata','comment=非官方视觉习作。画面取材于《此间》专辑封面。','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','fast','-crf','17','-threads:v','6','-g',str(p.fps*2),'-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart',str(out)]
    with log.open('wb') as error:
        proc=sp.Popen(args,stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=error)
        try:
            for f in range(n):
                if f%round(p.dt*p.fps)==0:print(f'{p.version}: rendering {1+int(f/(p.dt*p.fps)):02d} / {p.n:02d}',flush=True)
                proc.stdin.write(p.frame(f/p.fps).tobytes())
            proc.stdin.close();rc=proc.wait()
        except BaseException:
            if proc.poll() is None:proc.kill()
            proc.wait();msg=log.read_text('utf8','replace').strip()
            if msg:print(msg[-2200:],file=sys.stderr)
            raise
    if rc:raise RuntimeError(log.read_text('utf8','replace')[-2200:])
    return out


def main():
    a=argparse.ArgumentParser();a.add_argument('--work',type=Path,required=True);a.add_argument('--out',type=Path,default=OUT);a.add_argument('--proof',type=Path,help='Quick pre-encode art proof, no audio or movie');q=a.parse_args()
    cv.setNumThreads(3);film=Film();times=[i*film.dt+min(d['still'],film.dt*.85) for i,d in enumerate(film.art)]
    if q.proof:
        q.proof.mkdir(parents=True,exist_ok=True);images=[film.frame(t) for t in times];save_jpg(contact(images),q.proof/'study-board.jpg');save_jpg(images[1],q.proof/'study-hero.jpg');return
    q.work.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cloud-cut-',dir=q.work) as temp:
        w=Path(temp);movie=encode(film,w);v1.verify(movie,film.meta,film.dt,film.fps)
        # Both previews come from the release bitstream, not a more flattering mockup.
        images=[still_time(movie,t) for t in times];save_jpg(contact(images),w/'boards.jpg');save_jpg(images[1],w/'hero.jpg');q.out.mkdir(parents=True,exist_ok=True)
        name=MOVIE.replace('80秒',f'{film.n*film.dt:g}秒');
        for src,dst in [(movie,name),(w/'boards.jpg',BOARD),(w/'hero.jpg',HERO)]:v1.deliver(src,q.out/dst);print(q.out/dst,flush=True)


if __name__=='__main__':main()
