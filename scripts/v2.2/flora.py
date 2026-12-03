"""Camellia, meadow and lotus: botanical silhouettes differentiated by petal and leaf structure."""
from math import cos,sin,pi,atan2
from press import TAU,path,leaf,stem,blend


def flower(p,x,y,r,phase):
    # A mountain camellia: separate folded, overlapping cups, not concentric rosettes.
    g=p.r;pal=[(126,52,64),(163,62,69),(188,72,75),(203,88,82),(223,125,104),(234,153,129)]
    for row,(count,length,width) in enumerate([(8,1.,.48),(6,.72,.39),(5,.45,.24)]):
        for j in range(count):
            a=phase+j*TAU/count+row*.51+g.uniform(-.14,.14);co,si=cos(a),sin(a)
            ln=r*length*g.uniform(.89,1.06);ww=r*width*g.uniform(.85,1.13)
            def xy(u,v):return x+(co*u-si*v),y+.80*(si*u+co*v)
            outline=path(xy(0,-.15*ww),xy(.28*ln,-.40*ww),xy(.72*ln,-1.03*ww),xy(.94*ln,-.58*ww),
                         xy(1.09*ln,-.19*ww),xy(.96*ln,.05*ww),xy(.98*ln,.24*ww),xy(.89*ln,.89*ww),xy(.52*ln,.75*ww),xy(.21*ln,.28*ww))
            c=g.choice(pal[max(0,row-1):min(6,row+4)]);p.mass(outline,c)
            p.mark(outline[16:42],blend(c,(255,199,163),g.uniform(.37,.7)),max(1.,r*.087))
            for _ in range(4):
                z=g.uniform(-.44,.42)*ww;u=g.uniform(.58,.89);p.mark(path(xy(.23*ln,0),xy(.43*ln,z*.3),xy(.66*ln,z),xy(u*ln,z)),blend(c,(238,166,124),g.uniform(.22,.6)),g.uniform(1.,2.1),190)
    cx=x-r*.08;cy=y+r*.04
    for j in range(29):
        a=g.random()*TAU;rad=g.random()**.5*r*.23;xx=cx+cos(a)*rad;yy=cy+sin(a)*rad*.66
        p.mark([(cx,cy+3.2),(xx,yy)],(198,140,64),1.2);p.dab(xx,yy,g.uniform(.9,2.3),g.uniform(1.,2.2),g.choice([(239,194,91),(245,212,133),(186,127,63)]))


def camellias(p):
    g=p.r;bark=(76,66,58)
    branches=[(path((1970,110),(1784,206),(1670,238),(1550,353),(1441,443),(1316,469),(1193,531)),25),
              (path((1804,189),(1685,184),(1592,156),(1482,192),(1423,214),(1374,246),(1328,248)),12),
              (path((1636,287),(1614,369),(1640,441),(1574,521),(1540,564),(1490,585),(1440,599)),11),
              (path((1730,233),(1776,286),(1811,336),(1801,403)),8),
              (path((1448,427),(1415,410),(1367,370),(1334,354)),8)]
    for pts,w in branches:
        stem(p,pts,w,bark)
        for k in range(4,len(pts)-3,3):
            x,y=pts[k];a=g.choice([-1,1]);tip=(x-g.uniform(20,48),y+a*g.uniform(21,53))
            stem(p,path((x,y),(x-9,y),(tip[0]+6,tip[1]-a*4),tip),max(2,w*.20),bark)
            angle=atan2(tip[1]-y,tip[0]-x)+g.uniform(-.6,.6);lc=g.choice([(50,79,63),(60,91,71),(76,101,71),(67,86,66),(86,112,86)])
            leaf(p,*tip,angle,g.uniform(37,71),g.uniform(15,29),lc)
            if k%2:leaf(p,*tip,angle+a*1.06,g.uniform(26,47),g.uniform(10,20),lc)
    for x,y,r,a in [(1671,205,60,-.4),(1427,216,39,1.3),(1566,491,52,1.),(1344,393,39,2.),(1290,479,62,.3),(1797,376,25,1.2)]:
        flower(p,x,y,r,a)
    for x,y,k in [(1199,528,1),(1435,598,.9),(1321,248,.8),(1482,458,.65)]:
        p.dab(x,y,13*k,19*k,(128,53,61),.5);p.mark(path((x-7*k,y+7*k),(x-12*k,y-2*k),(x+1*k,y-15*k),(x+6*k,y-15*k)),(210,107,106),4*k)
        leaf(p,x+4,y+10,-.92,17*k,8*k,(78,102,68))


def reeds(p,x,y,count,scale=1.,green=False):
    g=p.r
    for _ in range(count):
        a=x+g.uniform(-24,24)*scale;b=y+g.uniform(-3.5,4)*scale;h=g.uniform(19,79)*scale;lean=g.uniform(-23,32)*scale
        base=(94,113,77) if green else (142,119,79);c=blend(base,(204,182,125),g.random()*.6)
        trace=path((a,b),(a+lean*.04,b-h*.37),(a+lean*.55,b-h*.70),(a+lean,b-h));p.mark(trace,c,max(.9,2.3*scale),230)
        if g.random()<.52:
            p.mark(trace[-7:],blend(c,(124,86,63),.63),4.4*scale);p.mark([(a,b),(a+lean*.45-7*scale,b-h*.48)],base,2*scale)


def meadow(p):
    g=p.r
    # Groups lie along an oblique hillside rather than a uniform confetti field.
    for ax,ay,n,z in [(1233,829,22,.44),(1331,852,29,.56),(1466,871,49,.78),(1662,841,33,.66),(1748,919,57,1),(1838,976,26,1.17)]:
        for _ in range(n):
            x=ax+g.gauss(0,48*z);y=ay+g.gauss(0,9*z);h=g.uniform(7,31)*z;c=g.choice([(79,110,70),(114,137,77),(135,154,88)])
            p.mark([(x,y),(x+3*z,y-h*.73),(x+7*z,y-h)],c,1.4*z)
            if g.random()<.67:
                col=g.choice([(217,188,80),(233,210,112),(235,222,164),(201,181,92)]);p.dab(x+7*z,y-h,1.9*z,1.4*z,col,g.random())
                p.dab(x+9*z,y-h+1.7*z,1.4*z,1.3*z,col)


def willow(p):
    g=p.r
    branches=[path((1959,-54),(1913,43),(1867,77),(1707,96),(1602,100),(1543,129),(1490,164)),
              path((1933,0),(1858,38),(1774,29),(1693,22),(1625,22),(1580,50),(1541,72))]
    for j,twig in enumerate(branches):
        stem(p,twig,18-j*6,(70,86,70))
        for k in range(3,len(twig)-1,2):
            x,y=twig[k];dr=g.uniform(-96,-20);h=g.uniform(91,245)*(1-.24*j)
            silk=path((x,y),(x+dr*.62,y+h*.18),(x+dr*.53,y+h*.67),(x+dr,y+h));p.mark(silk,(107,133,93),1.8)
            for z in range(2,16,2):
                xx,yy=silk[z];a=g.uniform(1.9,2.7) if z%4 else g.uniform(.9,1.34)
                leaf(p,xx,yy,a,g.uniform(20,40)*(1-.23*j),g.uniform(4.2,7.4),g.choice([(98,129,92),(117,146,100),(136,156,103),(80,116,91)]))


def lotus(p):
    g=p.r
    for x,y,r in [(1383,837,36),(1534,818,47),(1730,821,58),(1618,858,76),(1847,863,89),(1473,914,86),(1743,948,108),(1925,984,86)]:
        tilt=g.uniform(-.19,.14);cy=y-r*.06;slit=g.uniform(-2.0,2.3);points=[];flat=g.uniform(.19,.33)
        c=g.choice([(66,109,97),(95,140,116),(115,149,115),(78,124,108)]);hub=(x+r*.11,y-r*.03)
        for i in range(65):
            t=slit+.12+i*(TAU-.23)/64;rad=r*(1+.054*sin(5*t+tilt)+.033*sin(9*t+2))
            points.append((x+rad*cos(t),cy+rad*(flat*sin(t)+tilt*cos(t))+.045*r*sin(t*5+.4)))
        # These are mostly floating pads: their undersides touch the water. No dangling parasol handles.
        for j in range(4):
            off=flat*r+3.4*j;w=r*(.83-.16*j);p.mark([(x-w,y+off),(x+w*.23,y+off+.8),(x+w*.78,y+off)],(96,136,119),max(1.,r*.038),124-18*j)
        p.mass([hub]+points,c);p.mass([hub]+points[9:31],blend(c,(165,175,126),.31),228)
        p.mark(points[21:44],blend(c,(198,199,150),.57),r*.038)
        for j in (1,3,5,7,10):
            xx,yy=points[(j*6)%65];qq=path(hub,(x+(xx-x)*.27,y-2),(x+(xx-x)*.57,y+(yy-y)*.72),(xx,yy))
            p.mark(qq[:g.randint(10,15)],blend(c,(188,193,146),.38),r*.021,203)
            if j%3==1:
                ax,ay=qq[7];p.mark([(ax,ay),(ax+(xx-x)*.11+4,ay+(yy-y)*.22+2)],blend(c,(181,193,145),.34),1.4,192)
        p.dab(*hub,max(1.3,r*.035),max(.85,r*.017),blend(c,(206,192,134),.47))
        for _ in range(7):
            xx=x+g.uniform(-r*.61,r*.61);yy=y+g.uniform(-r*.10,r*.09);p.mark([(xx,yy),(xx+g.uniform(3,9),yy-1)],(157,174,134),1.3,172)
    # The narrow pink bud and the open flower sit above their own fixed stalks.
    for x,y,k,a in [(1514,813,.8,.15),(1686,752,1.32,-.14),(1812,821,.94,.1)]:
        stem(p,path((x-18*k,y+102*k),(x-9*k,y+76*k),(x+5*k,y+42*k),(x,y+4*k)),2.9*k,(93,124,94))
        for j in (-3,3,-2,2,-1,1,0):
            ang=-pi/2+j*(.41 if k>1 else .14)+a;leaf(p,x,y,ang,(31-abs(j)*2.9)*k,(12-abs(j)*.8)*k,[(213,141,141),(218,154,152),(231,176,160),(188,117,127)][abs(j)],(249,213,187))
        if k>1:
            p.dab(x-1,y-4,6*k,2*k,(206,161,88));p.mark([(x-7*k,y-1),(x,y+3*k),(x+8*k,y-1)],(153,130,92),2*k)
