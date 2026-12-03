"""Project v3.3 directly onto the original moving landscapes. No pre-encoded picture is composited."""
import argparse
from pathlib import Path

import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw

from inner import Margin, ROOT, font, pages_for
from score import FPS,H,SR,W,FullFlow,clocks,cover,sources
from master import render, publish
from projector import Projector
import objects, pigment

DEST=ROOT/'output/v3.3'; TITLE='此间·云起时-v3.3-全专辑'
META={'title':'此间 · 云起时（v3.3 全专辑 · 随曲手记）','comment':'非官方视觉习作 / 八曲原版录音 / 网易云音乐《此间》专辑介绍原文（2022） / v3.3'}


def jpeg(im,dest):
    dest.parent.mkdir(exist_ok=True,parents=True)
    im.convert('RGB').save(dest,'JPEG',quality=96,subsampling=0,optimize=True)


def proof(work):
    ms,vs,art=sources();cover.cv.setNumThreads(2)
    cs=clocks([round(m['duration']*SR) for m in ms]); src=np.asarray(Image.open(art).convert('RGB'))
    paper=pigment.gesso(src);objects.configure(src);ctx=gl.create_standalone_context(require=330)
    pictures=[]; files=[]
    try:
        for i,(m,v,c) in enumerate(zip(ms,vs,cs)):
            duration=c['samples']/SR; s=FullFlow(i,m,v,duration)
            if i not in (1,3):pages_for(i,m,s,duration);continue
            proj=Projector(ctx,src,paper,v,i,s); layer=Margin(ctx,i,m,s,duration)
            try:
                n=round((c['start']/SR+duration-7)*FPS);t=(n*(SR//FPS)-c['start'])/SR
                raw=proj.render(t,duration,overlay=layer);frame=av.VideoFrame.from_numpy_buffer(np.frombuffer(raw,np.uint8).reshape(H*3//2,W),format='yuv420p')
                frame.colorspace=frame.color_range=1;im=frame.to_image();pictures.append(im.resize((640,360),Image.Resampling.LANCZOS))
                name=f'{i+1:02}-{m["name"]}-曲末排字.jpg';jpeg(im,work/name);files.append(name)
                p=layer.pages[0];print(f'Proof: {p.key}: {p.size}px, {len(p.rows)} lines, original title untouched',flush=True)
            finally:layer.close();proj.close();s.layout.cache_clear()
    finally:ctx.release()
    phone=Image.new('RGB',(640,796),(236,237,229));d=ImageDraw.Draw(phone)
    for j,(im,label) in enumerate(zip(pictures,['02  /  最长曲记 · 三列竖题','04  /  混排 · Sara Sissa / Homesick'])):
        y=j*398;d.text((18,y+21),label,font=font(17),fill=(62,77,75),anchor='lm');phone.paste(im,(0,y+38))
    name='手机横屏-640px.jpg';jpeg(phone,work/name);files.append(name)
    dest=DEST/'校样';dest.mkdir(parents=True,exist_ok=True)
    for name in files:publish(work/name,dest/name)
    print(dest,flush=True)


def main():
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--work',required=True,type=Path)
    a.add_argument('--step',choices=['proof','render','finish','verify','all'],default='all');a.add_argument('--encoder',choices=['auto','libx264','h264_nvenc'],default='auto')
    q=a.parse_args();w=q.work;w.mkdir(parents=True,exist_ok=True)
    if q.step=='proof':proof(w);return
    if q.step in ('all','render'):render(w,q.encoder,layer_factory=Margin,metadata=META)
    if q.step=='render':return
    from audit33 import accept
    movie=DEST/(TITLE+'.mp4') if q.step=='verify' else w/'master.mp4'; products=accept(movie,w)
    if q.step!='verify':
        DEST.mkdir(parents=True,exist_ok=True)
        for rel in products:
            out=DEST/rel;out.parent.mkdir(parents=True,exist_ok=True);publish(w/rel,out)
        publish(movie,DEST/(TITLE+'.mp4'));print('Published:',DEST/(TITLE+'.mp4'),flush=True)


if __name__=='__main__':main()
