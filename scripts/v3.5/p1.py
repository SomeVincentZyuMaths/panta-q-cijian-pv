"""3.5-preview: eight ten-second chapters; two clocks (excerpt navigation vs. source music)."""
import argparse
from fractions import Fraction
import json
from math import ceil
from pathlib import Path
import subprocess as sp
import av
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw
from preview import Rail, Ruler, Score35, DEST, H, W, SR, cover, objects, pigment, sources, wenkai, unit
from score import clocks
from master import open_video, publish
from projector import Projector, QUAD
from audit60 import rgb_at
from audit33 import chapter_clock

FPS=60
PREFIX='此间·云起时-3.5-preview'
NAME=PREFIX+'-80s-1080p60.mp4'
MIX='''#version 330
uniform sampler2D outgoing;uniform float weight;out vec4 dst;
void main(){dst=vec4(texelFetch(outgoing,ivec2(gl_FragCoord.xy),0).rgb,weight);}'''


def verify(movie,tracks,work):
    data=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(movie)]))
    v=next(s for s in data['streams'] if s['codec_type']=='video');a=next(s for s in data['streams'] if s['codec_type']=='audio')
    assert (v['width'],v['height'],v['pix_fmt'],v['codec_name'])==(1920,1080,'yuv420p','h264')
    assert Fraction(v['avg_frame_rate'])==Fraction(v['r_frame_rate'])==FPS and int(v['nb_frames'])==4800
    assert a['codec_name']=='aac' and a['channels']==2 and int(a['sample_rate'])==SR
    assert Fraction(a['duration'])==Fraction(v['duration'])==80
    assert chapter_clock(movie)==[(f'{i+1:02} · {m["name"]}',10*i,10*(i+1)) for i,m in enumerate(tracks)]
    # Uniform timestamps, rather than trusting only the container's average rate.
    pts=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts','-of','csv=p=0',str(movie)])
    tick=Fraction(1,FPS)/Fraction(v['time_base']);assert tick.denominator==1
    assert sorted(map(int,pts.splitlines()))==list(range(0,4800*tick.numerator,tick.numerator))
    sp.run(['ffmpeg','-v','error','-xerror','-i',str(movie),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    from preview import LEFT, TOP, COLORS
    board=Image.new('RGB',(1280,4*220),(235,234,223));d=ImageDraw.Draw(board)
    with av.open(str(movie)) as cont:
        for i,m in enumerate(tracks):
            sec=10*i+5;rgb=rgb_at(cont,sec);x=(i%2)*640;y=(i//2)*220
            # Check the played and future halves of the current slot in the *encoded* frames.
            pitch=(W-2*LEFT)/8;col=np.array(COLORS[i]);samples=[]
            for pos in (.25,.75):
                xx=round(LEFT+pitch*(i+pos));samples.append(np.median(rgb[TOP+4:TOP+12,xx-4:xx+5],axis=(0,1)))
            assert np.max(np.abs(samples[0]-col))<17 and np.linalg.norm(samples[1]-col)>25,(i,samples)
            im=Image.fromarray(rgb);board.paste(im.resize((360,202),Image.Resampling.LANCZOS),(x+8,y+8));d.text((x+380,y+84),f'{i+1:02}   {m["name"]}',font=wenkai(23),fill=(47,65,66))
        # Source 「候」 is still visibly hot 1.5 seconds after the old short word endpoint.
        rgb=rgb_at(cont,54);area=rgb[802:881,117:345].astype('int16');assert np.count_nonzero((area[:,:,0]-area[:,:,1]>48)&(area[:,:,0]>117))>35
    board.save(work/(PREFIX+'-八帧一览.jpg'),quality=92)


def main(work):
    tracks,views,art=sources();_,_,cuts,dt,fade,_=cover.v1.load();cuts=[dict(c) for c in cuts]
    assert dt==10 and fade==.75 and cuts[5]['id']==2004693685;cuts[5]['start']=230.50
    audio=cover.v1.audio_mix(work,tracks,cuts,dt,fade);chapters=cover.v1.chapters(work,tracks,dt)
    src=np.asarray(Image.open(art).convert('RGB'));cover.cv.setNumThreads(2);paper=pigment.gesso(src);objects.configure(src)
    ctx=gl.create_standalone_context(require=330);plan=clocks([10*SR]*8,FPS);ruler=Ruler(plan,fps=FPS)
    prog=ctx.program(vertex_shader=QUAD,fragment_shader=MIX);mesh=ctx.vertex_array(prog,[]);prog['outgoing'].value=12
    old=ctx.texture((W,H),3);old.filter=(gl.NEAREST,gl.NEAREST);tail={};count=0
    out,stream,codec=open_video(work/'picture.mp4','auto',FPS);half=fade*FPS/2
    with out:
        for i,(m,v,cut) in enumerate(zip(tracks,views,cuts)):
            score=Score35(i,m,v,m['duration']);proj=Projector(ctx,src,paper,v,i,score)
            rail=Rail(ctx,ruler,i,tracks,score,m['duration'],notes=False)
            a=i*600;b=a+600
            try:
                for n in range(ceil(a-half) if i else 0,ceil(b+half) if i<7 else b):
                    source=cut['start']+(n-a)/FPS
                    incoming=i>0 and n<a+half;outgoing=i<7 and n>=b-half
                    gain=unit((n-a)/half) if incoming else unit((b-n)/half) if outgoing else 1.
                    proj.render_rgb(source,m['duration'],letter_gain=gain)
                    if outgoing:
                        tail[n]=proj.rgb.read(components=3,alignment=1);continue
                    if incoming:
                        old.write(tail.pop(n));old.use(12);prog['weight'].value=1-unit((n-a+half)/(2*half))
                        ctx.enable(gl.BLEND);ctx.blend_func=(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);mesh.render(gl.TRIANGLE_STRIP,vertices=4);ctx.disable(gl.BLEND)
                    assert count==n
                    rail.chapter(n//600);rail.draw((n%600)/FPS,1.)
                    frame=av.VideoFrame.from_numpy_buffer(np.frombuffer(proj.pack_frame(),np.uint8).reshape(H*3//2,W),format='yuv420p')
                    frame.pts,frame.time_base=n,Fraction(1,FPS);frame.color_range=frame.colorspace=1
                    if n%600==0:frame.pict_type=av.video.frame.PictureType.I
                    for pkt in stream.encode(frame):out.mux(pkt)
                    count+=1
            finally:rail.close();proj.close();score.layout.cache_clear()
            print(f'{codec}: {m["name"]} / {count} frames',flush=True)
        for pkt in stream.encode():out.mux(pkt)
    old.release();mesh.release();prog.release();ctx.release();assert count==4800 and not tail
    movie=work/NAME;sp.run(['ffmpeg','-y','-v','error','-i',str(work/'picture.mp4'),'-i',str(audio),'-f','ffmetadata','-i',str(chapters),'-map','0:v','-map','1:a','-map_metadata','2','-map_chapters','2','-metadata','title=此间 · 云起时 / 3.5-preview','-c:v','copy','-c:a','aac','-b:a','256k','-movie_timescale',str(SR),'-movflags','+faststart',str(movie)],check=True)
    verify(movie,tracks,work);DEST.mkdir(exist_ok=True,parents=True)
    jpg=work/(PREFIX+'-八帧一览.jpg');publish(jpg,DEST/jpg.name);publish(movie,DEST/NAME);print('Verified:',DEST/NAME,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);main(p.parse_args().work)
