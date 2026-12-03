"""Two hulls in the same water. The ferry pole plants; its recovery does not tow the river."""
from math import sin,cos,pi,floor,hypot,radians
from PIL import ImageDraw
import objects as o
from marks import tile,put,mirror,ease

TAU=2*pi; PERIOD=3.65; PLANT=.64; PHI=.17


def cruise(t,sail):
    if sail: return -8.6*(t-5)-1.2*sin(.55*t-.4)
    phase=t/PERIOD+PHI
    return 8.2*(t-5)-1.10*cos(TAU*(phase-.12))  # push and glide, always forward


def pole(t,x0,y0,scale):
    phase=t/PERIOD+PHI;cycle=floor(phase);p=phase-cycle
    def planted(n):return x0+cruise((n-PHI)*PERIOD,False)+22*scale
    v=max(0,(p-PLANT)/(1-PLANT));lift=sin(pi*v)**2
    return planted(cycle)+(planted(cycle+1)-planted(cycle))*ease(v), y0+11*scale-17*lift,p


def ferryman(p,tip,phase):
    tx,ty=tip;lean=cos(TAU*(phase-.05)); hips=(18+1.6*lean,-15+1.0*sin(TAU*phase))
    shoulder=(hips[0]+1.5+5.0*lean,hips[1]-14+.7*lean);sx,sy=shoulder
    dx,dy=sx+10-tx,sy+4-ty;norm=hypot(dx,dy);dx/=norm;dy/=norm
    def along(d):return (tx+d*dx,ty+d*dy)
    lower,upper=along(32),along(48)
    p.mark([tip,along(84)],(71,71,59),2.6);p.mark([along(4),along(82)],(158,138,96),.9,223)
    p.mark([hips,(13,-7),(11,-1)],(48,63,65),4.5);p.mark([hips,(23,-7),(25,-2)],(47,57,57),4)
    p.mark([hips,(hips[0]+.8,(sy+hips[1])/2),shoulder],o.BLUE,8.4)
    p.mark([(sx-2,sy+2),(sx+2,sy+9),lower],(66,82,79),3.7)
    p.mark([(sx+1,sy+2),(sx+9,sy+7),upper],(46,63,64),3.3)
    for hand in (lower,upper):p.dot(*hand,1.8,(166,135,99))
    hx,hy=sx+1.4,sy-7.2;p.dot(hx,hy,3.6,(71,66,56));p.mark([(sx,sy),(hx,hy+2)],o.INK,3)
    p.mass([(hx-9.5,hy-1),(hx-2,hy-6.2),(hx+2,hy-6),(hx+10,hy-1.4)],(132,105,68));p.mark([(hx-9,hy-1),(hx+10,hy-1.4)],o.BRONZE,1.6)


def wake(im,x0,y,t,sail,scale):
    d=ImageDraw.Draw(im,'RGBA');sign=-1 if sail else 1;spacing=.95
    for i in range(floor(t/spacing)-4,floor(t/spacing)+1):
        when=i*spacing;age=t-when
        if not 0<=age<3.6:continue
        u=age/3.6;power=sin(pi*u)**.75;xx=x0+cruise(when,sail)-sign*(62*scale+3.8*age); yy=y+8*scale
        for shore in (-1,1):
            reach=3+age*4.8;trail=6+age*7
            pts=o.curve((xx,yy+shore*1.2),(xx-sign*trail*.3,yy+shore*reach*.53),(xx-sign*trail*.72,yy+shore*reach),(xx-sign*trail,yy+shore*reach*1.03),12)
            d.line(pts,fill=(92,111,109,round(52*power)),width=1)


def watercraft(im,x0,y0,t,sail):
    scale=1. if sail else 1.11; x=x0+cruise(t,sail)
    heave=.86*sin(t*1.58+.35)+.39*sin(t*2.52-.8)
    roll=(-1.2+.67*sin(t*.79)+.29*cos(t*1.25)) if sail else .52*sin(t*1.25)+.22*sin(TAU*(t/PERIOD+PHI))
    y=y0+heave
    if sail: spr=o.sprite('sail')
    else:
        px,py,phase=pole(t,x0,y0,scale);a=radians(roll);u=(px-x)/scale;v=(py-y)/scale
        tip=(u*cos(a)+v*sin(a),-u*sin(a)+v*cos(a));p=o.Hand(852)
        o.boat(p,ferryman=lambda hand:ferryman(hand,tip,phase));spr=p.done()
        # A contact ring is emitted from a fixed riverbed point, not stuck to the boat.
        age=phase*PERIOD
        if age<1.05:
            d=ImageDraw.Draw(im,'RGBA');r=1+age*11;d.arc((px-r,py-r*.25,px+r,py+r*.25),10,265,fill=(96,112,105,round(58*(1-age/1.05))),width=1)
    mark=tile(spr,x,y,scale,roll);wake(im,x0,y0,t,sail,scale)
    mirror(im,mark,y+9*scale,t,.25);put(im,mark)
