"""Headless OpenGL projection of the v2.2 paintings. Only packed I420 crosses back to the encoder."""
from math import cos,sin,pi
import numpy as np
from PIL import Image,ImageDraw
import moderngl as gl
from score import HERE,W,H
import pigment as pg
from lettering import heading
from valley import Valley
from flow import pen_at
from marks import mirror,ease
from banks import HOMES,windows
from cels import Motion,matte

QUAD='''#version 330
void main(){vec2 v=vec2(gl_VertexID&1,gl_VertexID>>1);gl_Position=vec4(v*2.-1.,0.,1.);}'''
SPRITE='''#version 330
uniform vec4 geometry,box;out vec2 uv;
void main(){uv=vec2(gl_VertexID&1,gl_VertexID>>1);vec2 p=uv*box.zw-box.xy;
p=mat2(geometry.z,geometry.w,-geometry.w,geometry.z)*p+geometry.xy;gl_Position=vec4(p/vec2(960,540)-1.,0.,1.);}'''


class Projector:
    def __init__(self,ctx,src,paper,view,i,score):
        self.c=ctx;self.i=i;self.score=score;self.owned=[];self.last=None
        stage=Valley(src,paper,i,view);self.stage=stage
        def own(v):self.owned.append(v);return v
        def shader(vert,frag):
            p=own(ctx.program(vertex_shader=vert,fragment_shader=(HERE/frag).read_text('utf8')));return p,own(ctx.vertex_array(p,[]))
        self.bg,self.bv=shader(QUAD,'world.glsl');self.fin,self.fv=shader(QUAD,'finish.glsl');self.pack,self.pv=shader(QUAD,'pack.glsl');self.spr,self.sv=shader(SPRITE,'sprite.glsl')
        def tx(data,unit):
            arr=np.ascontiguousarray(data);h,w,n=arr.shape;tex=own(ctx.texture((w,h),n,arr.tobytes(),dtype='f4' if arr.dtype==np.float32 else 'f1',alignment=1));tex.repeat_x=tex.repeat_y=False;tex.filter=(gl.LINEAR,gl.LINEAR);tex.use(unit);return tex
        tx(stage.ground,0);tx(stage.lit,1);extra=np.zeros((H,W,4),'uint8')
        if i==2:
            x,y=stage.x,stage.y;left=round(x)-165;top=round(y)-106;obj,xy=stage.arch
            def reflect(im):mirror(im,(obj,(xy[0]-left,xy[1]-top)),y+14-top,0,.19,.43)
            extra[top:top+184,left:left+330]=matte((330,184),reflect)
        elif i==3:
            plane=Image.fromarray(extra);d=ImageDraw.Draw(plane)
            for j,home in enumerate(HOMES):
                for k,quad in enumerate(windows(*home)):d.polygon(quad,fill=(j+1,255 if k==2 else 0,0,177 if k==2 else 237))
            extra=np.asarray(plane)
        elif i==7:
            ar=stage.willow.rgba;x,y=stage.willow.xy;extra[y:y+ar.shape[0],x:x+ar.shape[1]]=ar
        xt=tx(extra,2)
        if i==3:xt.filter=(gl.NEAREST,gl.NEAREST)
        tx(np.dstack([stage.depth,stage.wet,stage.veil]).astype('float32'),3);tx(np.dstack(pg.flow_noise()).astype('float32'),4);tx(paper,5)
        static=Image.new('RGBA',(W,H));static.alpha_composite(heading(),(118,72));static.alpha_composite(score.title,(118,203));static.alpha_composite(score.footer,(119,958));tx(static,6)
        self.words=own(ctx.texture((864,320),4,dtype='f4'));self.words.filter=(gl.NEAREST,gl.NEAREST);self.words.use(7)
        def target(size,unit):
            tex=own(ctx.texture(size,4));tex.repeat_x=tex.repeat_y=False;tex.filter=(gl.LINEAR,gl.LINEAR);tex.use(unit);return own(ctx.framebuffer([tex]))
        self.world=target((W,H),8);self.rgb=target((W,H),9);self.yuv=target((W//4,H*3//2),11)
        for prog,bind in [(self.bg,{'ground':0,'exposed':1,'extra':2,'relief':3}),(self.fin,{'fields':3,'noiseMap':4,'paper':5,'lettering':6,'wordmap':7,'world':8}),(self.pack,{'image':9}),(self.spr,{'atlas':10})]:
            for name,n in bind.items():prog[name].value=n
        self.bg['shot'].value=i;self.bg['anchor'].value=(stage.x,stage.y);self.bg['tether'].value=(0,0);self.fin['shot'].value=i;self.fin['move'].value=tuple(view['move'])
        self.mot=Motion(ctx,i,stage,self.spr,self.sv);self.owned.extend(k.tex for k in self.mot.cels);self.pens=np.zeros((8,4),'float32')

    def line(self,t,strength):
        f=self.fin;s=self.score;ms=t*1000;seen=s.visible(ms);f['showInk'].value=0.;f['penCount'].value=0
        if not seen:return
        line,alpha=seen
        if self.last!=line.index:
            parts,self.runs,y=s.layout(line);h=61*len(parts)
            if h>320 or y+h>949:raise ValueError('Lyric exceeds the protected area above the credits')
            buffer=np.zeros((h,864,4),'float32');origin=line.words[0].start
            for k,(mask,w,row) in enumerate(parts):
                buf=buffer[k*61:(k+1)*61];buf[:,:w,3]=np.asarray(mask)/255.
                for word,l,r,frac in row:
                    buf[:,l:r,0]=word.start-origin;buf[:,l:r,1]=word.end-origin;buf[:,l:r,2]=frac
            self.words.write(buffer.tobytes(),viewport=(0,0,864,h),alignment=1);self.last=line.index;f['wordY'].value=y;f['wordH'].value=h
        f['clockMs'].value=ms-line.words[0].start;f['showInk'].value=alpha*strength;count=0
        for k,run in self.runs:
            p=pen_at(run,ms)
            if p:self.pens[count]=(*p,k);count+=1
        if count:f['pens'].write(self.pens.tobytes());f['penCount'].value=count

    def render_rgb(self,t,duration,first=False,last=False,letter_gain=1.):
        c=self.c;u=min(1.,max(0.,t/duration));journey=ease(u);light=np.clip(.08+.78*journey+.11*sin(.047*t+self.i*.68)+.05*sin(.122*t),0,1)
        strength=(1. if first else ease(t/.48))*(ease((duration-t)/(.94 if last else .48)))
        self.world.use();c.disable(gl.BLEND);self.bg['t'].value=t;self.bg['lengthSec'].value=duration;self.bg['light'].value=float(light)
        if self.i==4:
            x,y,_=self.mot.kite(t);self.bg['tether'].value=(x,y+5)
        self.bv.render(gl.TRIANGLE_STRIP,vertices=4);c.enable(gl.BLEND);c.blend_func=(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);self.mot.draw(t,duration);c.disable(gl.BLEND)
        self.rgb.use();self.fin['t'].value=t;self.fin['u'].value=.035+.92*journey+.055*sin(.083*t+self.i);self.fin['strength'].value=strength;self.fin['letterGain'].value=letter_gain;self.line(t,strength*letter_gain);self.fv.render(gl.TRIANGLE_STRIP,vertices=4)
        return strength

    def render(self,t,duration,first=False,last=False,overlay=None):
        strength=self.render_rgb(t,duration,first,last)
        # Optional editions draw into the original RGB projection, before its only chroma conversion.
        if overlay is not None:overlay.draw(t,strength)
        return self.pack_frame()

    def pack_frame(self):
        self.yuv.use();self.pv.render(gl.TRIANGLE_STRIP,vertices=4);return self.yuv.read(components=4,alignment=1)

    def close(self):
        for o in reversed(self.owned):o.release()
