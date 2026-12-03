"""Eight pigment transfers, not a single tinted backdrop. Only the fingerprinted sleeve is sampled."""
import cv2 as cv
import numpy as np
from PIL import Image
import pigment as pg

W,H=pg.W,pg.H
F=np.float32


def color(s):
    return np.array([int(s[i:i+2],16) for i in (0,2,4)],dtype=F)


# Each ribbon draws from a named, unlettered area of the actual painting.
SAMPLES={'whole':(.015,.015,.998,.829),'summit':(.04,.01,.978,.45),
         'forest':(.11,.17,.976,.68),'clay':(.10,.46,.945,.81),'scree':(.18,.62,.902,.834)}
# Shadow, middle, lit and broken-white knife; last number is how much original local colour survives.
PIGMENTS={
 'haze':('647c87','96aeb5','c3cbcc','e6e2d7',.24),'spruce':('273f46','496b65','a3b69b','e1e3d4',.65),
 'ochre':('56382d','aa6946','dbac71','f0e0b7',.47),'silt':('513d39','98705c','c4ad8c','e7dcc4',.30),
 'rosefog':('7d6a78','b1959c','d6beb8','efe1d3',.31),'laurel':('263e3f','446d61','93a889','dce0c8',.55),
 'madder':('592e3c','a14d58','cf8b7f','efd5bc',.33),'cobalt':('213c58','527799','9fb8c1','eee6cc',.52),
 'slate':('344452','647984','a5b3af','e9e0d0',.40),'apricot':('674a54','ad7471','d9a186','f2d8b0',.38),
 'plum':('493748','80535b','af8580','dcc7ac',.34),'terrace':('493038','995e4a','c68c62','e5c8a2',.44),
 'malachite':('284a53','467e70','93b583','dfe4bf',.52),'meadow':('344f43','78924f','bdc671','ebe7ac',.29),
 'estuary':('3c5257','688b88','a1bbb0','e6ddd2',.39),'dusk':('41485a','737a91','a4a0b4','c7c4c8',.18),
 'lapis':('222c49','435477','858aa7','c8c3c6',.28),'aubergine':('332c48','62516a','9d8b96','cab6ba',.24),
 'celadon':('28565a','559187','a2c1a1','e4e7ce',.54)}


def wash(src,paper,d,idx):
    x,y=pg.GX/W,pg.GY/H;h=d['level'];gate=pg.ramp(.27,.87,x)
    sky,shore,water=map(color,(d['sky'],d['shore'],d['water']))
    a=pg.ramp(.08,h+.01,y);b=pg.ramp(h-.045,1.05,y)
    at=sky+(shore-sky)*a[:,:,None];at+=(water-at)*b[:,:,None]
    # Transfer only the relief from an unlettered cloud; sky and water aren't flat gradients.
    # Don't emboss the same conspicuous knife scar into eight different skies.
    bounds=[(12,650,1024,1330),(82,198,1150,862),(153,315,1233,1013),(16,770,1065,1484),
            (466,41,1578,727),(55,569,1312,1296),(412,306,1581,1034),(124,95,1425,812)]
    l,t,r,bottom=bounds[idx];patch=src[t:bottom,l:r];patch=patch[:,::-1] if idx%2 else patch
    cloud=cv.resize(patch,(W,H),interpolation=cv.INTER_CUBIC)
    g=cv.cvtColor(cloud,cv.COLOR_RGB2GRAY).astype(F);grain=g-cv.GaussianBlur(g,(0,0),3.5)
    at+=((g-181)*(.022+.033*(1-a))+grain*.095)[:,:,None]
    base=paper.astype(F);return base+(at-base)*(gate*.95)[:,:,None]


def transfer(out,relief,src,s,serial):
    x0,y0,w,h,source,pig,tilt,gain=s
    # Work in local rectangles; the sheet support never appears as a straight edge.
    l=max(0,int(W*x0));r=min(W,int(W*(x0+w))+1)
    margin=.51*abs(tilt)+.13
    top=max(0,int(H*(y0-h*margin)));bt=min(H,int(H*(y0+h*(1+margin)))+1)
    xx=pg.GX[top:bt,l:r]/W;yy=pg.GY[top:bt,l:r]/H
    u=(xx-x0)/w;v=(yy-y0)/h-tilt*(u-.5)-.074*np.sin(5.2*u+serial*.79)
    a,b,c,e=SAMPLES[source];uu=u if serial%4!=2 else 1-u
    nu=uu+.027*np.sin(v*5+serial*.63)+.018*np.sin(v*10+uu*3)
    nv=v+.035*np.sin(uu*5+serial*.81)+.022*np.cos(uu*11)
    sx=(a+(c-a)*nu)*(src.shape[1]-1);sy=np.clip(b+(e-b)*nv,.008,.838)*(src.shape[0]-1)
    pic=cv.remap(src,sx.astype(F),sy.astype(F),cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101)
    lum=cv.cvtColor(pic,cv.COLOR_RGB2GRAY);f=lum.astype(F);ch=(pic.max(2)-pic.min(2)).astype(F)
    # Mask made of the material itself: paper falls out while even fine impasto ridges hold.
    tooth=np.clip((f-cv.GaussianBlur(f,(0,0),2.65))*.00047,-.019,.019)
    noise=pg.field(r-l,bt-top,19,12,550+serial)*.022+pg.field(r-l,bt-top,74,47,480+serial)*.008+tooth
    shape=pg.ramp(.003,.18,u+noise)*(1-pg.ramp(.85,.999,u-noise))
    shape*=pg.ramp(.015,.205,v+noise)*(1-pg.ramp(.80,.985,v-noise))
    density=np.clip((224-f)/151+ch/147,0,1);alpha=shape*gain*(.09+.91*density)
    *inks,keep=PIGMENTS[pig];stops=np.asarray([color(i) for i in inks]);stops_x=[12,93,168,234]
    lut=np.stack([np.interp(np.arange(256),stops_x,k) for k in stops.T],axis=1).astype(F)
    raw=pic.astype(F);paint=lut[lum]*(1-keep)+raw*keep
    paint+=np.clip(f-cv.GaussianBlur(f,(0,0),1.8),-29,29)[:,:,None]*.23
    dest=out[top:bt,l:r];dest+=(paint-dest)*alpha[:,:,None]
    dep=relief[top:bt,l:r];np.maximum(dep,alpha*density,out=dep)


def backdrop(src,paper,d,idx,sky_mark=None):
    out=wash(src,paper,d,idx);depth=np.zeros((H,W),F)
    if sky_mark:
        sky=Image.fromarray(np.uint8(np.clip(out,0,255)));sky_mark(sky);out=np.asarray(sky).astype(F)
    for j,s in enumerate(d['sheets']):transfer(out,depth,src,s,idx*5+j)
    # Leave the low tide visible in the open portions of water: print drag, not straight ruled lines.
    x,y=pg.GX/W,pg.GY/H;lev=d['level'];rng=np.random.default_rng(850+idx)
    drag=cv.resize(rng.normal(0,1,(280,35)).astype(F),(W,H),interpolation=cv.INTER_CUBIC)
    sea=pg.ramp(lev-.017,lev+.10,y)*(1-depth)*pg.ramp(.36,.70,x)
    out+=((drag*2.35+np.sin(y*541+x*8)*.9)*sea)[:,:,None]
    return Image.fromarray(np.uint8(np.clip(out,0,255))),cv.resize(depth,(pg.SW,pg.SH),interpolation=cv.INTER_AREA)


def relight(ground,d):
    """Second exposure on the same paper. Changes the local sky/water/objects, never the lyrics."""
    x,y=pg.GX/W,pg.GY/H;cx,cy,sx,sy,*rgb=d['light']
    spot=np.exp(-((x-cx)/sx)**2-((y-cy)/sy)**2)*pg.ramp(.34,.62,x)
    arr=np.asarray(ground).astype(F);l=cv.cvtColor(arr,cv.COLOR_RGB2GRAY)/255
    weight=spot*(.38+.62*np.sqrt(l))
    return Image.fromarray(np.uint8(np.clip(arr+weight[:,:,None]*np.asarray(rgb,F),0,255)))
