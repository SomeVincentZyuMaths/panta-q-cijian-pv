"""All scenery, light and reflections are in the same painted space, before the shared camera."""
import numpy as np
from PIL import Image
import pigment as pg
import objects as o
from marks import tile,put,mirror,ease
from afloat import watercraft
from flight import butterflies,flock
from stage import chips
from plates import backdrop,relight
from press import Brush,imprint
import banks
import flora
import weathering as wx


class Valley(pg.Painting):
    def __init__(self,src,paper,i,d):
        self.idx=i;self.d=d;self.x,self.y=d['anchor'];x,y=self.x,self.y
        sky=None
        if i==2:sky=lambda im:wx.orb(im,src,1179,397,67,False)
        if i==6:sky=lambda im:wx.orb(im,src,x,y,59,True)
        im,self.depth=backdrop(src,paper,d,i,sky)
        def print_at(box,seed,fn):imprint(im,src,box,seed,fn)
        if i==0:
            o.shore(im,1577,890,505,60,22);print_at((1340,748,1850,943),160,banks.early_dock)
        elif i==1:print_at((1120,30,1920,665),253,flora.camellias)
        elif i==2:
            o.shore(im,x-153,y+13,244,44,16);o.shore(im,x+196,y+10,406,53,19)
            self.arch=tile(o.sprite('bridge'),x,y,1.42);put(im,self.arch);chips(im,x-130,y+10,28);chips(im,x+128,y+7,29)
            print_at((1323,665,1588,830),370,lambda p:banks.musician(p,x+164,y+3,1.24))
            self.road=wx.RiverPath(1179,814,416,214,self.depth,False)
        elif i==3:
            for j,(hx,hy,k,f) in enumerate(banks.HOMES):o.shore(im,hx+10*k,hy+3*k,round(166*k),round(32*k),54+j)
            print_at((1125,550,1900,1080),451,banks.village)
        elif i==4:
            o.shore(im,x+253,y+603,237,25,18);print_at((1165,725,1920,1025),551,flora.meadow)
            print_at((x+154,y+489,x+327,y+614),554,lambda p:banks.flyers(p,x+228,y+548))
        elif i==5:
            o.shore(im,980,691,274,32,24);print_at((855,610,1920,1032),652,banks.quay)
        elif i==6:
            self.cloud=wx.LunarVeil(src,x,y);self.road=wx.RiverPath(x,728,420,324,self.depth,True)
        elif i==7:
            print_at((1290,680,1920,1070),851,flora.lotus)
            p=Brush((1360,0,1920,415),852);flora.willow(p);self.willow=wx.WillowWind(p.finish(src))
        self.ground=im;self.lit=relight(im,d);self.base=np.asarray(im)
        xx,yy=pg.LX/pg.W,pg.LY/pg.H
        self.wet=pg.ramp(d['level']-.03,d['level']+.10,yy)*pg.ramp(.29,.69,xx)*(1-.88*self.depth)
        if i in (1,3,4):self.wet*=.11
        self.veil=np.exp(-((yy-(.49 if i in (1,4,7) else .62)+.043*np.sin(xx*10+.38*i))/.085)**2)*pg.ramp(.40,.73,xx)

    def world(self,t,duration):
        i=self.idx;x,y=self.x,self.y;u=ease((t-.24)/(duration-.9));im=Image.blend(self.ground,self.lit,u)
        if i==0:
            wx.waterlight(im,1060,792,956,t,13,(239,207,148),66,119,53+19*u);watercraft(im,x,y,t,False)
        elif i==1:butterflies(im,x,y,t)
        elif i==2:
            self.road.paint(im,t,.69+.18*u);wx.waterlight(im,1179,814,991,t,33,(248,217,158),112,116,69+33*u);mirror(im,self.arch,y+14,t,.19,.43)
        elif i==3:wx.lit_windows(im,t)
        elif i==4:wx.silk_kite(im,x,y,t)
        elif i==5:watercraft(im,x,y,t,True)
        elif i==6:
            self.cloud.paint(im,t);self.road.paint(im,t,.97);wx.waterlight(im,x,735,1038,t,72,(237,231,212),234,135,122+23*u);wx.petals(im,t)
        else:
            flock(im,x,y,t);wx.drizzle(im,t);self.willow.paint(im,t)
        return im

    def frame(self,t,duration):return super().frame(t,duration,np.asarray(self.world(t,duration)))
