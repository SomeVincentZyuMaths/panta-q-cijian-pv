"""Fixed-seed relief-print landscape. Coordinates are print points, not screen widgets."""
from functools import lru_cache
from math import sin, cos, exp, pi
from random import Random
import numpy as np
from PIL import Image, ImageDraw, ImageColor

D, PAD, SEA = 924, 70, 535
SW = D + 2 * PAD


def mix(a, b, t):
    return tuple(round(x + (y-x)*t) for x, y in zip(a, b))


def paper_grain(w, h, seed, fine=2.1, cloud=2.4):
    rng=np.random.default_rng(seed)
    f=rng.normal(0,fine,(h,w)).astype('float32')
    for n,amp in [(74,cloud),(260,cloud*.52),(12,cloud*.24)]:
        small=rng.normal(128,24,(max(3,h//n+2),max(3,w//n+2))).clip(0,255).astype('uint8')
        v=Image.fromarray(small).resize((w,h),Image.Resampling.BICUBIC)
        f+=(np.asarray(v).astype('float32')-128)*(amp/24)
    return f


def grain(im,seed,fine=2.1,cloud=2.4):
    v=np.asarray(im).astype('float32')+paper_grain(*im.size,seed,fine,cloud)[:,:,None]
    return Image.fromarray(v.clip(0,255).astype('uint8'))


@lru_cache(maxsize=1)
def disk_mask():
    y,x=np.ogrid[:D,:D]; r=np.hypot(x-(D-1)/2,y-(D-1)/2)
    n=paper_grain(D,D,520,0.45,.65)
    return Image.fromarray(((D/2-3+n-r)*150+100).clip(0,255).astype('uint8'))


def sheet():
    w,h=1920,1080; base=(244,239,226)
    im=Image.new('RGB',(w,h),base); d=ImageDraw.Draw(im); rnd=Random(1942)
    # Sparse, long fibres from the paper mould; not film noise that flickers per frame.
    for _ in range(7800):
        x,y=rnd.randrange(w),rnd.randrange(h); n=rnd.choice([1,1,2,3,5,9]); o=rnd.choice([-1,0,0,1]); c=rnd.choice([(231,223,204),(251,248,236),(236,229,214)])
        d.line((x,y,x+n,y+o),fill=c,width=1)
    # Blind-printed current in the lower margin, barely visible outside the circular plate.
    for j in range(20):
        pts=[]
        for x in range(692+j*6,1850-j*5,5):
            y=943+j*3+31*sin(x/179+j*.06)+11*sin(x/103+j*.09)
            pts.append((x,y))
        d.line(pts,fill=(232+j%3,226+j%3,209+j%3))
    return grain(im,6931,1.50,1.7)


def sky(im,cols,idx):
    skyc,mid,ink,red=cols; d=ImageDraw.Draw(im); rng=Random(967)
    top=mix(skyc,mid,.32); horizon=mix(skyc,(252,237,201),.42)
    for y in range(SEA+4):d.line((0,y,SW,y),fill=mix(top,horizon,y/(SEA+3)))
    # Long, very shallow carved cloud bands opening towards the rising sun.
    for j in range(56):
        x=rng.uniform(-130,SW); y=rng.uniform(26,395); length=rng.uniform(16,162)
        yy=int(y); bg=mix(top,horizon,min(1,y/SEA)); c=mix(bg,(255,249,224),rng.uniform(.22,.64))
        d.line([(x+n*length/16,yy+1.7*sin(n*.31+j)) for n in range(17)],fill=c,width=rng.choice([1,1,2]))
    # Thin bands of high cloud made from close, interrupted relief lines.
    for bx,by,ln in [(13,181,310),(552,117,281),(706,265,294),(221,123,142)]:
        for j in range(11):
            x=bx+abs(5-j)*9+rng.uniform(0,26); end=bx+ln-abs(5-j)*12-rng.uniform(0,22)
            if end<=x:continue
            pts=[(v,by+j*2+3*sin(v/59)+1.1*sin(v/16)) for v in np.arange(x,end,4)]
            if len(pts)>1:d.line(pts,fill=mix(skyc,(255,249,222),.42),width=1)
    moon=idx==6; x,y,r=(592,193,68) if moon else (339,213,50)
    col=(246,224,171) if moon else mix(red,(236,156,89),.27)
    for extra in ([11,6] if moon else [5]):
        d.ellipse((x-r-extra,y-r-extra,x+r+extra,y+r+extra),outline=mix(skyc,col,.30),width=1)
    d.ellipse((x-r,y-r,x+r,y+r),fill=col)
    for _ in range(270):
        yy=rng.uniform(-r+2,r-2); xx=(r*r-yy*yy)**.5-1; x0=rng.uniform(-xx,xx)
        d.line((x+x0,y+yy,x+min(xx,x0+rng.uniform(1,17)),y+yy),fill=mix(col,horizon,rng.uniform(.09,.34)))
    if moon:
        for _ in range(69):
            xx,yy=rng.randint(20,SW-20),rng.randint(20,330)
            if (xx-x)**2+(yy-y)**2<(r+20)**2:continue
            d.point((xx,yy),fill=(249,237,209));
            if _%10==0: d.line((xx-2,yy,xx+2,yy),fill=(243,229,196));d.line((xx,yy-2,xx,yy+2),fill=(243,229,196))


PEAKS=[
    [397,370,387,360,327,343,298,335,356,314,275,321,362,326,290,332,370,309,270,295,345,319],
    [352,323,307,360,401,376,413,394,362,385,362,410,376,347,377,322,298,348,306,352,378,343],
    [360,392,363,410,392,425,444,422,462,442,460,421,402,440,410,363,385,349,372,390,369,342],
    [433,443,414,452,463,448,469,481,493,499,507,475,467,436,453,409,431,418,405,422,407,392],
    [470,462,463,488,474,492,503,504,511,526,533,533,519,503,489,476,487,470,456,477,466,456]]


def mountain(im,i,cols):
    skyc,mid,ink,_=cols; rng=np.random.default_rng(8021+i); rr=Random(195+i)
    xs=np.arange(SW); ctr=np.array(PEAKS[i]); xp=np.linspace(-30,SW+20,len(ctr)); surf=np.interp(xs,xp,ctr)
    for step,amp in [(34,9),(12,3.8),(4,1.6)]:
        knots=np.arange(-step,SW+2*step,step);surf+=np.interp(xs,knots,rng.normal(0,amp,len(knots)))
    surf=surf.astype(int); low=SEA+2
    color=[mix(skyc,mid,.46),mix(mid,skyc,.11),mix(mid,ink,.27),mix(mid,ink,.51),mix(mid,ink,.72)][i]
    d=ImageDraw.Draw(im); pts=list(zip(xs.tolist(),surf.tolist()));d.polygon(pts+[(SW,low),(0,low)],fill=color)
    # Facets run from the crest down and right; narrow gouge marks describe their slope.
    for k in range(1,len(ctr)-1):
        if ctr[k]>ctr[k-1] or ctr[k]>ctr[k+1]:continue
        q=max(0,min(SW-1,int(xp[k]))); yy=surf[q]; width=rr.randint(20,55); dep=min(low-yy-1,rr.randint(32,110))
        if dep<5: continue
        for t in range(0,width,3):
            xx=q+t
            if xx>=SW:break
            y0=surf[xx]+2; end=min(low-1,yy+dep*(1-t/(width+1))+t*.65)
            if end<=y0:continue
            ex=min(SW-1,int(xx+(end-y0)*.38)); yy1=max(end,surf[ex]+1)
            d.line((xx,y0,ex,min(low-1,yy1)),fill=mix(color,ink,.12+i*.016),width=1 if t%2 else 2)
    for _ in range(340+48*i):
        x=rr.randint(0,SW-1); space=low-surf[x];
        if space<4:continue
        y=surf[x]+rr.uniform(3,space); ln=rr.uniform(4,27); side=rr.choice([-1,1]); ex=int(max(0,min(SW-1,x+ln*side)))
        ey=max(surf[ex]+2,min(low-1,y+ln*(.12 if side==1 else .30)))
        if y<low:d.line((x,y,ex,ey),fill=mix(color,ink,rr.uniform(.045,.14)),width=1)
    # A broken edge of light where the knife met the ridgeline.
    for j in range(22,SW-25,17):
        if rr.random()<.48:continue
        d.line([(v,int(surf[v])+1) for v in range(j,j+rr.randint(5,15))],fill=mix(color,skyc,.21),width=1)


def water(im,cols,idx):
    skyc,mid,ink,red=cols; rng=Random(2943); d=ImageDraw.Draw(im)
    far=mix(skyc,mid,.24); near=mix(mid,ink,.52)
    reflection=np.asarray(im.crop((0,SEA-120,SW,SEA))).astype('float32')[::-1]
    for y in range(SEA,D):
        t=((y-SEA)/(D-SEA))**.73;d.line((0,y,SW,y),fill=mix(far,near,t))
    # The far mountain feet dissolve into a shallow, broken inverted reflection.
    band=np.asarray(im.crop((0,SEA,SW,SEA+68))).astype('float32').copy()
    for j in range(68):
        a=.64*exp(-j/19)*(.82+.18*cos(j*1.4));r=np.roll(reflection[min(119,round(j*1.65))],round((2+j*.23)*sin(j*.8)),axis=0)
        band[j]=band[j]*(1-a)+a*r
    im.paste(Image.fromarray(band.clip(0,255).astype('uint8')),(0,SEA))
    # A winding light channel and groups of ripple cuts in perspective.
    for k in range(2200):
        z=rng.random()**1.45; y=SEA+z*(D-SEA);x=rng.uniform(-22,SW+1)
        ln=rng.uniform(1.5,17)*(1+z*1.7); base=mix(far,near,z**.73)
        c=mix(base,ink,rng.uniform(.12,.45)) if k%5==0 else mix(base,(249,232,197),rng.uniform(.22,.70))
        yy=.5+z*1.3; d.line([(x,y),(x+ln*.38,y-yy*.6),(x+ln*.78,y-yy*.45),(x+ln,y)],fill=c,width=1+(z>.70 and k%5==0))
    for k in range(195):
        z=rng.random()**1.2; y=SEA+z*(D-SEA); center=(592 if idx==6 else 340)+107*z+91*sin(z*6)*z
        x=center+rng.gauss(0,13+z*63); ln=rng.uniform(3,20)*(1+z)
        d.line((x,y,x+ln,y),fill=mix(skyc,(255,225,166),rng.uniform(.22,.7)),width=1 if z<.56 else 2)
    for j in range(16):
        bx=rng.uniform(25,SW-30);by=rng.uniform(625,D-15); ln=rng.uniform(43,140)
        for line in range(rng.randint(2,5)):
            pts=[(bx+k*ln/28,by+line*3+4*sin(k/7+j)+1.6*sin(k/3.5)) for k in range(29)]
            d.line(pts,fill=mix(mix(far,near,(by-SEA)/(D-SEA)),skyc,.45),width=1)
    for edge,top,tail in [(0,SEA-4,421),(SW,SEA-6,SW-398)]:
        s=1 if edge==0 else -1
        pts=[(edge,top-3),(edge+s*62,top-6),(edge+s*125,top-1),(edge+s*198,top+1),(edge+s*252,top+5),(tail,top+8),(edge+s*218,top+10),(edge+s*103,top+16),(edge,top+18)]
        d.polygon(pts,fill=mix(mid,ink,.49))
        for j in range(15):
            x=edge+s*rng.uniform(10,240);y=top+rng.uniform(4,10)
            d.line((x,y,x+s*rng.uniform(8,29),y+.3),fill=mix(mid,ink,.29))


def pine(d,x,y,h,ink,light,rng):
    # Windswept pine: a bent trunk, asymmetric branch pads and exposed needles.
    lean=rng.uniform(-.25,.18)*h; tx=x+lean; top=y-h
    d.polygon([(x-h*.042,y+1),(x+h*.038,y+1),(x+lean*.55,y-h*.49),(tx,top),(tx-1,top+1),(x+lean*.48-2,y-h*.48)],fill=ink)
    for j in range(7):
        f=.16+j*.112; yy=y-f*h; xx=x+lean*f; side=(-1 if j%2 else 1); reach=h*(1-f)*rng.uniform(.28,.52)+h*.055
        ex=xx+side*reach;ey=yy-h*rng.uniform(.055,.13);d.line((xx,yy,ex,ey),fill=ink,width=max(1,int(h*.018)))
        ww=h*(.12+.1*(1-f));hh=max(1.3,h*(.035+.029*(1-f)))
        for n in range(5):
            dx=(n-2)*ww*.30;dy=abs(n-2)*hh*.18+rng.random()*hh*.35
            d.ellipse((ex+dx-ww*.39,ey+dy-hh,ex+dx+ww*.39,ey+dy+hh*.08),fill=ink)
        if h>35:d.line((ex-ww*.5,ey-hh*.5,ex+ww*.42,ey-hh*.75),fill=light)
    d.ellipse((tx-h*.09,top-1,tx+h*.09,top+h*.041),fill=ink)


FRONT_TOP=550


def banks(cols):
    skyc,mid,ink,_=cols; rng=Random(512); h=D-FRONT_TOP
    im=Image.new('RGBA',(SW,h));d=ImageDraw.Draw(im)
    # Hand-placed shores leave the centre of the river open; foreground overlaps the plate.
    for points,dark,count in [([(-25,105),(15,97),(54,89),(91,92),(118,85),(164,91),(196,100),(236,106),(260,111),(203,114),(107,113),(-25,121)],.67,11),
                              ([(609,151),(667,144),(697,132),(742,125),(784,115),(827,113),(874,104),(939,86),(999,91),(SW,72),(SW,203),(1010,195),(956,181),(911,172),(827,166),(746,154),(680,155)],.79,17),
                              ([(681,376),(741,348),(797,325),(837,293),(888,269),(931,254),(986,233),(SW,226),(SW,h+2),(672,h+2)],1.,19)]:
        color=mix(mid,ink,dark);d.polygon(points,fill=color); top=[]
        for x in range(SW):
            ss=[]
            for (x1,y1),(x2,y2) in zip(points,points[1:]+points[:1]):
                if min(x1,x2)<=x<max(x1,x2):ss.append(y1+(x-x1)*(y2-y1)/(x2-x1))
            if len(ss)>1:top.append((x,min(ss),max(ss)))
        for x,yt,yb in top[::3]:
            if yb-yt<3 or rng.random()<.34:continue
            y=rng.uniform(yt+1,yb-1);d.line((x,y,x+rng.uniform(3,14),min(yb,y+rng.uniform(-.5,2))),fill=mix(color,mid,.18))
        if top:
            for _ in range(count):
                rank=rng.uniform(.12,.95); x,yt,yb=top[int(rank*(len(top)-1))]; hh=rng.uniform(12,38) if dark<.9 else rng.uniform(37,83)
                if yb-yt>5:pine(d,x,yt+1,hh,color,mix(color,mid,.31),rng)
    return im


class Landscape:
    def __init__(self,idx,palette):
        self.idx=idx; self.cols=tuple(ImageColor.getrgb(c) for c in palette)
        im=Image.new('RGB',(SW,D));sky(im,self.cols,idx)
        for i in range(len(PEAKS)):mountain(im,i,self.cols)
        water(im,self.cols,idx);self.base=grain(im,271,2.8,2.1);self.banks=banks(self.cols)
        rng=Random(739); self.glints=[(rng.uniform(10,D-30),rng.uniform(SEA+8,865),rng.uniform(3,35),rng.uniform(0,6.3),rng.uniform(.50,1.2)) for _ in range(95)]

    def frame(self,t,draw_motif):
        bx=round(PAD+28*sin(t*.049-.9)); nx=round(PAD+49*sin(t*.049-.9))
        im=self.base.crop((bx,0,bx+D,D));d=ImageDraw.Draw(im); skyc,mid,ink,_=self.cols
        for x,y,n,p,sp in self.glints:
            a=(.5+.5*sin(t*sp+p))**1.8
            if a<.12:continue
            xx=x+(PAD-bx)+4*sin(t*sp+p); ln=n*a
            d.line((xx-ln*.5,y,xx+ln*.5,y),fill=mix(mix(mid,skyc,.33),skyc,.45+.53*a),width=1+(y>746))
        draw_motif(im,self.idx,t,self.cols,bx-PAD)
        area=self.banks.crop((nx,0,nx+D,D-FRONT_TOP));im.paste(area,(0,FRONT_TOP),area)
        # Fine reeds in the close plane catch just a little wind; clipped by the round window.
        for j in range(16):
            root=212+(j*19)%92+(PAD-nx)*.75; by=928+(j%5)*3; h=50+(j*37)%102
            bend=18*sin(j*4.2)+4*sin(t*1.05+j*.36);c=mix(ink,mid,.17+(j%5)*.05)
            pts=[(root+bend*u*u+5*sin(j)*u,by-u*h) for u in np.linspace(0,1,10)];d.line(pts,fill=c,width=2)
            xx,yy=pts[-1];dirx=-1 if bend<0 else 1
            for k in range(7):
                u=k/7;xx1=xx+dirx*(1-u)*4;yy1=yy+u*17
                d.line((xx1,yy1,xx1+dirx*(5-1.5*u),yy1-5+u*2),fill=c,width=2)
        return im
