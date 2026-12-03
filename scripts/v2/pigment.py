"""Reframe the actual painting, not a palette traced into an imitation of the cover.

The unchanged source is fingerprinted in artwork.mjs. We look into its painted field;
the typography of the square sleeve is not used as the movie's typography.
"""
from functools import lru_cache
from math import sin, cos, pi
import cv2 as cv
import numpy as np
from PIL import Image

W,H=1920,1080
GX,GY=np.meshgrid(np.arange(W,dtype='float32'),np.arange(H,dtype='float32'))
SW,SH=241,136
LX,LY=np.meshgrid(np.linspace(0,W-1,SW,dtype='float32'),np.linspace(0,H-1,SH,dtype='float32'))
F=np.float32


def ramp(a,b,x):
    t=np.clip((x-a)/(b-a),0,1);return t*t*(3-2*t)


def field(w,h,nx,ny,seed):
    rnd=np.random.default_rng(seed);p=rnd.normal(0,.75,(ny,nx)).astype('float32')
    return cv.resize(p,(w,h),interpolation=cv.INTER_CUBIC)


def gesso(src):
    x,y=GX/W,GY/H
    bottom=ramp(.32,1,y); top=np.array([209,219,222],dtype='float32');low=np.array([224,224,217],dtype='float32')
    out=top+(low-top)*bottom[:,:,None]
    fog=field(W,H,9,7,29)*3.2+field(W,H,20,12,32)*1.9+field(W,H,88,59,89)*.68
    # Keep real paint tooth. Take a quiet, unlettered patch and superimpose only its detail.
    grain=np.asarray(src[1360:1624,16:412]).mean(axis=2).astype('float32');grain-=cv.GaussianBlur(grain,(0,0),3.8)
    grain=np.clip(grain,-2.8,2.8);grain=np.tile(np.concatenate([grain,grain[:,::-1]],axis=1),(5,3))[:H,:W]
    glow=10*np.exp(-((x-.20)/.36)**2-((y-.49)/.52)**2)-5*x**2
    return np.clip(out+(fog+grain*.42+glow)[:,:,None],0,255).astype('uint8')


def make_paint(src,paper,d,idx):
    x,y=GX/W,GY/H;xl,yt,ww,hh=d['box'];mood=np.array(d['mood'],dtype='float32');r=np.deg2rad(d['roll']);sku=d['skew']
    # The distribution and depth of paint form the composition. The support (canvas rectangle)
    # disappears at the edge, leaving the original knife ridges in the body of the colour.
    u=(x-xl)/ww-.53;v=(y-yt)/hh-.45
    a=u*np.cos(r)+v*np.sin(r)*.72+.53; b=v*np.cos(r)-u*np.sin(r)*.86+.45
    a=a+sku*np.sin(b*5.2)+(idx%3-1)*.019*np.sin(b*8+.4)
    b=b+(idx%4-1.5)*.012*np.sin(a*6)
    pw,ph=src.shape[1],src.shape[0]
    pic=cv.remap(src,(a*(pw-1)).astype('float32'),(np.clip(b,0,.862)*(ph-1)).astype('float32'),cv.INTER_CUBIC,borderMode=cv.BORDER_REFLECT_101).astype('float32')
    # Mist is cooler and less saturated than the island. Preserve the dark anchor, blue,
    # mineral green and the flare of ochre almost at their measured original strength.
    lum=pic[:,:,0]*.24+pic[:,:,1]*.57+pic[:,:,2]*.19;chroma=pic.max(2)-pic.min(2)
    strength=np.clip((219-lum)/130+chroma/125,0,1)
    deckle=(field(W,H,21,14,171)*.011+field(W,H,83,55,142)*.0025)
    geom=ramp(-.006,.165,a+deckle)*(1-ramp(.925,1.020,a-deckle))*ramp(-.036,.101,b+deckle)*(1-ramp(.792,.862,b-deckle*.45))
    alpha=geom*(.23+.77*strength)
    pic=lum[:,:,None]+(pic-lum[:,:,None])*(1.05 if idx!=6 else .94)
    pic+=mood[None,None,:]*(.42+.58*(1-strength[:,:,None]))
    bed=paper.astype('float32')+mood[None,None,:]*.47
    # A very faint wide ridge cut from the same underpainting, behind the main mass.
    far_u=np.clip(.06+.84*x,.03,.95);far_v=np.clip((y-.12)*.94+.04,0,.64)
    far=cv.remap(src,far_u.astype('float32')*(pw-1),far_v.astype('float32')*(ph-1),cv.INTER_LINEAR).astype('float32')
    fg=cv.cvtColor(far.astype('uint8'),cv.COLOR_RGB2GRAY).astype('float32')
    veil=.115*np.exp(-((y-.44-.07*np.sin(x*4.6))/ .27)**2)*(.4+.6*ramp(.23,.86,x));bed+=(fg-207)[:,:,None]*veil[:,:,None]
    out=bed+(pic-bed)*alpha[:,:,None]
    # Twilight is one scene, not a blue filter on every section of the album.
    if idx==6:
        dusk=.19+.085*(1-y);out+= (np.array([95,126,156],dtype='float32')-out)*dusk[:,:,None]
    if idx==3:
        light=np.exp(-((x-.57)/.38)**2-((y-.65)/.33)**2);out+=light[:,:,None]*[7.,2.,-3.]
    if idx==7:
        light=ramp(.38,0.98,1-y)*(1-alpha*.6);out+=light[:,:,None]*[2.,6.,7.]
    out=np.clip(out,0,255).astype('uint8')
    return out,cv.resize((alpha*strength).astype('float32'),(SW,SH),interpolation=cv.INTER_AREA)


@lru_cache(maxsize=1)
def flow_noise():
    f=field(SW,SH,14,10,78)+field(SW,SH,42,23,32)*.34
    c=field(SW,SH,8,6,197)+field(SW,SH,22,12,189)*.48+field(SW,SH,77,42,105)*.13
    return f,c


class Painting:
    def __init__(self,src,paper,idx,d):
        self.idx=idx;self.d=d;self.base,self.depth=make_paint(src,paper,d,idx)
        self.wet=ramp(d['water']-.08,d['water']+.05,LY/H)*(.36+.64*ramp(.27,.78,LX/W))
        # Density template of a veil that passes *in front* of the cliff, distinct from the motion of the paint beneath it.
        xx,yy=LX/W,LY/H;self.veil=np.exp(-((yy-.60+.055*np.sin(xx*10+.3))/.105)**2)*ramp(.37,.65,xx)*(1-ramp(.98,1.1,xx))

    def frame(self,t,duration,scene=None):
        i=self.idx;u=np.clip(t/duration,-.08,1.08);xx,yy=LX/W,LY/H;p=i*.71
        dx,dy,travel=self.d['move'];z=1.017+travel*(u if i%3!=2 else 1-u)
        cx,cy=W*(.62+.025*sin(i)),H*.51; depth=self.depth;f,c=flow_noise()
        kx=(LX-cx)*(1/z-1)+(u-.5)*dx*(.55+depth)+2.05*depth*np.sin(.38*t+p+yy*3)
        ky=(LY-cy)*(1/z-1)+(u-.5)*dy*(.57+depth)+depth*2.15*np.cos(.34*t+p+xx*4)
        # A set of travelling wave fronts just in the water; not noise applied to the entire canvas.
        kx+=self.wet*(1.4*np.sin(yy*95+xx*8-t*1.36)+.65*np.sin(yy*151+t*1.05))
        ky+=self.wet*(.83*np.sin(yy*78+xx*7.5-t*1.19))
        mx=GX+cv.resize(kx.astype('float32'),(W,H),interpolation=cv.INTER_LINEAR);my=GY+cv.resize(ky.astype('float32'),(W,H),interpolation=cv.INTER_LINEAR)
        # Fixed-point remap is appreciably cheaper for 1920 frames on CPU.
        m1,m2=cv.convertMaps(mx,my,cv.CV_16SC2);out=cv.remap(self.base if scene is None else scene,m1,m2,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
        sh=3.8*sin(.23*t+p);adv=cv.warpAffine(c,np.float32([[1,0,sh],[0,1,-1.6*cos(.27*t+p)]]),(SW,SH),borderMode=cv.BORDER_REFLECT_101)
        dens=self.veil*ramp(-.7,1.4,adv+.14*f)*(.080+.023*cos(.37*t+p))
        # Only calculate the wisp in its working strip. Quantized masks use Pillow's fast native paste.
        cloud=cv.resize(np.uint8(np.clip(dens*255,0,255)),(W,H),interpolation=cv.INTER_LINEAR)
        im=Image.fromarray(out);im.paste((222,230,228),(0,0,W,H),Image.fromarray(cloud));return im


@lru_cache(maxsize=1)
def reveal_field():
    a=field(480,270,8,5,43)*.09+field(480,270,36,22,777)*.031+field(480,270,127,82,72)*.009
    y,x=np.mgrid[:270,:480].astype('float32');a+=.46*x/479+.22*(1-y/269)+.12*np.sin((x/480+y/270)*4.3)
    a=(a-a.min())/(a.max()-a.min());return cv.resize(a,(W,H),interpolation=cv.INTER_CUBIC)


def crossing(a,b,u):
    mask=ramp(reveal_field()-.24,reveal_field()+.24,-.24+1.48*u)
    return Image.composite(b,a,Image.fromarray(np.uint8(255*mask)))
