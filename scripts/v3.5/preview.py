"""60 s review reel, rendered on the original album sample clock (no old MP4 overlays)."""
import argparse
from bisect import bisect_right
from dataclasses import replace
from pathlib import Path
import subprocess as sp
import sys

import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'v3.4'))
from ribbon import Ruler, COLORS, signature, wenkai
from pagefilm import proof_clock, objects, pigment
from inner import Margin, book
from master import open_video, publish, TICK
from projector import Projector
from flow import unit
from score import sources, FullFlow, cover, ROOT, W, H, FPS, SR

CUTS = [(24*60+12,34), (16*60+25,26)]
LEFT, TOP, HEIGHT, BLOCK = 40, 18, 16, 68
DEST = ROOT/'output/v3.5'
NAME = '此间·云起时-v3.5-60秒审片.mp4'

class Score35(FullFlow):
    def __init__(self, i, m, v, duration):
        super().__init__(i,m,v,duration,credit_builder=signature)
        page_starts = [p['events'][0][0]*1000 for p in book()[1][i]['pages']]
        self.ends=[]
        for k,line in enumerate(self.timeline):
            off=line.words[-1].end
            next_show=self.show[k+1] if k+1<len(self.show) else duration*1000
            # Keep ordinary phrases through breaths. Preserve instrumentals, page openings and the outro.
            hold=k+1<len(self.show) and next_show-off<=4800 and not any(off<=p<=next_show for p in page_starts)
            self.ends.append(next_show if hold else min(off+395,next_show))
            # Editorial preview of the sustained 候; only adjust this occurrence, never the next onset.
            if m['id']==2004693685 and line.words[0].start==232510:
                assert line.words[-1].start==233170 and hold
                self.timeline[k]=replace(line,words=(*line.words[:-1],replace(line.words[-1],end=235950)))

    def visible(self,t):
        k=bisect_right(self.show,t)-1
        if k<0 or t>=self.ends[k]:return None
        first=self.timeline[k].words[0].start
        attack=min(130,max(83,first-self.show[k]))
        return self.timeline[k],unit((t-self.show[k])/attack)*unit((self.ends[k]-t)/175.)

class Rail:
    """Transparent fixed chapter slots; horizontal fill follows audio samples, not reel time."""
    def __init__(self,ctx,ruler,i,tracks,score,duration,*,notes=True):
        self.ctx,self.ruler,self.i=ctx,ruler,i
        self.notes=Margin(ctx,i,tracks[i],score,duration) if notes else None
        imgs=[Image.new('RGBA',(W,BLOCK)) for _ in range(2)]
        font=wenkai(24); rw=W-2*LEFT
        for j,(a,b,col,m) in enumerate(zip(ruler.edges,ruler.edges[1:],COLORS,tracks)):
            x=LEFT+round(rw*a/W)+2; r=LEFT+round(rw*b/W)-3
            for active,img in enumerate(imgs):
                d=ImageDraw.Draw(img); coltext=tuple(round(ch*.67) for ch in col)
                d.rounded_rectangle((x,TOP,r,TOP+HEIGHT-1),radius=4,fill=(*col,248 if active else 65))
                assert font.getlength(m['name'])+9 < r-x
                d.text((x+2,TOP+HEIGHT+4),m['name'],font=font,anchor='lt',fill=(*coltext,250 if active else 137),stroke_width=1,stroke_fill=(241,239,228,175 if active else 105))
        self.p=ctx.program(vertex_shader=f'''#version 330
void main(){{vec2 q=vec2(gl_VertexID&1,gl_VertexID>>1);gl_Position=vec4(2.*q.x-1.,2.*q.y*{BLOCK}./{H}.-1.,0.,1.);}}''',fragment_shader=f'''#version 330
uniform sampler2D wash,ink; uniform float front,activeEnd;out vec4 dst;
void main(){{ivec2 q=ivec2(gl_FragCoord.xy);float edge=q.y<{TOP+HEIGHT}?front:activeEnd;dst=mix(texelFetch(wash,q,0),texelFetch(ink,q,0),clamp(edge-float(q.x),0.,1.));}}''')
        self.mesh=ctx.vertex_array(self.p,[]);self.tex=[]
        for unit_,name,img in zip((14,15),('wash','ink'),imgs):
            tex=ctx.texture(img.size,4,img.tobytes());tex.use(unit_);self.tex.append(tex);self.p[name].value=unit_
        self.chapter(i)
    def chapter(self,i):
        self.i=i;self.p['activeEnd'].value=LEFT+(W-2*LEFT)*self.ruler.edges[i+1]/W
    def draw(self,t,strength):
        if self.notes is not None:self.notes.draw(t,strength)
        self.p['front'].value=LEFT+(W-2*LEFT)*self.ruler.front(self.i,t)/W
        self.ctx.enable(gl.BLEND);self.ctx.blend_func=(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA)
        self.mesh.render(gl.TRIANGLE_STRIP,vertices=4);self.ctx.disable(gl.BLEND)
    def close(self):
        if self.notes is not None:self.notes.close()
        self.mesh.release();self.p.release()
        for tex in self.tex:tex.release()


def main(work):
    tracks,views,art=sources();plan=proof_clock(tracks);ruler=Ruler(plan);cover.cv.setNumThreads(2)
    src=np.asarray(Image.open(art).convert('RGB'));paper=pigment.gesso(src);objects.configure(src)
    ctx=gl.create_standalone_context(require=330);out,stream,codec=open_video(work/'picture.mp4','auto');count=0
    with out, (work/'sound.pcm').open('wb') as audio:
        for start,length in CUTS:
            for i,(c,m,v) in enumerate(zip(plan,tracks,views)):
                a=max(start*SR,c['start']);b=min((start+length)*SR,c['start']+c['samples'])
                if b<=a:continue
                # Resample before trimming. In particular, carry the fractional-second chapter change intact.
                pcm=sp.check_output(['ffmpeg','-v','error','-i',str(ROOT/'music'/(m['stem']+'.mp3')),'-af',f"aresample={SR},atrim=start_sample={a-c['start']}:end_sample={b-c['start']}",'-ac','2','-f','s24le','pipe:1']);assert len(pcm)==6*(b-a);audio.write(pcm)
                duration=c['samples']/SR;score=Score35(i,m,v,duration);proj=Projector(ctx,src,paper,v,i,score);layer=Rail(ctx,ruler,i,tracks,score,duration)
                try:
                    for n in range((a*FPS+SR-1)//SR,(b*FPS+SR-1)//SR):
                        t=(n*(SR//FPS)-c['start'])/SR
                        yuv=proj.render(t,duration,overlay=layer);f=av.VideoFrame.from_numpy_buffer(np.frombuffer(yuv,np.uint8).reshape(H*3//2,W),format='yuv420p')
                        f.pts,f.time_base=count,TICK;f.color_range=f.colorspace=1
                        if n==start*FPS:f.pict_type=av.video.frame.PictureType.I
                        for packet in stream.encode(f):out.mux(packet)
                        count+=1
                finally:layer.close();proj.close();score.layout.cache_clear()
                print(f'{codec}: {count} / 1440 frames',flush=True)
        for packet in stream.encode():out.mux(packet)
    ctx.release();assert count==60*FPS
    outfile=work/'review.mp4'
    sp.run(['ffmpeg','-y','-v','error','-i',str(work/'picture.mp4'),'-f','s24le','-ar',str(SR),'-ac','2','-i',str(work/'sound.pcm'),'-map','0:v','-map','1:a','-c:v','copy','-af','afade=t=in:d=0.04,afade=t=out:st=33.96:d=0.04:enable=lt(t\\,34),afade=t=in:st=34:d=0.04:enable=gte(t\\,34),afade=t=out:st=59.96:d=0.04','-c:a','aac','-b:a','256k','-movflags','+faststart',str(outfile)],check=True)
    with av.open(str(outfile)) as media:
        assert media.streams.video[0].frames==count and abs(float(media.duration/av.time_base)-60)<.01
        assert media.streams.audio[0].rate==SR
    # Export a still from the encoded deliverable, not from the pre-compression framebuffer.
    still=work/'13秒-拖腔与曲名槽.jpg'
    sp.run(['ffmpeg','-y','-v','error','-ss','13.3','-i',str(outfile),'-frames:v','1','-q:v','2',str(still)],check=True)
    DEST.mkdir(parents=True,exist_ok=True);publish(still,DEST/still.name);publish(outfile,DEST/NAME);print(DEST/NAME)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--work',type=Path,required=True);main(parser.parse_args().work)
