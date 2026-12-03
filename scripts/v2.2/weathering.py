"""Small continuous events with world-space anchors: sun glints, wet petals, rain, windows and a silk kite."""
from functools import lru_cache
from math import cos,sin,pi
from random import Random
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw
import objects as o
from marks import put,tile,ease
from banks import HOMES,windows
from press import path


def orb(im,src,x,y,r,moon):
    # The sun/moon is printed before the distant ridge; the horizon can occlude it.
    pad=round(3.6*r);l=round(x)-pad;b=round(y)-pad;n=2*pad+1
    yy,xx=np.mgrid[-pad:pad+1,-pad:pad+1].astype('float32');a=np.arctan2(yy,xx);dist=np.sqrt(xx*xx+yy*yy)
    crop=cv.resize(src[504:915,609:1110],(n,n),interpolation=cv.INTER_CUBIC);g=cv.cvtColor(crop,cv.COLOR_RGB2GRAY).astype('float32');grain=g-cv.GaussianBlur(g,(0,0),3)
    ring=r+1.25*np.sin(7*a)+.8*np.sin(11*a-1)+np.clip(.042*grain,-2,2);edge=np.clip((ring-dist)/2.3+.55,0,1)
    halo=np.exp(-(dist/(r*2.06))**2)*(.18 if moon else .35);body=edge*(.91 if moon else .89)
    base=np.asarray(im.crop((l,b,l+n,b+n))).astype('float32');col=np.asarray((200,202,206) if moon else (246,191,122),'float32')
    base+=(col-base)*halo[:,:,None];tone=np.asarray((231,225,201) if moon else (247,203,139),'float32')
    paint=tone+(.21*grain+.11*(g-148))[:,:,None]
    if moon:
        # A few cool mineral shadows under the warm chalk. Do not cut a flat paper disc.
        ux,uy=xx/r,yy/r;warp=.055*np.sin(ux*9+uy*6)+.030*np.sin(uy*16+.3)
        maria=(.57*np.exp(-((ux+.26+warp)/.47)**2-((uy+.23)/.29)**2)+.72*np.exp(-((ux-.23+warp)/.34)**2-((uy-.17)/.41)**2)+.31*np.exp(-((ux+.23)/.25)**2-((uy-.45)/.16)**2))
        shadow=np.clip(maria*(.76+.0035*(g-115)),0,1);paint-=shadow[:,:,None]*[42,36,23]
    base+=(paint-base)*body[:,:,None]
    im.paste(Image.fromarray(np.uint8(np.clip(base,0,255))),(l,b))


@lru_cache(maxsize=12)
def glints(seed,n):
    g=Random(seed)
    return [(g.random(),g.gauss(0,.53),g.uniform(.45,1.6),g.random()*6.28,g.random()) for _ in range(n)]


def waterlight(im,x,y,bottom,t,seed,color,n,spread,strength):
    d=ImageDraw.Draw(im,'RGBA')
    for u,l,k,ph,grain in glints(seed,n):
        yy=y+(bottom-y)*u+1.9*u*sin(.72*t+ph);s=12+spread*u**.81
        cx=x+s*l+(3+u*7)*sin(t*.34+u*15);ln=(2+u*14)*k*(1+.21*sin(ph+t*.61))
        power=strength*(.23+.77*(.5+.5*cos(t*(.51+.24*k)+ph)))*(.48+.52*(1-min(1,abs(l))))
        d.line([(cx-ln,yy+.6),(cx,yy),(cx+ln*.63,yy-.1),(cx+ln,yy-.47)],fill=(*color,round(power)),width=1+(u>.39 and grain>.4)+(u>.77 and grain>.79))


class RiverPath:
    """Specular crests break and reform in place; the diffuse body widens toward the viewer."""
    def __init__(self,x,top,w,h,depth,moon):
        self.xy=(x-w//2,top);self.wh=(w,h);self.col=(232,225,208) if moon else (247,212,148);self.moon=moon
        yy,xx=np.mgrid[:h:2,:w:2].astype('float32');self.u=yy/h;self.xx=xx-w/2;self.yy=yy
        dep=cv.remap(depth,(xx+self.xy[0])*(depth.shape[1]-1)/1919,(yy+top)*(depth.shape[0]-1)/1079,cv.INTER_LINEAR)
        self.gate=np.clip((1-dep)**2,0.,1.)*np.minimum(1,self.u*12)*np.minimum(1,(1-self.u)*10)

    def paint(self,im,t,power):
        u,x,y=self.u,self.xx,self.yy
        a=y*(.71-.22*u)+.018*x+.97*np.sin(.036*x+.075*y-.60*t)-1.13*t
        strand=(.5+.5*np.cos(a))**6*(.25+.75*(.5+.5*np.cos(x*.081+y*.093+.52*t))**1.6)
        width=9+(74 if self.moon else 68)*u**.78;dx=x-(4+u*7)*np.sin(u*18-.42*t)
        lane=np.exp(-(dx/width)**2);mask=power*lane*(.12+strand*.88)*self.gate
        alpha=Image.fromarray(np.uint8(np.clip(mask,0,1)*255)).resize(self.wh,Image.Resampling.BILINEAR)
        im.paste(self.col,self.xy,alpha)


class LunarVeil:
    def __init__(self,src,x,y):
        self.xy=(x-160,y-28);w,h=320,104
        tex=cv.resize(src[450:900,380:1450],(w,h),interpolation=cv.INTER_AREA);self.tex=cv.cvtColor(tex,cv.COLOR_RGB2GRAY).astype('float32')/255
        self.yy,self.xx=np.mgrid[:h,:w].astype('float32')

    def paint(self,im,t):
        x,y=self.xx,self.yy;u=x/320;phase=t*.22
        ad=cv.remap(self.tex,x-3*t,y,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
        h=52+8*np.sin(u*6+phase)+2*np.sin(u*25+.6*phase);band=np.exp(-((y-h)/(5+6*ad))**2)
        band+=.26*np.exp(-((y-h-13)/5.2)**2)
        alpha=band*(.36+.22*ad)*np.sin(pi*u)**1.4
        im.paste((162,166,179),self.xy,Image.fromarray(np.uint8(np.clip(alpha,0,1)*255)))


@lru_cache(maxsize=4)
def petal(variant):
    p=o.Hand(720+variant);cols=[(191,128,134),(216,157,149),(185,143,160),(201,152,155)];c=cols[variant]
    p.mass(path((-13,1),(-14,-6),(-9,-11),(-5,-9),(-2,-6),(1,-11),(6,-6),(12,-3),(13,2),(15,5),(5,7),(-8,9),(-13,1)),c)
    p.mark(path((-12,1),(-6,-2),(3,-2),(13,5)),o.blend(c,(240,206,178),.68),2.1);return p.done()


def petals(im,t):
    for j,(x,y,k) in enumerate([(1047,857,.52),(1308,815,.54),(1370,901,.84),(1200,935,.71),(1515,876,.74),(1426,980,.92),(1625,943,.88),(1292,862,.40)]):
        u=t+j*.93;xx=x-(t-5)*(3.5+2*k)+4.1*sin(.44*u);yy=y+1.4*sin(.83*u)+.43*(t-5)
        m=tile(petal(j%4),xx,yy,k,17*sin(.36*u)-10*j);put(im,m)
        if j%2==0:
            d=ImageDraw.Draw(im,'RGBA');d.arc((xx-16*k,yy-1*k,xx+20*k,yy+7*k),13,155,fill=(215,203,192,52),width=1)


def lit_windows(im,t):
    d=ImageDraw.Draw(im,'RGBA')
    for j,home in enumerate(HOMES):
        start=[.25,1.55,2.9,3.85,5.9,4.85,7.15][j];a=ease((t-start)/1.55)*(.96+.035*cos(t*1.08+j))
        if a<.002:continue
        for k,quad in enumerate(windows(*home)):
            d.polygon(quad,fill=(249,197 if k!=2 else 181,109 if k!=2 else 99,round(a*(237 if k!=2 else 177))))
        left,right,_=windows(*home);d.line([left[-1],right[-2]],fill=(255,208,139,round(58*a)),width=1)


def silk_kite(im,x,y,t):
    ax,ay=x+228,y+548;gust=.67*sin(.63*t-.48)+.33*sin(1.13*t+.55);ang=.037*gust
    vx,vy=x-ax,y-ay;xx=ax+vx*cos(ang)-vy*sin(ang);yy=ay+vx*sin(ang)+vy*cos(ang)+2.7*(1-gust)
    tight=12+9*(1-gust);ex,ey=xx,yy+5
    line=o.curve((ax,ay),(ax-.31*(ax-ex)-tight*.7,ay-.25*(ay-ey)),(ex+.31*(ax-ex)-tight,ey+.39*(ay-ey)),(ex,ey),65)
    d=ImageDraw.Draw(im,'RGBA')
    for j,(a,b) in enumerate(zip(line,line[1:])):d.line((a,b),fill=(90,95,79,round(68+50*j/64)),width=1)
    put(im,tile(silk_sprite(1.63*t+.65*sin(.7*t)),xx,yy,1.14,-9+6.8*gust+1.4*sin(t*2.2)))


def silk_sprite(phase):
    p=o.Hand(553)
    for s in (-1,1):
        def flip(pts):return [(s*u,v) for u,v in pts]
        wing=path((1,-24),(15,-40),(42,-62),(65,-54),(71,-44),(61,-18),(43,-5),(54,2),(42,25),(29,32),(19,39),(12,25),(5,13))
        p.mass(flip(wing),(191,128,82));p.mark(flip(wing[:54]),(110,74,62),3.8)
        p.mass(flip(path((9,-21),(20,-29),(46,-50),(61,-49),(55,-31),(32,-22),(9,-21))),(205,91,65))
        p.mass(flip(path((7,-11),(22,-18),(35,-22),(54,-28),(44,-10),(28,-2),(7,-11))),(220,173,112))
        p.mass(flip(path((7,3),(22,-2),(34,-3),(42,-2),(41,14),(31,29),(24,26),(17,20),(13,10),(7,3))),(83,117,111))
        p.dot(s*33,-28,8.6,(94,99,86));p.dot(s*33,-28,4.9,(220,184,113));p.dot(s*30,11,4,(220,181,120))
        p.mark(flip(path((1,3),(22,-8),(41,-30),(64,-50))),(108,88,70),1.5)
        p.mark(flip(path((23,28),(27,42),(29+9*sin(phase-.4*s),49),(31+16*sin(phase-1.1-.38*s),65))),(168,87,65),3.)
    p.mark([(0,-31),(0,23)],(79,78,65),3.7);return p.done()


@lru_cache(maxsize=1)
def drizzle_seeds():
    g=Random(966);return [(g.uniform(1000,1950),g.uniform(50,750),g.random(),g.uniform(.82,1.33)) for _ in range(130)]


def drizzle(im,t):
    amount=1-ease((t-.45)/5.7);d=ImageDraw.Draw(im,'RGBA')
    if amount>0:
        for x,y,ph,k in drizzle_seeds():
            u=(ph+t*.73*k)%1;opacity=sin(pi*u)**2*amount
            if opacity<.05:continue
            xx=x-u*22*k;yy=y+u*110*k;d.line([(xx,yy),(xx-2.6*k,yy+10*k)],fill=(208,222,215,round(80*opacity)),width=1)
    for j,(x,y) in enumerate([(1247,856),(1408,912),(1592,905),(1821,934),(1333,873)]):
        u=(t*.31+j*.37)%1;a=round((43+38*amount)*sin(pi*u)**2);r=2+25*u
        d.arc((x-r,y-r*.22,x+r,y+r*.22),11+7*j,311,fill=(212,219,197,a),width=1)


class WillowWind:
    def __init__(self,mark):
        spr,self.xy=mark;self.rgba=cv.cvtColor(np.array(spr),cv.COLOR_RGBA2mRGBA);h,w=self.rgba.shape[:2]
        yy,xx=np.mgrid[:h,:w].astype('float32');self.xx=xx;self.yy=yy
        self.tip=np.clip((yy+self.xy[1]-77)/238,0,1)**1.65

    def paint(self,im,t):
        phase=(self.xx+self.xy[0])*.0063;dx=self.tip*(4.1*np.sin(.82*t+phase)+1.5*np.sin(1.43*t+phase*.65));dy=self.tip*np.sin(.82*t+phase+.6)*.65
        out=cv.remap(self.rgba,self.xx-dx,self.yy-dy,cv.INTER_LINEAR);layer=Image.fromarray(cv.cvtColor(out,cv.COLOR_mRGBA2RGBA));im.paste(layer,self.xy,layer)
