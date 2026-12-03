"""Eight little moving objects, drawn at 2× with the same four printing inks."""
from math import sin, cos, pi
from PIL import Image, ImageDraw
from engraving import mix, SEA, PAD


def cubic(a,b,c,d,n=18):
    return [((1-t)**3*a[0]+3*t*(1-t)**2*b[0]+3*t*t*(1-t)*c[0]+t**3*d[0],
             (1-t)**3*a[1]+3*t*(1-t)**2*b[1]+3*t*t*(1-t)*c[1]+t**3*d[1]) for t in (k/n for k in range(n+1))]


class Stamp:
    def __init__(self,w=266,h=230):
        self.w,self.h=w,h; self.im=Image.new('RGBA',(w*2,h*2));self.d=ImageDraw.Draw(self.im)

    def pts(self,pts):return [(round(self.w+2*x),round(self.h+2*y)) for x,y in pts]

    def line(self,pts,c,w=1):self.d.line(self.pts(pts),fill=c,width=max(1,round(w*2)),joint='curve')

    def poly(self,pts,c,edge=None,w=1):
        self.d.polygon(self.pts(pts),fill=c)
        if edge:self.line(pts+[pts[0]],edge,w)

    def curve(self,a,b,c,d,col,w=1):self.line(cubic(a,b,c,d),col,w)

    def ellipse(self,x,y,rx,ry,fill,outline=None,w=1):
        self.d.ellipse((round(self.w+2*(x-rx)),round(self.h+2*(y-ry)),round(self.w+2*(x+rx)),round(self.h+2*(y+ry))),fill=fill,outline=outline,width=max(1,round(w*2)))

    def put(self,img,x,y,size=1,angle=0):
        pic=self.im.resize((round(self.w*size),round(self.h*size)),Image.Resampling.LANCZOS)
        if abs(angle)>.05:pic=pic.rotate(angle,Image.Resampling.BICUBIC,expand=True)
        img.paste(pic,(round(x-pic.width/2),round(y-pic.height/2)),pic)


def wakes(im,x,y,t,cols):
    d=ImageDraw.Draw(im);color=mix(cols[1],cols[2],.32); pale=mix(cols[0],(255,239,199),.5)
    for j in range(6):
        spread=27+j*9+3*sin(t*.9+j); off=j*3
        pts=[(x+s*spread/16,y+off+2*cos(s*pi/32)) for s in range(-16,17)]
        d.line(pts,fill=pale if j%2 else color,width=1 if j else 2)


def boat(im,t,cols,pan):
    sky,mid,ink,red=cols; cream=(247,222,171); side=(207,165,116); dark=mix(ink,mid,.17)
    x=442+24*sin(t*.16)-pan*.6; y=640+2*sin(t*1.4);wakes(im,x,y+22,t,cols)
    s=Stamp(240,136)
    s.poly([(-103,-18),(-63,-24),(-19,-12),(2,-51),(36,-17),(91,-16),(62,18),(-54,25)],side,dark,1.8)
    s.poly([(-60,-17),(2,-51),(-11,-1)],(235,198,141),dark,1.3)
    s.poly([(2,-51),(37,-14),(-11,-1)],cream,dark,1.1)
    s.poly([(-103,-18),(-10,-1),(-53,25)],(248,225,176),dark,1.5)
    s.poly([(-53,25),(-10,-1),(92,-16),(63,17)],(226,187,135),dark,1.5)
    s.poly([(-103,-18),(-49,-10),(-17,-5),(-70,-11)],mix(cream,red,.15))
    for j in range(14):s.line([(j*4-45,21-j*.18),(j*4-34,13-j*.19)],mix(side,cream,.60),.7)
    s.line([(-46,21),(57,14)],cream);s.line([(23,3),(44,0)],mix(side,red,.68),1.6)
    s.put(im,x,y,1.07,2.8*sin(t*.8))


def butterfly(im,x,y,k,t,angle,cols,small=False):
    sky,mid,ink,red=cols;s=Stamp(172,144); golden=(228,179,108); pale=(247,218,164)
    spread=.73+.23*sin(t*5.8); skew=.9+.12*cos(t*4.5)
    for side in [-1,1]:
        def tr(pts):return [(u*side*spread*(1 if side<0 else skew),v) for u,v in pts]
        top=cubic((1,0),(8,-17),(31,-51),(61,-47))+cubic((61,-47),(70,-33),(55,-8),(44,-2))+cubic((44,-2),(26,7),(10,7),(1,0))
        bottom=cubic((2,1),(27,-4),(45,-4),(45,10))+cubic((45,10),(44,24),(38,30),(31,27))+cubic((31,27),(19,38),(8,20),(2,1))
        s.poly(tr(bottom),mix(ink,red,.44),ink,1.3);s.poly(tr(top),ink,ink,1.4)
        for i,(tx,ty) in enumerate([(55,-40),(48,-28),(46,-16),(37,-8)]):
            leaf=cubic((6,0),(16,-9-i),(tx-9,ty-3),(tx,ty))+cubic((tx,ty),(tx+3,ty+6),(23,-3+i*2),(6,0))
            s.poly(tr(leaf),[red,golden,mix(golden,red,.30),red][i] if not small else [golden,pale,golden,mid][i])
        for i in range(5):
            u=52-i*2;v=-35+i*6;cx,cy=tr([(u,v)])[0];s.ellipse(cx,cy,1.8,2.3,pale)
        for i in range(3):s.line(tr(cubic((5,4),(11+i*6,9),(20+i*6,19),(26+i*6,23-i*5))),golden,1)
    s.ellipse(0,-1,2.1,15,ink);s.ellipse(0,-15,2.7,2.8,ink)
    for sg in [-1,1]:s.curve((sg,-15),(2*sg,-22),(6*sg,-22),(8*sg,-25),ink,1)
    s.put(im,x,y,k,angle)


def sundial(im,t,cols,pan):
    sky,mid,ink,red=cols;light=(233,208,156);stone=mix(mid,(197,167,117),.43);x=470-pan*.6;y=644
    wakes(im,x,y+45,t,cols);s=Stamp(242,198)
    # Small low rock island, then a carved oval ring and triangular gnomon.
    s.poly([(-108,41),(-79,35),(-67,27),(-41,20),(27,20),(64,26),(84,34),(106,38),(82,43),(24,47),(-58,48)],mix(mid,ink,.69))
    for j in range(8):s.line([(-81+j*15,39-j%3),(-69+j*15,37-j%3)],mix(ink,mid,.65),1)
    s.poly([(-38,23),(-27,1),(27,1),(38,23),(47,28),(-47,30)],stone,ink,1.2)
    s.ellipse(0,2,70,20,mid,ink,1.4);s.ellipse(0,-3,70,20,light,ink,1.6);s.ellipse(0,-3,57,15,None,mix(ink,mid,.3),1)
    for j in range(40):
        a=j*pi/20;l=10 if j%5==0 else 5;s.line([((66-l)*cos(a),-3+(17-l*.22)*sin(a)),(66*cos(a),-3+17*sin(a))],red if j%5==0 else ink,1.2 if j%5==0 else .7)
    shadow=[(0,-5),(40+3*sin(t*.3),-2),(13,0)];s.poly(shadow,mix(stone,ink,.32))
    s.poly([(-18,0),(3,-70),(12,-5)],mix(red,ink,.34),ink,1.6);s.poly([(3,-70),(9,-4),(12,-5)],light)
    s.put(im,x,y,1.05)


def lantern(im,t,cols,pan):
    sky,mid,ink,red=cols;d=ImageDraw.Draw(im);g=(246,199,125)
    # The branch enters from outside the circular crop, so the lamp has a physical anchor.
    px,py=625-pan*.5,131; branch=cubic((921,18),(829,2),(740,112),(px,py),32)
    for j in range(len(branch)-1):d.line([branch[j],branch[j+1]],fill=mix(ink,mid,.12),width=max(2,round(10-8*j/32)))
    for j in [7,12,17,19,23,26]:
        bx,by=branch[j];sg=(-1 if j%2 else 1);ex,ey=bx+sg*13,by-21
        d.line((bx,by,ex,ey),fill=ink,width=2);d.ellipse((ex-2,ey-2,ex+3,ey+2),fill=mix(red,mid,.53))
    x=px+8*sin(t*.82);y=py+120;d.line((px,py,x,y-54),fill=ink,width=2)
    s=Stamp(155,210);s.curve((-17,-44),(-16,-72),(14,-72),(17,-44),ink,1.8)
    s.poly([(-22,-50),(21,-50),(26,-42),(-26,-42)],mix(ink,red,.3),ink);s.ellipse(0,-3,46,43,red,ink,1.6)
    s.ellipse(0,-4,35,42,mix(red,g,.34));s.ellipse(0,-4,21,42,mix(red,g,.55));s.ellipse(-2,-4,13,41,mix(red,g,.68))
    for j in [-2,-1,1,2]:s.curve((j*5,-44),(j*24,-31),(j*25,23),(j*5,38),mix(red,ink,.29),1.2)
    for yy,ww in [(-26,35),(-12,44),(6,44),(22,36)]:s.curve((-ww,yy),(-10,yy+6),(12,yy+6),(ww,yy),mix(red,g,.35),1)
    s.poly([(-20,34),(20,34),(18,42),(-18,42)],ink);s.line([(-13,39),(14,39)],g);s.line([(0,42),(0,51)],red,2);s.ellipse(0,53,4,4,g,ink)
    for n in range(-4,5):s.curve((n*.5,57),(n*.6,66),(n*1.1+sin(t)*2,74),(n*1.2+sin(t)*3,81-abs(n)),red,1)
    s.put(im,x,y,1,3*sin(t*.82))


def kite(im,t,cols,pan):
    sky,mid,ink,red=cols;light=(247,215,153);x=566+18*sin(t*.55)-pan*.55;y=245+10*cos(t*.59)
    d=ImageDraw.Draw(im);d.line(cubic((x-2,y+12),(x-16,y+143),(x-212,y+165),(x-236,y+303),65),fill=mix(ink,mid,.47),width=1)
    s=Stamp(235,234);s.poly([(0,-69),(66,-6),(40,13),(23,50),(0,29),(-29,52),(-40,15),(-65,-5)],light,ink,1.6)
    for sg in [-1,1]:
        s.poly([(0,-64),(sg*63,-6),(sg*40,-12)],red,ink,1);s.poly([(sg*40,-10),(sg*59,-6),(sg*34,11),(sg*22,46),(sg*13,22)],mix(red,ink,.37))
        s.curve((0,-41),(sg*25,-38),(sg*27,0),(sg*49,-3),ink,2);s.curve((sg*8,-9),(sg*14,-18),(sg*24,-12),(sg*25,-6),red,2)
        s.ellipse(sg*23,-5,3,3,ink);s.curve((sg*24,49),(sg*39,57),(sg*(17+sin(t)*8),77),(sg*(47+cos(t)*6),88),red,2.1)
    s.line([(0,-66),(0,28)],ink,1.4);s.line([(-57,-5),(0,4),(56,-6)],mix(ink,mid,.49),1);s.put(im,x,y,1.02,-11+6*sin(t*.9))


def letter(im,t,cols,pan):
    sky,mid,ink,red=cols;x=481+17*sin(t*.22)-pan*.7;y=635+3*sin(t*.8);paper=(240,212,160);s=Stamp(222,180)
    wakes(im,x,y+32,t,cols)
    s.poly([(-70,-9),(0,-65),(68,-11),(68,33),(-70,35)],mix(paper,red,.12),ink,1.4)
    s.poly([(-48,-44),(50,-47),(52,7),(-48,10)],(247,226,187),ink,1.1)
    for j in range(6):
        for n in range(3+(j%3)):s.line([(28-j*8,-38+n*5),(28-j*8.1,-36+n*5)],mix(ink,mid,.37),1)
    s.poly([(-71,-9),(0,15),(69,-11),(68,35),(-70,35)],paper,ink,1.5)
    s.line([(-68,33),(-20,5)],mix(ink,mid,.55));s.line([(66,34),(26,4)],mix(ink,mid,.55));s.line([(-68,31),(-21,4)],mix(paper,(255,237,204),.6))
    s.poly([(41,-2),(58,-4),(58,11),(41,13)],(245,225,181),red,1);s.poly([(44,8),(48,2),(52,5),(55,0),(56,8)],mix(red,mid,.29))
    for n in range(3):s.curve((29,10+n*2),(37,7+n*2),(39,14+n*2),(48,9+n*2),ink,.6)
    s.put(im,x,y,1.12,-5+2.5*sin(t*.67))


def swallow(im,x,y,scale,t,angle,cols):
    sky,mid,ink,red=cols;s=Stamp(192,140);flap=sin(t*3.1);tip=-45-11*flap
    near=cubic((1,-2),(-18,-19),(-35,tip-8),(-69,tip))+cubic((-69,tip),(-51,tip+9),(-44,-1),(-14,11))
    far=cubic((4,-3),(16,-20),(29,-41-flap*6),(50,-43-flap*8))+cubic((50,-43-flap*8),(37,-26),(34,-8),(15,7))
    s.poly(far,mix(ink,mid,.24),ink,1);s.poly(near,ink,ink,1)
    body=cubic((-16,6),(-5,0),(11,-10),(19,-9))+cubic((19,-9),(26,-9),(29,-5),(29,-3))+[(39,-1),(28,0)]+cubic((28,0),(17,12),(2,17),(-16,15))+[(-46,32),(-33,14),(-54,20),(-20,8)]
    s.poly(body,ink,ink);s.curve((-9,12),(2,10),(15,8),(22,1),mix(mid,(247,226,184),.6),1.7);s.ellipse(21,-4,1,1,(246,217,163));s.line([(13,0),(21,-1)],red,2)
    s.curve((-13,5),(-34,-6),(-43,tip+8),(-58,tip+4),mix(mid,ink,.55),1);s.put(im,x,y,scale,angle)


def draw(im,idx,t,cols,pan):
    if idx==0:boat(im,t,cols,pan)
    elif idx==1:
        butterfly(im,561+20*sin(t*.64)-pan*.5,251+12*cos(t*.8),1,t,13+8*sin(t),cols)
        butterfly(im,653+17*sin(t*.71)-pan*.5,192+15*sin(t*.8),.68,t+.48,-18+9*cos(t*.7),cols,True)
    elif idx==2:sundial(im,t,cols,pan)
    elif idx==3:lantern(im,t,cols,pan)
    elif idx==4:kite(im,t,cols,pan)
    elif idx==5:letter(im,t,cols,pan)
    elif idx==6:
        # Seven cuts of moonlight breathe on the water; the moon itself is in the sky plate.
        d=ImageDraw.Draw(im)
        for j in range(7):
            x=592-PAD-pan+j*1.8+5*sin(t*.56+j*.7);y=SEA+23+j*14+j*j*.83;w=(9+j*3)*(1+.16*sin(t+j))
            d.line([(x-w,y),(x-w*.2,y-1.2),(x+w,y)],fill=(246,220,159),width=2)
    else:
        swallow(im,553+27*sin(t*.31)-pan*.55,242+12*cos(t*.66),1.08,t,9+4*sin(t*.62),cols)
        swallow(im,672+20*sin(t*.4)-pan*.45,184+12*sin(t*.6),.64,t+.7,-2+7*sin(t*.54),cols)
        swallow(im,732+17*sin(t*.44)-pan*.4,223+8*cos(t*.6),.36,t+1,-6,cols)
