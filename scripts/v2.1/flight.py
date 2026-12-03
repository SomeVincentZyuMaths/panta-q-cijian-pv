"""Airborne marks: flap, recover and glide; line tension instead of translating a kite string."""
from math import atan2, sin, cos, pi, degrees
from PIL import ImageDraw
import objects as o
from marks import tile, put, ease

TAU=2*pi


def butterflies(im,x,y,t):
    for j in (1,0):
        u=t+j*1.53;phase=TAU*(1.37+.14*j)*t+.67*sin(u*1.11)+j*2.2
        xx=x+107*j+27*sin(.52*u-.6)+7*sin(1.14*u+.4)+1.4*sin(phase)
        yy=y-69*j+18*cos(.48*u+.6)+7*sin(.98*u)-1.8*cos(phase-.48)
        p=o.Hand(402+j);o.wings(p,phase,bool(j));roll=(-17 if j==0 else 15)+9*sin(.56*u)+2.6*cos(phase-.35)
        put(im,tile(p.done(),xx,yy,.82 if j else 1.14,roll))


def wind_kite(im,x,y,t):
    # The far end actually belongs to the painted bank. Only the bridle moves.
    ax,ay=x+228,y+548;gust=.67*sin(.63*t-.48)+.33*sin(1.13*t+.55)
    ang=.037*gust;vx,vy=x-ax,y-ay
    xx=ax+vx*cos(ang)-vy*sin(ang);yy=ay+vx*sin(ang)+vy*cos(ang)+2.7*(1-gust)
    tension=12+9*(1-gust); ex,ey=xx,yy+5
    line=o.curve((ax,ay),(ax-.31*(ax-ex)-tension*.7,ay-.25*(ay-ey)),(ex+.31*(ax-ex)-tension,ey+.39*(ay-ey)),(ex,ey),65)
    d=ImageDraw.Draw(im,'RGBA')
    for i,(a,b) in enumerate(zip(line,line[1:])):
        d.line((a,b),fill=(91,94,83,round(17+83*i/64)),width=1)
    p=o.Hand(852);o.kite(p,t*2.4+.8*sin(.77*t-.6));put(im,tile(p.done(),xx,yy,1.06,-9+6.8*gust+1.4*sin(t*2.2)))


def gait(t,j):
    clock=t+.29*j+.11*j*j; group=3.48+.13*j; u=clock%group
    env=ease(u/.31)*(1-ease((u-1.78)/.45)); phase=TAU*(1.52+.067*j)*clock+.24*sin(clock*.77)
    return env,phase


def goose(env,phase):
    # The tips lag the shoulder, and the return stroke folds at the wrist. Wing tips
    # cross the body line on the downstroke instead of shrinking one rigid V shape.
    flap=env*sin(phase+.19*sin(phase));tip=env*sin(phase-.43);fold=env*(.5+.5*cos(phase-.2))
    p=o.Hand(116); cv=o.curve
    def wing(side,back):
        k=.71 if back else 1.; lift=flap*(.79 if back else 1);lag=tip*(.84 if back else 1)
        def at(u,v):return (side*u*k+(-2 if back else 0),v*k+(-2 if back else 1))
        root=at(0,1); elbow=at(15,-6-15*lift);wrist=at(35-5*fold,-12-28*lift);end=at(54-8*fold,-14-38*lag)
        path=cv(root,at(9,-2-8*lift),elbow,wrist,10)+cv(wrist,at(41-5*fold,-15-32*lag),at(49-7*fold,-14-35*lag),end,9)
        path+=cv(end,at(49-7*fold,-8-32*lag),at(43-6*fold,-5-28*lag),at(35-5*fold,-3-23*lift),8)
        path+=cv(path[-1],at(22,-1-12*lift),at(14,9),at(3,6),9)
        p.mass(path,(91,107,105) if back else (47,63,64),237 if back else 250)
        for k2 in range(3):
            a=at(29+k2*2.5,-7-22*lift);b=at(51-5*fold-k2*3.1,-12-36*lag+k2*2)
            p.mark(cv(a,at(39,-10-26*lag),b,b,9),(121,134,124) if back else (101,118,113),1.15,220)
    wing(1,True)
    p.mass(cv((-21,7),(-10,3),(-3,-2),(14,0))+cv((14,0),(26,-1),(29,-11),(36,-10))+[(41,-8),(46,-7),(39,-5)]+cv((39,-5),(28,-5),(26,2),(17,5))+[(-8,10),(-25,14),(-16,8)],(51,66,65))
    wing(-1,False)
    p.mark(cv((-15,8),(-6,9),(9,6),(20,2)),(169,173,157),1.8);p.dot(36,-8,1,(44,52,49))
    return p.done()


FORMATION=[(0,0,1.07),(-78,-43,.80),(-139,-63,.64),(-149,20,.49)]


def flock(im,x,y,t):
    for j in (3,2,1,0):
        ox,oy,k=FORMATION[j];u=t-.31*j;env,phase=gait(t,j)
        xx=x+54+ox+(t-5)*25.5+5*sin(.39*u)+.55*env*sin(phase-.85)
        yy=y+oy-24*sin(.26*u-.72)+2.4*sin(.61*u+.7*j)+1.65*env*cos(phase-.33)
        vx=25.5+1.95*cos(.39*u);vy=-6.24*cos(.26*u-.72)+1.46*cos(.61*u+.7*j)
        pitch=.65*degrees(atan2(vy,vx))+1.55*env*sin(phase-.43)
        put(im,tile(goose(env,phase),xx,yy,k,pitch))
