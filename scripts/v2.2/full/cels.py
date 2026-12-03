"""Reusable brush poses, not reusable shots: trajectories, time of day and captions run for the entire song."""
from math import sin,cos,pi,floor,radians,degrees,atan2
import numpy as np
from PIL import Image
import moderngl as gl
import objects as o
import weathering as wx
from afloat import watercraft,cruise,PERIOD
from flight import goose,gait,FORMATION
from marks import ease

TAU=2*pi


def premul(im):
    ar=np.array(im);ar[:,:,:3]=((ar[:,:,:3].astype('uint16')*ar[:,:,3:4]+127)//255).astype('uint8');return ar


def matte(size,draw):
    # Recover premultiplied RGBA, including the translucent wake, from two real PIL composites.
    a,b=(Image.new('RGB',size,(v,v,v)) for v in (0,255));draw(a);draw(b);a=np.asarray(a);b=np.asarray(b)
    alpha=np.uint8(np.clip(255-np.median(b.astype('int16')-a,axis=2),0,255));return np.dstack([a,alpha])


class Cel:
    def __init__(self,ctx,images,pivot):
        frames=list(images);union=np.maximum.reduce([f[:,:,3] for f in frames]);ys,xs=np.nonzero(union);l,r=max(0,xs.min()-2),min(union.shape[1],xs.max()+3);b,h=max(0,ys.min()-2),min(union.shape[0],ys.max()+3)
        data=np.ascontiguousarray([f[b:h,l:r] for f in frames]);self.dim=(int(r-l),int(h-b));self.pivot=(float(pivot[0]-l),float(pivot[1]-b));self.n=len(frames)
        self.tex=ctx.texture_array((*self.dim,self.n),4,data.tobytes(),alignment=1);self.tex.filter=(gl.LINEAR,gl.LINEAR);self.tex.repeat_x=self.tex.repeat_y=False


class Motion:
    def __init__(self,ctx,i,stage,program,mesh):
        self.i=i;self.x,self.y=stage.x,stage.y;self.prog=program;self.mesh=mesh;self.cels=[]
        def add(seq,pivot=(o.MID,o.MID)):self.cels.append(Cel(ctx,seq,pivot))
        if i in (0,5):
            sail=i==5;period=9.2 if sail else PERIOD;self.period=period;n=72 if sail else 64
            def pose(k):
                t=k*period/n;return matte((294,183),lambda im:watercraft(im,147-cruise(t,sail),125,t,sail))
            add((pose(k) for k in range(n)),(147,125))
        elif i==1:
            for j in (0,1):
                def wing(k):
                    h=o.Hand(402+j);o.wings(h,TAU*k/64,bool(j));return premul(h.done())
                add(wing(k) for k in range(64))
        elif i==4:add(premul(wx.silk_sprite(TAU*k/48)) for k in range(48))
        elif i==6:
            for j in range(4):add([premul(wx.petal(j))])
        elif i==7:
            for amp in (0,.25,.5,.75,1):add(premul(goose(amp,k*TAU/40)) for k in range(40))

    def stamp(self,which,x,y,phase,scale,roll=0.,alpha=1.):
        c=self.cels[which];phase=(phase%1.)*c.n;a=floor(phase);angle=radians(roll);p=self.prog;c.tex.use(10)
        p['geometry'].value=(float(x),float(y),float(scale*cos(angle)),float(scale*sin(angle)));p['box'].value=(*c.pivot,*map(float,c.dim));p['cells'].value=(a,(a+1)%c.n,phase-a,float(alpha));self.mesh.render(gl.TRIANGLE_STRIP,vertices=4)

    def kite(self,t):
        x,y=self.x,self.y;g=.67*sin(.63*t-.48)+.33*sin(1.13*t+.55);a=.037*g
        return x+228-228*cos(a)+548*sin(a),y+548-228*sin(a)-548*cos(a)+2.7*(1-g),g

    def draw(self,t,length):
        i=self.i;x,y=self.x,self.y
        if i in (0,5):
            sail=i==5;clock=(.24 if sail else .275)*t+.24*sin(t*.042);x0=(x+204 if sail else x-80)
            self.stamp(0,x0+cruise(clock,sail),y,clock/self.period,1.)
        elif i==1:
            for j in (1,0):
                u=t+1.53*j;ph=TAU*(1.37+.14*j)*t+.67*sin(u*1.11)+2.2*j
                xx=x+107*j+27*sin(.52*u-.6)+7*sin(1.14*u+.4)+1.4*sin(ph)+8*sin(.117*u);yy=y-69*j+18*cos(.48*u+.6)+7*sin(.98*u)-1.8*cos(ph-.48)
                self.stamp(j,xx,yy,ph/TAU,.82 if j else 1.14,(15 if j else -17)+9*sin(.56*u)+2.6*cos(ph-.35))
        elif i==4:
            xx,yy,g=self.kite(t);self.stamp(0,xx,yy,(1.63*t+.65*sin(.7*t))/TAU,1.14,-9+6.8*g+1.4*sin(t*2.2))
        elif i==6:
            for j,(xx,yy,k) in enumerate([(1047,857,.52),(1308,815,.54),(1370,901,.84),(1200,935,.71),(1515,876,.74),(1426,980,.92),(1625,943,.88),(1292,862,.40)]):
                life=39+j*2.35;age=(t+life*.43+2*j)%life;u=t+j*.93
                self.stamp(j%4,xx-(age-life*.5)*(3.5+2*k)+4.1*sin(.44*u),yy+1.4*sin(.83*u)+.43*(age-life*.5),0,k,17*sin(.36*u)-10*j,ease(age/3.3)*ease((life-age)/3.8))
        elif i==7:
            lap=46.;flight=floor((t+12)/lap);age=(t+12)%lap;alpha=ease(age/3.6)*ease((lap-age)/4.3)
            for j in (3,2,1,0):
                ox,oy,k=FORMATION[j];u=t-.31*j;env,ph=gait(t,j);xx=x-286+ox+age*21.+5*sin(.39*u)+.55*env*sin(ph-.85)
                yy=y+oy+39*sin(flight*2.16)-24*sin(.26*u-.72)+2.4*sin(.61*u+.7*j)+1.65*env*cos(ph-.33)
                roll=.65*degrees(atan2(-6.24*cos(.26*u-.72)+1.46*cos(.61*u+.7*j),21.+1.95*cos(.39*u)))+1.55*env*sin(ph-.43)
                self.stamp(round(env*4),xx,yy,ph/TAU,k,roll,alpha)
