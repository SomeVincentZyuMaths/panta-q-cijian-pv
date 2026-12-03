"""Offline acceptance test. Read the actual MP4 and the eight pinned recordings, not the render log."""
from fractions import Fraction
import json
import subprocess as sp

import av
import cv2
import numpy as np
from PIL import Image, ImageDraw

from score import FPS, H, ROOT, SR, W, FullFlow, clocks, cover, read, run, sources
from lettering import brush, font, INK, SECOND
from voice import X


def need(test, msg):
    if not test: raise ValueError(msg)


def pcm_args(file):
    return ['ffmpeg','-v','error','-xerror','-err_detect','explode','-nostdin','-threads','2','-i',str(file),
            '-map','0:a:0','-ar',str(SR),'-ac','2','-c:a','pcm_s16le','-f','s16le','pipe:1']


def compare_wave(ref, film):
    # Find non-silent 1.5 s windows close to the start, middle and end. Both stereo
    # channels must match at zero gain/clock change, not merely somewhere in the song.
    half = 3*SR//4; pad = SR//32
    times = [range(SR, 8*SR, SR//2), range(len(ref)//2-2*SR, len(ref)//2+2*SR, SR//2),
             range(len(ref)-8*SR, len(ref)-SR, SR//2)]
    points = []
    for span in times:
        c = max(span, key=lambda i: np.abs(ref[i-half:i+half:16].astype('float32')).mean())
        scores = []; offsets = []
        for ch in range(2):
            base = ref[c-half:c+half,ch].astype('float32')
            margin = film[c-half-pad:c+half+pad,ch].astype('float32')
            at = cv2.matchTemplate(margin[None,:],base[None,:],cv2.TM_CCOEFF_NORMED)[0]
            lag = int(at.argmax())-pad; cc = float(at[pad]); gain = np.linalg.norm(margin[pad:-pad])/np.linalg.norm(base)
            need(abs(lag)<=2 and cc>.965 and .94<gain<1.06, f'Audio mismatch @{c/SR:.3f}s ch{ch+1}: cc={cc:.5f}, lag={lag} samples, gain={gain:.4f}')
            scores.append(cc); offsets.append(abs(lag))
        points.append((c/SR,min(scores),max(offsets)))
    # Catch edits, drops or channel swaps BETWEEN the three probes as well. Compare
    # band-limited stereo waveforms for every non-silent four-second block.
    worst = 1.
    for start in range(0,len(ref),4*SR):
        length = min(4*SR,len(ref)-start)//16*16
        if not length: continue
        a,b = [x[start:start+length].reshape(-1,16,2).mean(1,dtype='float32') for x in (ref,film)]
        a-=a.mean(0); b-=b.mean(0); aa=(a*a).sum(0); bb=(b*b).sum(0); use=aa>len(a)*36
        if use.any(): worst=min(worst,float(((a*b).sum(0)[use]/np.sqrt(aa[use]*bb[use]).clip(1)).min()))
    need(worst>.96,f'Audio differs inside a song: four-second-block correlation {worst}')
    return points,worst


def recording_clock(movie, tracks):
    counts=[]; checks=[]
    # Independently re-decode each complete MP3 and the final AAC in playback order.
    # Do not seek by MP3 headers, trust the album JSON duration, or discard encoder delay by guesswork.
    with sp.Popen(pcm_args(movie),stdout=sp.PIPE) as actual:
        try:
            for m in tracks:
                raw=run(pcm_args(ROOT/'music'/(m['stem']+'.mp3'))); ref=np.frombuffer(raw,'<i2').reshape(-1,2)
                segment=actual.stdout.read(len(raw)); need(len(segment)==len(raw),'AAC ends before '+m['name'])
                film=np.frombuffer(segment,'<i2').reshape(-1,2)
                points,low=compare_wave(ref,film);counts.append(len(ref));checks.extend(points)
                print(f'  {m["name"]}: {len(ref)} samples/ch; probes '+', '.join(f'{sec:.2f}s/{cc:.5f}' for sec,cc,_ in points)+f'; all blocks ≥ {low:.5f}',flush=True)
                del ref,film,raw,segment
            tail=actual.stdout.read(4*1025); need(len(tail)%4==0 and len(tail)<4*1024,'More than an AAC packet of excess audio')
            need(actual.wait()==0,'AAC decode error')
        finally:
            if actual.poll() is None: actual.kill()
            actual.stdout.close()
    print(f'  AAC trailing decoder padding: {len(tail)//4} samples/ch; worst probe {min(c for _,c,_ in checks):.6f}, max offset {max(d for _,_,d in checks)} samples',flush=True)
    return clocks(counts)


def container_checks(movie, tracks, plan):
    j=json.loads(run(['ffprobe','-v','error','-show_streams','-show_chapters','-show_format','-of','json',movie])); streams=j['streams']
    (v,)=[s for s in streams if s['codec_type']=='video']; (a,)=[s for s in streams if s['codec_type']=='audio']
    frames=sum(c['frames'] for c in plan); samples=sum(c['samples'] for c in plan)
    need((v['codec_name'],v['width'],v['height'],v['pix_fmt'])==('h264',W,H,'yuv420p'),'Video format')
    need((v['color_space'],v['color_range'],v['color_transfer'],v['color_primaries'])==('bt709','tv','bt709','bt709'),'Video color tags')
    need(Fraction(v['avg_frame_rate'])==Fraction(v['r_frame_rate'])==FPS and int(v['nb_frames'])==frames,'Wrong frame rate/count')
    need((a['codec_name'],int(a['sample_rate']),a['channels'],a['channel_layout'])==('aac',SR,2,'stereo'),'Audio format')
    need(int(a['start_pts'])==int(v['start_pts'])==0,'Nonzero starting timestamp')
    video_time=Fraction(v['time_base'])*v['duration_ts'];audio_time=Fraction(a['time_base'])*a['duration_ts']
    need(video_time==Fraction(frames,FPS) and audio_time==Fraction(samples,SR),'Presentation duration differs from decoded originals')
    need(0<=video_time-audio_time<Fraction(1,FPS),'A/V drift is at least one frame')
    need(len(j['chapters'])==len(tracks)==8,'Expected eight chapters')
    for i,(ch,c,m) in enumerate(zip(j['chapters'],plan,tracks)):
        unit=Fraction(ch['time_base']); start=ch['start']*unit; end=ch['end']*unit
        need(ch['tags']['title']==f'{i+1:02} · {m["name"]}',f'Chapter {i+1} title mismatch')
        # QuickTime chapter tracks may store millisecond granularity.
        need(abs(start-Fraction(c['start'],SR))<=Fraction(1,1000) and abs(end-Fraction(c['start']+c['samples'],SR))<=Fraction(1,1000),f'Chapter {i+1} bounds: {start}..{end}')
    print(f'Container: {frames} frames, {float(video_time):.6f}s picture, {float(audio_time):.6f}s audio, delta {float(video_time-audio_time)*1000:.3f} ms; eight ordered chapters.',flush=True)


def rgb_glyphs(im,setting,line,w):
    mask,rows,xs=setting.line_art(line.index); y=785 if len(rows)>1 else 809
    rgb=np.asarray(im,dtype='int16')[y:y+mask.height,X:X+mask.width]; glyph=np.asarray(mask)>205
    red=(rgb[:,:,0]-rgb[:,:,1]>48)&(rgb[:,:,0]-rgb[:,:,2]>50)
    active=[];future=[]
    for k,(a,b) in enumerate(rows):
        for lo,hi,out in [(max(a,w.lo),min(b,w.hi),active),(max(a,w.hi),b,future)]:
            if hi>lo:
                r=np.s_[k*61:(k+1)*61,round(xs[k][lo-a]):round(xs[k][hi-a])]
                out.extend(red[r][glyph[r]])
    need(len(active)>=10 and np.mean(active)>.62 and (not future or np.mean(future)<.045), f'Wrong word color: line {line.index}, word {w.lo}, active={np.mean(active):.3f}, future={np.mean(future) if future else 0:.3f}')


def frame_at(c, ms):
    return round((c['start']/SR + ms/1000)*FPS)


def plan_stills(setting,c,i):
    length=c['samples']*1000/SR; pool=[]; downstairs=[]
    for l in setting.timeline:
        _, rows, _=setting.line_art(l.index);text=setting.ink.entries[l.index][2]
        for w in l.words:
            t=w.start+.60*(w.end-w.start)
            if w.end-w.start>=300 and any(ch.isalnum() for ch in text[w.lo:w.hi]) and 700<t<length-800:
                cue=(t,l,w);pool.append(cue)
                if len(rows)>1 and w.lo>=rows[1][0]:downstairs.append(cue)
    need(bool(pool),'Missing sung words for chapter '+str(i+1))
    picks=[min(pool,key=lambda p:abs(p[0]-frac*length)) for frac in (.13,.52,.88)]
    if i==1:
        need(bool(downstairs),'No wrapped lyrical phrase'); picks.append(min(downstairs,key=lambda p:abs(p[0]-.65*length)))
    edges=[(0,setting.show[0])]+[(a.words[-1].end+395,b) for a,b in zip(setting.timeline,setting.show[1:])]+[(setting.timeline[-1].words[-1].end+395,length)]
    a,b=max(edges,key=lambda ab:ab[1]-ab[0]);need(b-a>1600,'No independent instrumental/breath checkpoint')
    return [(frame_at(c,t),l,w) for t,l,w in picks],frame_at(c,(a+b)/2)


def exchange(im,setting,line):
    mask,rows,xs=setting.line_art(line.index);need(len(rows)==1,'Unexpected annotation layout')
    rgb=np.asarray(im,dtype='int16');delta=rgb[809:870,X:X+mask.width,0]-rgb[809:870,X:X+mask.width,1];glyph=np.asarray(mask)[:61]>212
    strength=[]
    for w in line.words[1:3]:
        r=np.s_[:,round(xs[0][w.lo]):round(xs[0][w.hi])];strength.append(float(delta[r][glyph[r]].mean()))
    mass=np.maximum(0,delta[53:60,:round(xs[0][-1])]-8).sum(0)
    need(mass.sum()>25,'Missing underline during handoff')
    return (*strength,float(np.average(np.arange(len(mass)),weights=mass)))


def timestamp(t):
    ms=round(t*1000);return f'{ms//60000:02}:{ms%60000//1000:02}.{ms%1000:03}'


def board(images, numbers, tracks, plan, dest):
    w,h,margin,gap,head,foot=736,414,38,20,111,24; cell=h+57
    out=Image.new('RGB',(2*w+2*margin+gap,head+4*cell+foot),(234,237,230));d=ImageDraw.Draw(out)
    d.text((margin,76),'此间',font=brush(64),anchor='ls',fill=INK);d.line((margin+157,56,margin+206,56),fill=(126,142,136))
    d.text((margin+229,70),'云起时',font=font('serif',34),anchor='ls',fill=INK)
    d.text((out.width-margin,67),'PANTA.Q   /   全专辑八章   /   V2.2',font=font('sans',23),anchor='rs',fill=SECOND)
    for i,(im,n,m,c) in enumerate(zip(images,numbers,tracks,plan)):
        x=margin+i%2*(w+gap);y=head+i//2*cell;out.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
        d.text((x,y+h+32),f'{i+1:02}   {timestamp(c["start"]/SR)}',font=font('latin',19),anchor='ls',fill=(139,76,58))
        d.text((x+170,y+h+32),m['name'],font=font('lyric',23),anchor='ls',fill=INK)
        d.text((x+w,y+h+30),'取帧  '+timestamp(n/FPS),font=font('sans',15),anchor='rs',fill=SECOND)
    cover.save_jpg(out,dest)


def video_checks(movie,tracks,views,plan,dest):
    scores=[];picked={};gaps=set();hero=[]
    for i,(m,v,c) in enumerate(zip(tracks,views,plan)):
        s=FullFlow(i,m,v,c['samples']/SR);scores.append(s);probes,silence=plan_stills(s,c,i)
        for n,l,w in probes:picked[n]=(i,l,w)
        gaps.add(silence);hero.append(probes[-1 if i==1 else 1][0])
    # A fixed hand-checked phrase, also present in the historical 80 s preview.
    s=scores[1];line=next(l for l in s.timeline if l.words[0].start==51565);start=frame_at(plan[1],line.words[2].start-22)
    test=set(picked)|gaps|set(range(start,start+6)); images={};handoff=[];count=0
    with av.open(str(movie),'r') as container:
        stream=container.streams.video[0];stream.thread_type='FRAME';stream.codec_context.thread_count=6;stream.codec_context.options={'err_detect':'explode'}
        for n,f in enumerate(container.decode(stream)):
            need(not f.is_corrupt and f.pts*f.time_base==Fraction(n,FPS),f'Bad decode or non-contiguous timestamp at frame {n}')
            if n in test:
                im=f.to_image()
                if n in picked:
                    i,l,w=picked[n];rgb_glyphs(im,scores[i],l,w)
                if n in gaps:
                    patch=np.asarray(im)[780:930,120:535];dark=(patch.max(2)<137).sum()
                    need(dark<80,f'Lyrics in a vocal rest at {timestamp(n/FPS)} ({dark} ink pixels)')
                if start<=n<start+6:handoff.append(exchange(im,s,line))
                if n in hero:images[n]=im
            count+=1
            if count%12000==0:print(f'  Decoded and checked {count} video timestamps…',flush=True)
    need(count==sum(c['frames'] for c in plan),'Missing decoded frames')
    old,new,pen=np.array(handoff).T
    need(old[0]>45 and old[-1]<16 and new[0]<14 and new[-1]>45 and np.diff(old).max()<10 and np.diff(new).min()>-10 and max(-np.diff(old).min(),np.diff(new).max())<65 and pen[-1]-pen[0]>24 and -2.5<np.diff(pen).min() and np.diff(pen).max()<24,f'Ink or pen jumped: {handoff}')
    board([images[n] for n in hero],hero,tracks,plan,dest)
    print(f'Video: {count} decoded frames / {len(picked)} active-word probes (including a second text row) / {len(gaps)} clear vocal rests / six consecutive ink and underline frames. Contact sheet extracted from this bitstream.',flush=True)


def verify(movie, dest):
    cv2.setNumThreads(2); tracks,views,_=sources()
    full=read(ROOT/'scripts/v2.2/full/butterfly-timing.json'); old=read(ROOT/'scripts/v2.1/guide.json')
    need(len(full['lines'])==64 and all(r in full['lines'] for r in old['lines']),'Butterfly timing coverage/preview anchors changed')
    print('Verifying the actual album master:',movie,flush=True)
    plan=recording_clock(movie,tracks);container_checks(movie,tracks,plan);video_checks(movie,tracks,views,plan,dest)
