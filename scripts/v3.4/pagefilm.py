"""Project the v3.4 inks onto the uncompressed original art; publish only a verified master."""
import argparse
from pathlib import Path
import subprocess as sp

import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw

from ribbon import KITE_FRAME, Score34, bind_layers, wenkai
from inner import Margin
from master import publish, render
from projector import Projector
from score import FPS, H, ROOT, SR, W, FullFlow, clocks, cover, sources
from audit33 import jpg
from verify_full import pcm_args
import objects, pigment

DEST = ROOT/'output/v3.4'; TITLE = '此间·云起时-v3.4-全专辑'
META = {'title':'此间 · 云起时（v3.4 全专辑 · 八色曲程）',
        'comment':'非官方视觉习作 / 八首原版录音 / 随曲手记与八色进度 / v3.4'}


def proof_clock(tracks):
    sizes = []
    for m in tracks:
        with sp.Popen(pcm_args(ROOT/'music'/(m['stem']+'.mp3')), stdout=sp.PIPE) as p:
            count = sum(len(block) for block in iter(lambda:p.stdout.read(1024*1024), b''))
            if p.wait() or count%4 or not count: raise ValueError('Cannot measure '+m['name'])
            sizes.append(count//4)
    return clocks(sizes)


def byline_sheet(pairs):
    crop = (99,945,815,1015); w = crop[2]-crop[0]
    out = Image.new('RGB',(2*w+80,324),(237,236,225)); d = ImageDraw.Draw(out)
    d.text((24,20),'左下角歌手署名   /   原尺寸局部',font=wenkai(29),fill=(46,66,65))
    for col,title in enumerate(('v3.3   西文斜体与中文混排','v3.4   中英文均为霞鹜文楷')):
        d.text((24+col*(w+32),66),title,font=wenkai(22),fill=(98,88,77))
    for row,(name,old,new) in enumerate(pairs):
        y=106+row*103
        d.text((25,y),name,font=wenkai(19),fill=(80,94,92))
        for col,im in enumerate((old,new)): out.paste(im.crop(crop),(24+col*(w+32),y+26))
    return out


def proof(work):
    tracks, views, art = sources(); plan = proof_clock(tracks)
    cover.cv.setNumThreads(2); src = np.asarray(Image.open(art).convert('RGB'))
    paper = pigment.gesso(src); objects.configure(src); ctx = gl.create_standalone_context(require=330)
    pairs=[]; make_layer = bind_layers(plan)
    try:
        for i,n in ((3,plan[3]['frame']+20*FPS),(4,KITE_FRAME)):
            c,m,v=plan[i],tracks[i],views[i]; duration=c['samples']/SR
            t=(n*(SR//FPS)-c['start'])/SR; assert 0<t<duration
            shots=[]
            for score_class,layer_class in ((FullFlow,Margin),(Score34,make_layer)):
                score=score_class(i,m,v,duration); proj=Projector(ctx,src,paper,v,i,score)
                layer=layer_class(ctx,i,m,score,duration)
                try:
                    data=proj.render(t,duration,overlay=layer)
                    f=av.VideoFrame.from_numpy_buffer(np.frombuffer(data,np.uint8).reshape(H*3//2,W),format='yuv420p')
                    f.colorspace=f.color_range=1; shots.append(f.to_image())
                finally: layer.close(); proj.close(); score.layout.cache_clear()
            pairs.append((m['name'],*shots))
    finally: ctx.release()
    names=['16分48秒-原画校样.jpg','歌手署名-新旧原尺寸对照.png']
    jpg(pairs[-1][-1],work/names[0]); byline_sheet(pairs).save(work/names[1])
    dest=DEST/'校样'; dest.mkdir(parents=True,exist_ok=True)
    for name in names: publish(work/name,dest/name)
    print('Layout proofs:',dest,flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--work',required=True,type=Path)
    p.add_argument('--step',choices=['proof','render','finish','verify','all'],default='all')
    p.add_argument('--encoder',choices=['auto','libx264','h264_nvenc'],default='auto')
    opt=p.parse_args(); work=opt.work.resolve(); work.mkdir(parents=True,exist_ok=True)
    if opt.step=='proof': proof(work); return
    if opt.step in ('render','all'):
        render(work,opt.encoder,score_factory=Score34,album_layers=bind_layers,metadata=META)
    if opt.step=='render': return
    from audit34 import accept
    movie=DEST/(TITLE+'.mp4') if opt.step=='verify' else work/'master.mp4'
    products=accept(movie,work,make_clip=opt.step!='verify')
    if opt.step!='verify':
        for rel in products:
            dst=DEST/rel; dst.parent.mkdir(parents=True,exist_ok=True); publish(work/rel,dst)
        publish(movie,DEST/(TITLE+'.mp4')); print('Published:', DEST/(TITLE+'.mp4'),flush=True)


if __name__=='__main__': main()
