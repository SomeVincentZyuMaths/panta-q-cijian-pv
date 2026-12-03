"""An album-wide landscape sleeve. Recompose the pinned paint and the PV's ferryman, not a screenshot."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sys
from uuid import uuid4

import cv2 as cv
import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps

HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[1]
sys.path[1:1]=[str(HERE.parent/'v2.1'),str(HERE.parent/'v2')]
import objects, pigment
from marks import mirror, put, tile

SIZE=(1920,1200); SAFE=(222,110,1698,1060)
DEST=ROOT/'output/v3.4/此间·云起时-v3.4-B站封面.jpg'
INK=(30,54,54); SUB=(54,73,71); VERMILION=(151,65,45)
KAI=ROOT/'local-assets/v3.3/lxgw/LXGWWenKai-Medium.ttf'
BRUSH=ROOT/'local-assets/v2/mashanzheng/MaShanZheng-Regular.ttf'


def landscape():
    cfg=json.loads((HERE.parent/'v2/direction.json').read_text('utf8'))
    source=ROOT/'music/cover-154710970.jpg'
    if sha256(source.read_bytes()).hexdigest()!=cfg['coverSha256']: raise ValueError('Unexpected sleeve source')
    src=np.asarray(Image.open(source).convert('RGB')); objects.configure(src)
    # Keep the blue/green/ochre knife marks on the right. The extra paper on the left is real
    # underpainting from the production pipeline, not a rectangle over a screenshot's lettering.
    framing=dict(cfg['tracks'][0],box=[.275,-.045,.83,1.12],roll=-3.7,mood=[5,3,-2])
    # The lower river of the square painting already has a little skiff; frame the mountains
    # above it, so the PV ferryman is the only boat in the foreground.
    raw,_=pigment.make_paint(src[:round(src.shape[0]*.942)],pigment.gesso(src),framing,0)
    x=pigment.GX/pigment.W; y=pigment.GY/pigment.H
    light=(1-pigment.ramp(.21,.68,x))*(.60+.25*np.exp(-((y-.52)/.42)**2))
    col=raw.astype('float32'); col+=(np.array([241,238,220])-col)*(.48*light[:,:,None]); raw=np.uint8(np.clip(col,0,255))
    base=Image.fromarray(raw); boat=tile(objects.sprite('boat'),1050,875,1.53,-1.8)
    mirror(base,boat,889,2.8,.24,.43); put(base,boat)
    return ImageOps.fit(base,SIZE,method=Image.Resampling.LANCZOS,centering=(.52,.5))


def typeset(im):
    draw=ImageDraw.Draw(im); boxes=[]
    def label(at,text,typeface,px,color):
        face=ImageFont.truetype(str(typeface),px); box=draw.textbbox(at,text,font=face,anchor='lt')
        boxes.append(box); draw.text(at,text,font=face,fill=color,anchor='lt')
    # Optical offsets give the two glyphs a shared base without a rigid computer-font rectangle.
    label((244,301),'Panta.Q 郭曲',KAI,72,SUB)
    label((232,421),'此',BRUSH,343,INK); label((546,394),'间',BRUSH,343,INK)
    # Vermilion intaglio seal: a quiet chapter-count mark, not a platform or artist logo.
    stamp=(907,408,978,526); draw.rounded_rectangle(stamp,radius=5,fill=VERMILION)
    draw.rounded_rectangle((911,412,974,522),radius=3,outline=(220,184,153),width=2)
    for k,ch in enumerate('八景'): label((919,423+k*45),ch,BRUSH,44,(246,229,196))
    label((247,770),'全专辑歌词 PV',KAI,69,INK)
    # Same eight pigments as the v3.4 progress bar, in album order. Taper the ends like paint chips.
    pigments=json.loads((HERE/'pigments.json').read_text('utf8')); start=250
    for i,p in enumerate(pigments):
        a=start+i*44; c=ImageColor.getrgb(p['hex']); dy=(0,1,-1,0,1,0,-1,0)[i]
        draw.polygon([(a,894+dy),(a+12,892+dy),(a+38,893+dy),(a+36,899+dy),(a+9,900+dy),(a-1,899+dy)],fill=c)
    # Keep meaningful lettering within the centre crops (16:9 and 4:3) and away from player badges.
    l,t,r,b=SAFE
    if any(not(l<=x and t<=y and z<=r and v<=b) for x,y,z,v in [*boxes,stamp]): raise ValueError('Text outside cover crop-safe area')
    return im


def make(work):
    cv.setNumThreads(1); cv.ocl.setUseOpenCL(False); work.mkdir(parents=True,exist_ok=True)
    stage=work/'cover.jpg'; typeset(landscape()).save(stage,'JPEG',quality=95,subsampling=0,optimize=True)
    with Image.open(stage) as out:
        out.load()
        if out.size!=SIZE or out.mode!='RGB' or out.format!='JPEG' or stage.stat().st_size>=2*1024**2: raise ValueError('Invalid upload JPEG')
    DEST.parent.mkdir(parents=True,exist_ok=True)
    if stage.stat().st_dev==DEST.parent.stat().st_dev: os.replace(stage,DEST)
    else:
        tmp=DEST.with_name(DEST.name+'.'+uuid4().hex+'.part')
        try: shutil.copyfile(stage,tmp); os.replace(tmp,DEST)
        finally: tmp.unlink(missing_ok=True)
    print(f'{DEST}  |  {SIZE[0]}x{SIZE[1]}  |  {DEST.stat().st_size:,} bytes  |  SHA256 {sha256(DEST.read_bytes()).hexdigest()}')


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__); a.add_argument('--work',type=Path,required=True); make(a.parse_args().work)
