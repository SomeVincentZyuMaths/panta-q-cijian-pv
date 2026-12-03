"""World-coordinate brushwork. Mix a transfer of real knife relief into each new mark."""
from math import sin,cos,pi,hypot
from random import Random
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw
from objects import blend,curve

TAU=2*pi


def path(*knots):
    pts=[knots[0]]
    for j in range(1,len(knots),3):pts.extend(curve(pts[-1],*knots[j:j+3],16)[1:])
    return pts


class Brush:
    def __init__(self,box,seed):
        self.x,self.y,r,b=box;self.w,self.h=r-self.x,b-self.y
        self.im=Image.new('RGBA',(2*self.w,2*self.h));self.d=ImageDraw.Draw(self.im);self.r=Random(seed);self.seed=seed

    def pts(self,points):return [(round((x-self.x)*2),round((y-self.y)*2)) for x,y in points]

    def mass(self,points,c,a=252):self.d.polygon(self.pts(points),fill=(*c,a))

    def mark(self,pts,c,w,a=247):
        if len(pts)==2:
            (x,y),(z,v)=pts;pts=[(x+(z-x)*i/10,y+(v-y)*i/10) for i in range(11)]
        l=[];r=[]
        for j,(x,y) in enumerate(pts):
            a0,b0=pts[max(0,j-1)];a1,b1=pts[min(len(pts)-1,j+1)];dx,dy=a1-a0,b1-b0;k=hypot(dx,dy) or 1
            rad=.5*w*(.13+.87*max(0,sin(pi*j/(len(pts)-1)))**.55)*(1+.075*sin(j*2.17));px,py=-dy*rad/k,dx*rad/k
            l.append((x+px,y+py));r.append((x-px,y-py))
        self.mass(l+r[::-1],c,a)

    def dab(self,x,y,rx,ry,c,angle=0.,a=247):
        pts=[];co,si=cos(angle),sin(angle)
        for i in range(20):
            t=TAU*i/20;u=cos(t)*rx*(1+.037*sin(t*5+1.1));v=sin(t)*ry
            pts.append((x+co*u-si*v,y+si*u+co*v))
        self.mass(pts,c,a)

    def finish(self,src):
        w,h=self.w,self.h;g=self.r
        x=g.randint(380,680);y=g.randint(360,720);sample=src[y:y+631,x:x+931]
        sample=cv.resize(sample,(w,h),interpolation=cv.INTER_CUBIC).astype('float32');lum=cv.cvtColor(sample,cv.COLOR_RGB2GRAY)
        fine=lum-cv.GaussianBlur(lum,(0,0),1.8);mid=cv.GaussianBlur(lum,(0,0),1.8)-cv.GaussianBlur(lum,(0,0),9)
        shade=np.clip(fine*.70+mid*.58+(lum-126)*.095,-35,36)
        rgba=np.array(self.im.resize((w,h),Image.Resampling.LANCZOS));rgba[:,:,:3]=np.uint8(np.clip(rgba[:,:,:3].astype('float32')+shade[:,:,None]+(sample-lum[:,:,None])*.048,0,255))
        rgba[:,:,3]=np.uint8(rgba[:,:,3]*(.94+.06*np.tanh((shade+3)/14)))
        yy,xx=np.mgrid[:h,:w].astype('float32');dx=np.clip(fine*.064+mid*.025,-1.9,1.9);dy=np.clip(np.roll(fine,5,axis=1)*.060,-1.7,1.7)
        pr=cv.cvtColor(rgba,cv.COLOR_RGBA2mRGBA);r=cv.remap(pr,xx+dx,yy+dy,cv.INTER_LINEAR)
        return Image.fromarray(cv.cvtColor(r,cv.COLOR_mRGBA2RGBA)),(self.x,self.y)


def imprint(im,src,box,seed,fn):
    p=Brush(box,seed);fn(p);layer,xy=p.finish(src);im.paste(layer,xy,layer)


def leaf(p,x,y,angle,length,width,c,tip=None):
    co,si=cos(angle),sin(angle);bend=p.r.uniform(-.27,.27)*width
    def q(u,v):return x+co*u-si*v,y+si*u+co*v
    def ax(u):return bend*sin(pi*u)
    upper=[];lower=[]
    for j in range(17):
        u=j/16;wave=max(0,sin(pi*u))**.88;w=width*wave*(1+.09*sin(j*2.3));v=ax(u)
        upper.append(q(u*length,v-w*.51));lower.append(q(u*length,v+w*.49))
    vein=[q(j/12*length,ax(j/12)) for j in range(13)]
    p.mass(upper+lower[::-1],c);t=tip or blend(c,(211,199,146),.34);p.mass(upper+vein[::-1],blend(c,t,.52),238)
    p.mark(vein,t,max(1.05,width*.063),226)
    if width>14:
        for j in range(2,6):
            u=j/8;v=ax(u);p.mark([q(length*u,v),q(length*(u+.17),v-width*.35*sin(pi*(u+.13)))],t,width*.036,199)


def stem(p,pts,width,c):
    p.mark(pts,c,width);p.mark([(x,y-width*.15) for x,y in pts],blend(c,(191,161,119),.41),max(.9,.17*width),222)
