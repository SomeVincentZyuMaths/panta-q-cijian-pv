"""Figurative marks in the same material as the ground: broken bristles, not vector icons."""
from functools import lru_cache
from math import sin,cos,pi,atan2
from random import Random
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw
from pigment import W,H

N=288; MID=N/2; tooth=None;fibre=None;rough_x=None;rough_y=None;rocks=None
INK=(39,45,43);BLUE=(57,80,89);BRONZE=(147,89,60);RUST=(164,76,44);PEARL=(231,223,202);BRASS=(210,164,90);JADE=(57,108,92)


def configure(src):
    global tooth,fibre,rough_x,rough_y,rocks
    sample=src[770:1058,1128:1416].astype('float32'); g=cv.cvtColor(sample,cv.COLOR_RGB2GRAY);tooth=np.clip((g-cv.GaussianBlur(g,(0,0),2.1))*.66,-20,20)
    broad=cv.GaussianBlur(g,(0,0),4.2);fibre=np.clip((broad-cv.GaussianBlur(broad,(0,0),19))*.52,-20,20)
    yy,xx=np.mgrid[:N,:N].astype('float32');rough_x=xx+np.clip(tooth*.051,-1.4,1.4);rough_y=yy+np.clip(np.roll(tooth,13,axis=1)*.048,-1.3,1.3)
    rocks=src[1424:1679,1050:1490].copy()


def blend(a,b,t):return tuple(round(x+(y-x)*t) for x,y in zip(a,b))


def curve(a,b,c,d,n=22):
    pts=[]
    for i in range(n+1):
        t=i/n;v=1-t;pts.append((v**3*a[0]+3*v*v*t*b[0]+3*v*t*t*c[0]+t**3*d[0],v**3*a[1]+3*v*v*t*b[1]+3*v*t*t*c[1]+t**3*d[1]))
    return pts


class Hand:
    def __init__(self,seed):
        self.im=Image.new('RGBA',(N*2,N*2));self.d=ImageDraw.Draw(self.im);self.r=Random(seed)
    @staticmethod
    def trans(pts):return [(round((x+MID)*2),round((y+MID)*2)) for x,y in pts]
    def mass(self,pts,c,a=247):self.d.polygon(self.trans(pts),fill=(*c,a))
    def mark(self,pts,c,w=2,a=245):
        # Pressure lifts at both endpoints; the central drag leaves tapering bristles.
        if len(pts)<2:return
        if len(pts)==2:pts=[(pts[0][0]+(pts[1][0]-pts[0][0])*i/10,pts[0][1]+(pts[1][1]-pts[0][1])*i/10) for i in range(11)]
        A=[];B=[]
        for j,(x,y) in enumerate(pts):
            xp,yp=pts[max(0,j-1)];xn,yn=pts[min(len(pts)-1,j+1)];angle=atan2(yn-yp,xn-xp)+pi/2;u=j/(len(pts)-1)
            width=w*(.19+.81*sin(u*pi)**.60)*(1+.08*sin(j*2.2))*.5
            A.append((x+width*cos(angle),y+width*sin(angle)));B.append((x-width*cos(angle),y-width*sin(angle)))
        self.mass(A+B[::-1],c,a)
    def dot(self,x,y,r,c,a=240):self.d.ellipse(self.trans([(x-r,y-r*.8),(x+r,y+r*.8)]),fill=(*c,a))
    def done(self):
        arr=np.array(self.im.resize((N,N),Image.Resampling.LANCZOS));active=arr[:,:,3]>0
        shade=tooth+fibre;arr[:,:,:3]=np.clip(arr[:,:,:3].astype('float32')+shade[:,:,None],0,255).astype('uint8')
        # A little bare canvas shows within the thicker strokes; this is stationary per object.
        arr[:,:,3]=np.uint8(np.clip(arr[:,:,3].astype('float32')*(.93+.07*np.tanh((shade+4)/9)),0,255));arr[~active,3]=0
        alpha=arr[:,:,3].astype('float32')/255;premul=arr.astype('float32');premul[:,:,:3]*=alpha[:,:,None];out=cv.remap(premul,rough_x,rough_y,cv.INTER_LINEAR);out[:,:,:3]*=255/np.maximum(out[:,:,3:4],1);return Image.fromarray(np.uint8(np.clip(out,0,255)))


def boat(p,sail=False,ferryman=None):
    # Watercolour hull in three broken drags, never an opaque outline.
    p.mass(curve((-80,-4),(-52,6),(28,6),(76,-7))+curve((76,-7),(54,9),(-31,15),(-66,8)),INK)
    p.mark(curve((-91,-6),(-52,3),(32,9),(84,-10)),BRONZE,4);p.mark(curve((-65,2),(-36,6),(30,7),(66,-1)),PEARL,1.6)
    p.mark([(-60,7),(-10,12),(48,5)],(84,77,65),2.2)
    if sail:
        p.mark([(-3,3),(11,-106)],INK,3.2);p.mark([(-62,-1),(9,-96)],BLUE,1.2)
        p.mass([(-48,-6),(-33,-39),(5,-95),(8,-6)],(228,208,167));p.mass([(10,-94),(14,-74),(25,-12),(10,-6)],(178,146,107))
        for j in range(1,7):
            yy=-7-j*12;xl=-47+j*7.2;p.mark(curve((xl,yy),(xl+9,yy-2),(-1,yy-4),(8,yy-5)),blend(BRONZE,PEARL,.42),1.6)
        p.mark(curve((-47,-8),(-39,-30),(-7,-87),(6,-96)),BRONZE,1.8);p.mark([(12,-105),(24,-102),(13,-99)],RUST,3)
        p.mass([(28,-1),(30,-8),(39,-11),(55,-6),(58,-1)],(98,89,69));p.mark([(30,-7),(43,-11),(56,-5)],PEARL,1.9)
    else:
        p.mass(curve((-46,-1),(-42,-22),(-15,-28),(-2,-1)),(99,83,64),242)
        for j in range(6):p.mark(curve((-45+j*5,-2),(-42+j*4,-12),(-37+j*4,-18),(-30+j*5,-14)),blend(BRONZE,PEARL,.38),1.6)
        if ferryman is None:
            p.mark([(12,-2),(18,-25),(22,-38)],BLUE,7);p.dot(22,-39,3.8,INK);p.mass([(11,-40),(21,-46),(31,-40)],(123,98,68))
            p.mark([(21,-27),(30,-20),(39,-28)],INK,3);p.mark([(5,19),(56,-55)],(66,65,54),2.1)
        else:ferryman(p)
    for j in range(9):
        x=p.r.uniform(-63,52);p.mark([(x,10+j%3),(x+p.r.uniform(4,14),10+j%3)],(122,116,94),1.2,145)


def wings(p,phase,cool):
    # Asymmetric swallowtails, ruled in dry mineral blue / burnt sienna.
    f=(1+cos(phase))/2;wide=.44+.56*f
    for side in [-1,1]:
        def xy(pts):return [(side*wide*(.85 if side==1 else 1)*x,y+(1-f)*x*.12) for x,y in pts]
        base=(67,81,82) if cool else (92,58,45);field=(74,127,130) if cool else (191,113,62);shine=(193,200,180) if cool else (231,174,99)
        fore=curve((2,1),(14,-21),(45,-55),(68,-54))+curve((68,-54),(65,-34),(52,-3),(35,3))+curve((35,3),(18,7),(7,3),(2,1))
        hind=curve((3,4),(22,-1),(49,1),(49,12))+curve((49,12),(48,26),(39,32),(33,31))+[(24,44),(23,33)]+curve((23,33),(10,32),(7,15),(3,4))
        p.mass(xy(hind),base);p.mass(xy(fore),base)
        for j,(ex,ey) in enumerate([(60,-46),(56,-35),(49,-22),(43,-12),(35,-5)]):
            leaf=curve((5,1),(17,-9-j),(ex-11,ey-2),(ex,ey))+curve((ex,ey),(ex+1,ey+5),(21,-1+j),(5,1))
            p.mass(xy(leaf),blend(field,shine,[.16,.62,.26,.67,.18][j]),239)
        for j in range(4):p.mark(xy(curve((6,6),(18,5+j*2),(30,15+j*2),(39-j*3,19+j*3))),blend(shine,field,.32),2,226)
        for j in range(6):
            xx,yy=xy([(58-j*1.65,-36+j*5.1)])[0];p.dot(xx,yy,1.35 if j%2 else 1.9,PEARL)
    p.mark(curve((0,-16),(-2,-6),(0,10),(0,21)),INK,4.1)
    p.mark(curve((-1,-11),(-3,-19),(-6,-21),(-7,-24)),INK,1.2);p.mark(curve((1,-12),(4,-22),(9,-25),(11,-24)),INK,1.15)


def bridge(p):
    top=curve((-92,4),(-50,-7),(-30,-51),(2,-50))+curve((2,-50),(41,-50),(54,-9),(93,-3));bottom=curve((93,-3),(78,7),(49,1),(39,1))+curve((39,1),(24,-38),(-14,-55),(-43,0))+[(-67,7),(-92,5)]
    p.mass(top+bottom,(120,124,112));p.mark(top,(76,82,77),4);p.mark([(a,b+3) for a,b in top],PEARL,2)
    for j in range(6,len(top)-4,2):
        x,y=top[j];p.mark([(x-2,y+3),(x+2,y+8)],(85,89,78),1.3,208)
    for sg in [-1,1]:
        for _ in range(22):
            x=sg*p.r.uniform(62,105);y=p.r.uniform(1,8);p.mark([(x-8,y+2),(x+6,y-2)],p.r.choice([BLUE,(114,113,94),(169,161,135)]),p.r.uniform(1,4),178)
    p.mark([(-9,-51),(-8,-59)],INK,2);p.dot(-8,-60,1.7,INK)


def home(p):
    # The light is a real lit aperture in a small riverside home, not a floating lantern icon.
    p.mass([(-66,2),(-47,-1),(-15,-6),(41,-4),(70,0),(91,6),(31,12),(-52,10)],(121,113,99))
    p.mass([(-40,-6),(-40,-32),(-9,-50),(25,-29),(23,0)],(208,197,175));p.mass([(24,0),(24,-32),(50,-36),(52,-7)],(117,110,93))
    p.mass([(-57,-31),(-35,-39),(-9,-57),(8,-54),(36,-35),(63,-41),(53,-32),(25,-25),(-12,-47),(-34,-31)],(61,68,65))
    p.mark(curve((-58,-30),(-40,-30),(-25,-44),(-10,-54)),BLUE,3.3);p.mark([(-11,-54),(6,-50),(29,-36)],(182,179,159),2.2)
    p.mass([(-25,-6),(-25,-24),(-14,-26),(-14,-6)],(91,77,62));p.mass([(0,-24),(16,-22),(16,-9),(0,-10)],(143,82,44));p.mass([(2,-22),(13,-21),(13,-12),(2,-13)],(253,207,113));p.mark([(8,-22),(8,-11)],(117,84,53),1.3)
    for j in range(18):
        x=p.r.uniform(-82,78);y=p.r.uniform(3,12);p.mark([(x-5,y+3),(x+8,y-2)],p.r.choice([BLUE,BRONZE,(155,143,120)]),p.r.uniform(.9,3.4),188)
    for x,h in [(-52,38),(-62,27),(59,26)]:
        p.mark([(x+3,1),(x,-h*.49),(x+3,-h)],(89,92,77),2.2)
        p.mark([(x,-h*.44),(x-7,-h*.74),(x-11,-h*.78)],(106,103,83),1.4)


def kite(p,ph):
    # A handmade paper bird, its bowed bamboo spars just visible through the pigment.
    for sg in [-1,1]:
        def side(pts):return [(sg*x,y) for x,y in pts]
        p.mass(side(curve((0,-53),(15,-37),(32,-26),(55,-18))+[(41,-6),(38,17),(15,31),(4,15)]),(206,169,120))
        p.mass(side([(0,-53),(25,-35),(55,-18),(33,-21),(12,-32)]),RUST)
        p.mass(side([(51,-17),(36,-5),(30,12),(15,31),(17,8),(27,-10)]),(82,80,66))
        p.mark(side(curve((0,-35),(19,-34),(19,-7),(40,-12))),BRONZE,2.6);p.dot(sg*19,-13,2.5,INK)
        tip=28+8*sin(ph+.9*sg);p.mark(side(curve((15,30),(17,48),(tip-10,48),(tip,60))),RUST,2.4)
    p.mark([(0,-50),(0,27)],INK,1.7);p.mark([(-48,-16),(0,-6),(49,-16)],(105,88,65),1.4)


def moon(p):
    # Broken rim and irregular colour, so even the moon is laid on as paint, not a filled disc.
    r=46;pts=[]
    for j in range(186):
        a=2*pi*j/185;k=r+sin(a*7)*.65+sin(a*18)*.43;pts.append((k*cos(a),k*sin(a)))
    p.mass(pts,(234,224,191),218);p.mark(pts[:94],(221,214,193),1.9,196)
    for _ in range(260):
        xx,yy=p.r.uniform(-r+1,r-1),p.r.uniform(-r+1,r-1)
        if xx*xx+yy*yy>39**2:continue
        ln=p.r.uniform(1.0,6.0);p.mark([(xx-ln,yy+1),(xx+ln,yy)],p.r.choice([(222,218,196),(237,228,204),(229,222,196),(241,230,197)]),p.r.uniform(.6,2.1),p.r.randint(208,228))


def goose(p,ph):
    wing=-32-22*sin(ph);edge=-17-15*sin(ph+.3)
    # The body, long neck and two different planes of flight; no repeated V glyphs.
    back=curve((-3,0),(1,-15),(15,edge),(32,edge-2))+curve((32,edge-2),(22,edge+9),(17,-2),(9,5));p.mass(back,(91,105,102),225)
    near=curve((0,2),(-18,-12),(-36,wing-8),(-55,wing))+curve((-55,wing),(-42,wing+10),(-36,-1),(-12,8));p.mass(near,(48,63,64),242)
    p.mass(curve((-11,4),(3,-2),(12,1),(19,-1))+curve((19,-1),(28,-3),(34,-10),(40,-8))+[(45,-7),(39,-5)]+curve((39,-5),(31,-5),(27,1),(19,4))+[(-6,10),(-25,14),(-15,7)],(51,65,65))
    p.mark(curve((-12,7),(-2,7),(9,6),(17,3)),(172,176,159),1.9);p.mark(curve((-9,1),(-24,-16),(-35,wing+3),(-48,wing+2)),(102,117,113),1.5)


@lru_cache(maxsize=230)
def sprite(name,pose=0):
    p=Hand(852);ph=pose*2*pi/32
    if name=='boat':boat(p)
    elif name=='sail':boat(p,True)
    elif name in ('butterfly','blue'):wings(p,ph,name=='blue')
    elif name=='bridge':bridge(p)
    elif name=='home':home(p)
    elif name=='kite':kite(p,ph)
    elif name=='moon':moon(p)
    else:goose(p,ph)
    return p.done()


def place(im,s,x,y,scale=1.,angle=0.,water=None):
    n=round(N*scale);obj=s.resize((n,n),Image.Resampling.LANCZOS) if n!=N else s
    if abs(angle)>.16:obj=obj.rotate(angle,Image.Resampling.BICUBIC)
    if water is not None:
        tide,level=water;base=min(n-1,max(1,round(n*.5+level*scale)));cut=obj.crop((0,0,n,base)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        rh=max(1,round(base*.39));rs=np.array(cut.resize((n,rh),Image.Resampling.BILINEAR));rows=np.arange(rh);yy,xx=np.mgrid[:rh,:n].astype('float32')
        xx+=((1.1+yy*.053)*np.sin(yy*.86-tide*1.1)+2*np.sin(yy*.38+tide*.81));rv=cv.remap(rs,xx,yy,cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT)
        gate=.18*(.58+.42*np.sin(rows*1.1+tide*.45))*(1-rows/(rh+1));rv[:,:,3]=np.uint8(rv[:,:,3]*gate[:,None]);rv[:,:,:3]=np.uint8(rv[:,:,:3]*.72+np.array([188,197,193])*.28)
        refl=Image.fromarray(rv);im.paste(refl,(round(x-n*.5),round(y-n*.5+base+1)),refl)
    im.paste(obj,(round(x-n*.5),round(y-n*.5)),obj)


@lru_cache(maxsize=12)
def shoal(w,h,seed):
    # Sample the cover's umber rock with a long, irregular wet-on-wet mask. These are the
    # abutments of the bridge and the low bank on which the little house stands.
    rng=np.random.default_rng(seed);patch=cv.resize(rocks if seed%2 else rocks[:,::-1],(w,h),interpolation=cv.INTER_AREA).astype('float32');gray=cv.cvtColor(patch,cv.COLOR_RGB2GRAY)
    pix=.35*patch+.65*(gray[:,:,None]*.65+np.array([48,55,53]));x=np.linspace(-1,1,w);y=np.linspace(-1,1,h)[:,None];noise=cv.resize(rng.normal(0,1,(6,21)).astype('float32'),(w,h),interpolation=cv.INTER_CUBIC)
    b=(1-np.abs(x)**.82)*np.exp(-((y+.1*np.sin(x*4.3))/.51)**2)+.095*noise;alpha=np.clip((b-.13)*1.95,0,1)*np.clip(1-np.abs(x)**3,0,1)*.83
    return Image.fromarray(np.dstack([pix.clip(0,255).astype('uint8'),np.uint8(alpha*255)]))


def shore(im,x,y,w,h,seed):
    a=shoal(w,h,seed);im.paste(a,(round(x-w/2),round(y-h/2)),a)


def surface(im,x,y,t):
    dr=ImageDraw.Draw(im,'RGBA')
    for j in range(12):
        xx=x+(-1 if j%2 else 1)*(28+7*(j%5))+4*cos(j+t*.56);yy=y+12+(j%6)*3.29
        ln=12+(j%4)*5+2*sin(t*.82+j);dr.line((xx-ln,yy,xx+ln,yy-.6),fill=(93,102,99,round(29+11*cos(t*.71+j))),width=1)


def render(im,idx,d,t):
    x,y=d['anchor'][0]*W,d['anchor'][1]*H;q=lambda a:round(a*32/(2*pi))%32
    if idx==0:
        xx=x+24*sin(t*.17-.8);surface(im,xx,y,t);place(im,sprite('boat'),xx,y+1.8*sin(t),1.11,1.0*sin(.77*t),(t,9))
    elif idx==1:
        place(im,sprite('butterfly',q(t*4.4)),x+29*sin(t*.52),y+16*sin(t*.62+.6),1.17,-17-10*sin(.62*t))
        place(im,sprite('blue',q(t*5.0+.8)),x+113+18*sin(t*.64+.5),y-73+13*sin(t*.72),.83,21+9*cos(t*.7))
    elif idx==2:
        xx=x+(t-5)*.75;shore(im,xx-104,y+5,148,32,6);shore(im,xx+118,y+6,213,43,7);place(im,sprite('bridge'),xx,y+.35*sin(t*.6),1.06,0,(t,5))
    elif idx==3:
        xx=x+(t-5)*.5;shore(im,xx+24,y+11,255,41,13);place(im,sprite('home'),xx,y,.98,0,(t,9));dr=ImageDraw.Draw(im,'RGBA');dr.ellipse((xx+3,y-21,xx+12,y-13),fill=(255,214,132,round(34+23*sin(t*1.26))))
    elif idx==4:
        xx=x+20*sin(t*.44);yy=y+9*sin(t*.64);dr=ImageDraw.Draw(im,'RGBA');pts=curve((xx,yy+7),(xx-23,yy+105),(xx-119,yy+187),(xx-179,yy+286),60)
        dr.line(pts,fill=(99,94,79,113),width=1);place(im,sprite('kite',q(t*1.4)),xx,yy,1.06,-12+8*sin(t*.73))
    elif idx==5:
        xx=x-23*sin(.16*t-.6);surface(im,xx,y,t);place(im,sprite('sail'),xx,y+2*sin(.94*t),1.00,-.8+1.1*sin(.65*t),(t,9))
    elif idx==6:
        box=(round(x-63),round(y-63),round(x-63)+126,round(y-63)+126);bg=im.crop(box);place(im,sprite('moon'),x-(t-5)*.45,y,1.16)
        yy,xx=np.mgrid[:126,:126].astype('float32');haze=np.exp(-((yy-80-7*np.sin(xx/35+t*.22)-2*np.sin(xx/11)) /11)**2)*(.40+.10*cos(t*.3));im.paste(bg,box,Image.fromarray(np.uint8(255*haze)));dr=ImageDraw.Draw(im,'RGBA')
        for j in range(22):
            yy=H*.813+j*3.6+1.7*sin(j+t*.5);xx=x+sin(j*.93+t*.48)*(5+j*.55);n=(4+j*.43)*(.85+.3*sin(j*.61-t*.7))
            dr.line((xx-n,yy,xx+n,yy-.4),fill=(237,220,175,int(60+14*sin(t*.9+j))),width=1+(j%5==0))
    else:
        for j,(ox,oy,k) in enumerate([(0,0,1.06),(92,-54,.76),(152,-63,.55),(201,-86,.37)]):
            place(im,sprite('goose',q(t*2.15+j*1.4)),x+ox+(t-5)*(7-j*.6),y+oy+6*sin(t*.63+j),k,6+3*sin(t*.38+j))
