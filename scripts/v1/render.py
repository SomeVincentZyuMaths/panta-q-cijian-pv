"""Render only the first-round eight-excerpt film. Run via node scripts/preview.mjs."""
import argparse
import errno
import io
import json
import math
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
from fractions import Fraction
from pathlib import Path
from PIL import Image, ImageDraw
from engraving import sheet
from letterpress import Plate, common, font, INK, RED

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
NAME='此间·一江八景-80秒样片.mp4'
CONTACT='此间·一江八景-八帧一览.jpg'


def run(argv):
    p=sp.run([str(v) for v in argv],stdout=sp.PIPE,stderr=sp.PIPE)
    if p.returncode:raise RuntimeError(f'{Path(str(argv[0])).name} exited {p.returncode}:\n'+p.stderr.decode('utf8','replace')[-4000:])
    return p


def load():
    spec=json.loads((HERE/'edition.json').read_text('utf-8'))
    album=json.loads((ROOT/'music/album.json').read_text('utf-8'));tracks=album['tracks'];plans=spec['tracks']
    if album['albumId']!=spec['albumId'] or len(plans)!=8 or [x['id'] for x in tracks]!=[x['id'] for x in plans]:raise ValueError('Edition/source order mismatch; run fetch.mjs.')
    dt=float(spec['secondsPerTrack']);fade=float(spec['overlapSeconds']);fps=int(spec['fps'])
    if dt<=0 or not 0<fade<dt or fps<1 or abs(round(dt*fps)-dt*fps)>1e-7:raise ValueError('Invalid chapter/fade/frame grid')
    for i,(s,m) in enumerate(zip(plans,tracks)):
        if len(s['palette'])!=4 or s['start']-(fade/2 if i else 0)<0 or s['start']+dt+(fade/2 if i<7 else 0)>m['duration']:raise ValueError(f'Invalid excerpt at track {i+1}')
        if m['lrc'] and not (ROOT/'lyric'/(m['stem']+'.lrc')).is_file():raise FileNotFoundError(m['stem']+'.lrc')
        if not (ROOT/'music'/(m['stem']+'.mp3')).is_file():raise FileNotFoundError(m['stem']+'.mp3')
    return spec,tracks,plans,dt,fade,fps


def audio_mix(work,tracks,plans,dt,fade):
    ins=[];filters=[];n=len(tracks);sr=48000
    for i,(record,plan) in enumerate(zip(tracks,plans)):
        pre=fade/2 if i else 0; post=fade/2 if i<n-1 else 0
        pos=plan['start']-pre;dur=dt+pre+post;src=ROOT/'music'/(record['stem']+'.mp3')
        measured=run(['ffmpeg','-hide_banner','-nostats','-nostdin','-ss',f'{pos:.6f}','-i',src,'-t',f'{dur:.6f}','-map','0:a:0','-af','loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json','-f','null','-']).stderr.decode('utf8','replace')
        report=json.loads(re.findall(r'\{\s*"input_i".*?\}',measured,re.S)[-1]); loud=float(report['input_i']); peak=float(report['input_tp'])
        if not math.isfinite(loud+peak):raise ValueError(f'No measurable audio: {record["stem"]}')
        gain=min(6.,max(-7.,-15.5-loud),-1.35-peak)
        print(f'{i+1:02} {record["name"]}: source {pos:.3f}s + {dur:.3f}s, {loud:.1f} LUFS, gain {gain:+.1f} dB',flush=True)
        ins+=['-ss',f'{pos:.6f}','-t',f'{dur+.10:.6f}','-i',src]
        filters.append(f'[{i}:a:0]aresample={sr},aformat=sample_fmts=fltp:channel_layouts=stereo,atrim=end_sample={round(sr*dur)},asetpts=PTS-STARTPTS,volume={gain:.4f}dB[a{i}]')
    last='a0'
    for i in range(1,n):
        filters.append(f'[{last}][a{i}]acrossfade=ns={round(sr*fade)}:c1=qsin:c2=qsin[x{i}]');last=f'x{i}'
    filters.append(f'[{last}]alimiter=limit=0.87:level=0:latency=1,afade=t=in:d=0.16,afade=t=out:st={n*dt-.60:.6f}:d=0.60,atrim=end_sample={round(sr*n*dt)}[mix]')
    wav=work/'mix.wav';run(['ffmpeg','-v','error','-nostdin','-y',*ins,'-filter_complex',';'.join(filters),'-map','[mix]','-c:a','pcm_s24le',wav]);return wav


def chapters(work,tracks,dt):
    def escape(t):return re.sub(r'([\\=;#])',r'\\\1',t).replace('\n',' ')
    text=';FFMETADATA1\ntitle=此间 · 一江八景（八曲样片）\nalbum=此间\nartist=Panta.Q 郭曲\ncomment=非官方视觉习作 / 八曲原版摘选\n'
    for i,m in enumerate(tracks):text+=f'[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(i*dt*1000)}\nEND={round((i+1)*dt*1000)}\ntitle={i+1:02} · {escape(m["name"])}\n'
    f=work/'chapters.ffmetadata';f.write_text(text,'utf8');return f


def ease(a):
    a=min(1,max(0,a));return a*a*(3-2*a)


def paint(plates,base,t,dt,fade):
    edge=math.floor(t/dt+.5);u=(t-edge*dt+fade/2)/fade
    if 0<edge<len(plates) and 0<=u<1:
        a=plates[edge-1].frame(t,t-(edge-1)*dt);b=plates[edge].frame(t,t-edge*dt);out=Image.blend(a,b,ease(u))
        # Landscapes dissolve; one type plate lifts off the paper before the next is printed.
        # No double song titles or double lyrics at the midpoint.
        old=u<.5; f=a if old else b;alpha=ease(1-2*u if old else 2*u-1)
        for region in [(110,280,868,893),(1000,995,1700,1052)]:
            out.paste(Image.blend(base.crop(region),f.crop(region),alpha),region[:2])
        return out
    i=min(len(plates)-1,int(t/dt));return plates[i].frame(t,t-i*dt)


def encode(work,tracks,plans,dt,fade,fps,wav):
    base=common(sheet());plates=[Plate(i,s,m,base,ROOT/'lyric') for i,(s,m) in enumerate(zip(plans,tracks))]
    frames=round(dt*len(plates)*fps);out=work/'film.mp4';ffmeta=chapters(work,tracks,dt);log=work/'encode.log'
    args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1920x1080','-framerate',str(fps),'-i','pipe:0','-i',str(wav),'-f','ffmetadata','-i',str(ffmeta),'-map','0:v:0','-map','1:a:0','-map_metadata','2','-map_chapters','2','-vf','scale=out_color_matrix=bt709,format=yuv420p','-color_range','tv','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','fast','-crf','17','-g',str(fps*2),'-c:a','aac','-b:a','192k','-ar','48000','-ac','2','-movflags','+faststart',str(out)]
    with log.open('wb') as error:
        p=sp.Popen(args,stdin=sp.PIPE,stdout=sp.DEVNULL,stderr=error)
        try:
            for f in range(frames):
                if f%round(dt*fps)==0:print(f'Rendering plate {int(f/(dt*fps))+1}/{len(plates)} ...',flush=True)
                p.stdin.write(paint(plates,base,f/fps,dt,fade).tobytes())
            p.stdin.close();rc=p.wait()
        except BaseException:
            if p.poll() is None:p.kill()
            p.wait();err=log.read_text('utf8','replace').strip()
            if err:print(err[-3500:],file=sys.stderr)
            raise
    if rc:raise RuntimeError(log.read_text('utf8','replace')[-3500:])
    return out


def verify(movie,tracks,dt,fps):
    data=json.loads(run(['ffprobe','-v','error','-show_format','-show_streams','-show_chapters','-of','json',movie]).stdout)
    a=next(s for s in data['streams'] if s['codec_type']=='audio');v=next(s for s in data['streams'] if s['codec_type']=='video');ch=data.get('chapters',[]);sec=len(tracks)*dt
    ok=(v['codec_name']=='h264' and (v['width'],v['height'])==(1920,1080) and Fraction(v['avg_frame_rate'])==fps and int(v['nb_frames'])==round(fps*sec) and a['codec_name']=='aac' and a['channels']==2 and int(a['sample_rate'])==48000 and abs(float(a['duration'])-sec)<.04 and abs(float(v['duration'])-sec)<.001 and len(ch)==len(tracks))
    if not ok:raise RuntimeError('Film has an unexpected duration, stream specification or chapter count.')
    for i,m in enumerate(tracks):
        if abs(float(ch[i]['start_time'])-i*dt)>.002 or abs(float(ch[i]['end_time'])-(i+1)*dt)>.002 or m['name'] not in ch[i]['tags']['title']:raise ValueError('Chapter mismatch')
    run(['ffmpeg','-v','error','-nostdin','-xerror','-i',movie,'-map','0:v:0','-map','0:a:0','-f','null','-'])
    print(f'PASS: full A/V decode, {sec:.3f}s, {v["nb_frames"]} frames, {len(ch)} ordered chapters.',flush=True)


def contact(movie,work,dt):
    # Extract from the encoded movie, not from the source artwork.
    tilew,tileh=800,450;border,gutter,head=28,14,98
    board=Image.new('RGB',(tilew*2+border*2+gutter,4*tileh+head+border+3*gutter),(230,225,211));d=ImageDraw.Draw(board)
    d.text((border,65),'此间  /  一江八景',font=font('title',40),fill=INK,anchor='ls');d.text((board.width-border,62),'八曲样片  ·  八帧选',font=font('serif',23),fill=RED,anchor='rs')
    for i,off in enumerate([2.1,2.1,2.0,3.3,4.3,1.1,2.4,4.2]):
        data=run(['ffmpeg','-loglevel','error','-nostdin','-ss',f'{i*dt+min(off,dt*.5):.3f}','-i',movie,'-map','0:v:0','-frames:v','1','-vf',f'scale={tilew}:{tileh}:flags=lanczos','-c:v','png','-f','image2pipe','pipe:1']).stdout
        with Image.open(io.BytesIO(data)) as im:board.paste(im.convert('RGB'),(border+(i%2)*(tilew+gutter),head+(i//2)*(tileh+gutter)))
    f=work/'eight-frames.jpg';board.save(f,quality=93,subsampling=0);return f


def deliver(src,dst):
    try:os.replace(src,dst)
    except OSError as e:
        if e.errno!=errno.EXDEV:raise
        shutil.copyfile(src,dst)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--work',type=Path,required=True,help='Parent for a private disposable render directory');ap.add_argument('--out',type=Path,default=ROOT/'output/v1');args=ap.parse_args()
    spec,tracks,plans,dt,fade,fps=load();args.work.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='render-',dir=args.work) as tmp:
        w=Path(tmp);wav=audio_mix(w,tracks,plans,dt,fade);film=encode(w,tracks,plans,dt,fade,fps,wav);verify(film,tracks,dt,fps);poster=contact(film,w,dt)
        args.out.mkdir(parents=True,exist_ok=True);movie_name=NAME.replace('80秒',f'{dt*len(tracks):g}秒');deliver(film,args.out/movie_name);deliver(poster,args.out/CONTACT);print(args.out/movie_name,flush=True)


if __name__=='__main__':main()
