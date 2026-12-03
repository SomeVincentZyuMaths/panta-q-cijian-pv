"""Draw into the painted world *before* v2's camera warp, depth, water and passing mist."""
from math import sin, cos
from random import Random
import numpy as np
from PIL import Image,ImageDraw
import pigment
import objects as o
from afloat import watercraft
from flight import butterflies, wind_kite, flock
from marks import tile,put,mirror


def chips(im,x,y,seed):
    # Three small occluding stones at each footing settle the architecture into the shore.
    rng=Random(seed);d=ImageDraw.Draw(im,'RGBA')
    for _ in range(10):
        xx=x+rng.uniform(-20,21);yy=y+rng.uniform(-1.7,4);w=rng.uniform(2,7);h=rng.uniform(1,2.4)
        d.polygon(((xx-w,yy),(xx-w*.3,yy-h),(xx+w*.5,yy-h*.71),(xx+w,yy),(xx+1,yy+.75)),fill=(*rng.choice([o.BLUE,o.BRONZE,(132,130,110)]),rng.randrange(75,155)))


class Stage(pigment.Painting):
    def __init__(self,src,paper,idx,d):
        super().__init__(src,paper,idx,d); self.x,self.y=d['anchor'][0]*pigment.W,d['anchor'][1]*pigment.H
        self.ground=Image.fromarray(self.base); x,y=self.x,self.y
        if idx==2:
            o.shore(self.ground,x-110,y+7,183,38,6);o.shore(self.ground,x+148,y+8,338,49,7)
            self.arch=tile(o.sprite('bridge'),x,y,1.07);put(self.ground,self.arch)
            chips(self.ground,x-88,y+5,12);chips(self.ground,x+88,y+3,13)
        if idx==3:
            o.shore(self.ground,x+40,y+12,315,47,13);put(self.ground,tile(o.sprite('home'),x,y,.99))
            chips(self.ground,x-39,y+7,14);chips(self.ground,x+71,y+6,15)
        if idx==6:
            self.moonbox=(round(x)-68,round(y)-68,round(x)+68,round(y)+68)
            self.sky=self.ground.crop(self.moonbox);put(self.ground,tile(o.sprite('moon'),x,y,1.16))

    def world(self,t):
        im=self.ground.copy();x,y=self.x,self.y;i=self.idx
        if i in (0,5): watercraft(im,x,y,t,i==5)
        elif i==1: butterflies(im,x,y,t)
        elif i==2:
            mirror(im,self.arch,y+11,t,.115,.36)
        elif i==3:
            # One warm pane, clipped inside its sill; no independent building translation.
            d=ImageDraw.Draw(im,'RGBA');gain=round(18+7*sin(t*1.05)+4*cos(t*1.72))
            d.polygon([(x+2,y-21),(x+6,y-20),(x+6,y-13),(x+2,y-14)],fill=(255,230,155,gain))
        elif i==4: wind_kite(im,x,y,t)
        elif i==6:
            xx,yy=np.meshgrid(np.arange(136),np.arange(136)); veil=np.exp(-((yy-84-6*np.sin(xx/37+t*.24)-2*np.sin(xx/13))/12)**2)*(.36+.07*cos(t*.29))
            im.paste(self.sky,self.moonbox,Image.fromarray(np.uint8(255*veil)))
            d=ImageDraw.Draw(im,'RGBA')
            for j in range(21):
                yp=pigment.H*.813+j*3.7+sin(j+t*.49);xp=x+sin(j*.91+t*.42)*(4+j*.48);w=(4+j*.43)*(.88+.25*sin(j*.61-t*.7))
                d.line((xp-w,yp,xp+w,yp-.4),fill=(237,220,175,int(51+13*sin(t*.81+j))),width=1+(j%5==0))
        else: flock(im,x,y,t)
        return im

    def frame(self,t,duration):
        return super().frame(t,duration,np.asarray(self.world(t)))
