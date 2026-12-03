"""Verify the encoded timeline, pigments and byline pixels, not just their drawing parameters."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw

from ribbon import COLORS, FACE_PX, HEIGHT, KITE_FRAME, PIGMENTS, Ruler, signature, wenkai
from inner import FONT, book
from audit33 import chapter_clock, decoded_at, inspect_pages, jpg, stream_hash
from score import FPS, ROOT, SR, W, cover, run, sources
from verify_full import container_checks, need, recording_clock, timestamp, video_checks

LABEL='此间·云起时-v3.4-'; CLIP='22秒换曲预览.mp4'; CUT=16*60+29; LENGTH=22


def stream(cont):
    st=cont.streams.video[0]; st.thread_type='FRAME'; st.codec_context.thread_count=4; return st


def rail_check(rgb, ruler, n):
    # Independent of the renderer's chapter-local interpolation: derive the head directly from album PTS.
    x=np.arange(W); totalframes=ruler.plan[-1]['frame']+ruler.plan[-1]['frames']
    head=W if n==totalframes-1 else W*n*(SR//FPS)/ruler.total
    observed=np.median(rgb[1:6],axis=0); wash,ink=ruler.rows.astype('float32')
    heard=x+.5<=head; safe=np.ones(W,dtype=bool)
    for cut in ruler.edges[1:-1]: safe &= abs(x+.5-cut)>4
    now=np.linalg.norm(observed-ink,axis=1)<np.linalg.norm(observed-wash,axis=1)
    off=int(((now!=heard)&safe).sum()); need(off<=2,f'Wrong progress at frame {n}: {off} pixels')
    expected=np.where(heard[:,None],ink,wash); interior=safe & (abs(x+.5-head)>3)
    err=np.abs(observed-expected).max(axis=1); worst=0.
    for a,b in zip(ruler.edges,ruler.edges[1:]):
        q=float(np.percentile(err[a:b][interior[a:b]],95)); worst=max(worst,q)
    need(worst<11,f'Wrong chapter pigment at frame {n}: p95 RGB error {worst}')
    if n in (0,totalframes-1): need(np.all(now[safe]==heard[safe]),'First/last frame not empty/complete')
    return off,round(worst,2)


def credit_check(rgb,i,names):
    alpha=np.array(signature(i,names).getchannel('A')); xmax=np.nonzero(alpha)[1].max()+10
    # Only the name field, not the running number. Check uncovered paper too (no ghost of the italic).
    a=alpha[:,124:xmax]; patch=rgb[958:1012,119+124:119+xmax]
    dark=patch@np.array([.2126,.7152,.0722]) < 146
    strong=a>215; hits=float(dark[strong].mean()); ghost=float((dark&(a<18)).sum()/strong.sum())
    need(hits>.97 and ghost<.055,f'Credit glyph mismatch in chapter {i+1}: recall={hits}, ghost={ghost}')
    return [round(hits,4),round(ghost,4)]


def preserved(new,old):
    # Compression noise is normal; do not accept a moved title, redrawn landscape or a different notes page.
    boxes=[(85,48,1050,774),(995,20,1918,1070),(95,775,990,944),(110,949,246,1016)]
    peaks=[]
    for x,y,r,b in boxes:
        e=np.abs(new[y:b:2,x:r:2].astype('int16')-old[y:b:2,x:r:2]).max(axis=2)
        p=float(np.percentile(e,99)); need(e.mean()<2.6 and p<17,f'v3.3 picture changed in {(x,y,r,b)}: mean={e.mean():.2f} p99={p}'); peaks.append(p)
    return round(max(peaks),2)


def gallery(heroes,tracks):
    w=1200; margin=38; right=395; panel=w-right-margin; row=108; top=122
    out=Image.new('RGB',(w,top+8*row+24),(237,237,226)); d=ImageDraw.Draw(out)
    d.text((margin,24),'此间   /   八色曲程',font=wenkai(39),fill=(41,62,61))
    d.text((w-margin,47),'PANTA.Q   /   V3.4',anchor='rm',font=wenkai(23),fill=(78,94,92))
    d.text((margin,79),'每章中段的成片取帧：画面上沿的进度，左下角的署名。',font=wenkai(21),fill=(86,97,90))
    for i,((im,n),m,p,ink) in enumerate(zip(heroes,tracks,PIGMENTS,COLORS)):
        y=top+i*row; d.line((margin,y-1,w-margin,y-1),fill=(207,210,197))
        d.rectangle((margin,y+22,margin+5,y+75),fill=ink)
        d.text((margin+21,y+12),f'{i+1:02}   {m["name"]}',font=wenkai(26),fill=(49,68,65))
        d.text((margin+22,y+56),p['pigment']+'   /   '+timestamp(n/FPS)[:5],font=wenkai(19),fill=(84,97,89))
        out.paste(im.crop((0,0,W,HEIGHT)).resize((panel,HEIGHT),Image.Resampling.LANCZOS),(right,y+16))
        out.paste(im.crop((104,947,104+panel,1008)),(right,y+29))
    return out


def check_clip(path,movie):
    info=json.loads(run(['ffprobe','-v','error','-show_streams','-show_chapters','-of','json',path]))
    video,audio=info['streams']; need(int(video['nb_frames'])==FPS*LENGTH and video['start_pts']==0 and float(video['duration'])==LENGTH,'Wrong cut duration')
    need(audio['codec_name']=='aac' and audio['channels']==2 and abs(float(audio['duration'])-LENGTH)<.03 and not info['chapters'],'Wrong preview streams')
    with av.open(str(path)) as a,av.open(str(movie)) as b:
        sa,sb=stream(a),stream(b)
        for n in (0,3*FPS,4*FPS,KITE_FRAME-CUT*FPS,LENGTH*FPS-1):
            ia=np.asarray(decoded_at(a,sa,n))[::5,::5].astype('int16'); ib=np.asarray(decoded_at(b,sb,CUT*FPS+n))[::5,::5]
            need(np.abs(ia-ib).mean()<3.5,'Preview frame differs from full master')


def accept(movie,work,*,make_clip):
    cover.cv.setNumThreads(2); tracks,views,art=sources(); products=[]
    title=json.loads(run(['ffprobe','-v','error','-show_entries','format_tags=title','-of','json',movie]))['format']['tags']['title']
    need('v3.4' in title and [m['id'] for m in tracks]==[p['id'] for p in PIGMENTS],'Wrong edition or pigment order')
    need(sha256(FONT.read_bytes()).hexdigest()=='f4b8a34d1f838fe411540cb7c97b1c384ac9738a876c4104500bc42508b2312a','Unexpected WenKai font')
    old=ROOT/'output/v3.3/此间·云起时-v3.3-全专辑.mp4'; audio=stream_hash(movie)
    if old.is_file():
        need(stream_hash(old)==audio and chapter_clock(old)==chapter_clock(movie),'Audio or chapter clock changed from v3.3')
    plan=recording_clock(movie,tracks); container_checks(movie,tracks,plan); ruler=Ruler(plan)
    frames=sum(c['frames'] for c in plan); need(frames==46048,'Unexpected source clock')
    video_checks(movie,tracks,views,plan,work/'karaoke-audit.jpg')
    if not old.is_file(): inspect_pages(movie,work,tracks,views,plan,art)  # clean rebuild: independent raw-art notes check
    heroes=[]; log=[]; refs=0; totalprobes=0
    with ExitStack() as stack:
        cont=stack.enter_context(av.open(str(movie))); st=stream(cont)
        if old.is_file(): prev=stack.enter_context(av.open(str(old))); ost=stream(prev)
        for i,(m,c) in enumerate(zip(tracks,plan)):
            first=c['frame']; end=first+c['frames']; mid=(first+end)//2
            references={mid,end-7*FPS}
            for pg in book()[1][i]['pages'][:-1]: references.add(round((c['start']/SR+pg['end']-2)*FPS))
            if i==4: references.add(KITE_FRAME)
            pts=sorted({first,first+1,first+2*FPS,first+c['frames']//4,first+3*c['frames']//4,end-2,end-1}|references)
            checks=[]; letters=[]; deltas=[]
            for n in pts:
                im=decoded_at(cont,st,n); rgb=np.asarray(im); checks.append(rail_check(rgb,ruler,n))
                if n in references:
                    letters.append(credit_check(rgb,i,m['artists']))
                    if old.is_file(): deltas.append(preserved(rgb,np.asarray(decoded_at(prev,ost,n)))); refs+=1
                if n==mid: heroes.append((im,n))
                if n==KITE_FRAME:
                    name=Path('16分48秒-放风筝.jpg'); jpg(im,work/name); products.append(name)
            totalprobes+=len(pts); log.append(dict(track=m['name'],pigment=PIGMENTS[i],artists=m['artists'],edge=list(ruler.edges[i:i+2]),checkedFrames=pts,
                maxWrongColumns=max(a for a,b in checks),maxPigmentP95=max(b for a,b in checks),minBylineRecall=min(a for a,b in letters),maxGhostFraction=max(b for a,b in letters),maxUnchangedP99=max(deltas,default=None)))
            print(f'  Edge / byline {i+1}/8: {len(pts)} exact frames; {m["name"]}',flush=True)
    name=Path('八色曲程与署名.jpg'); jpg(gallery(heroes,tracks),work/name); products.append(name)
    clip=work/CLIP if make_clip else movie.parent/CLIP
    if make_clip:
        run(['ffmpeg','-v','error','-xerror','-nostdin','-y','-ss',str(CUT),'-i',movie,'-t',str(LENGTH),'-map','0:v:0','-map','0:a:0','-map_chapters','-1','-map_metadata','-1',
             '-c:v','libx264','-threads:v','4','-preset','fast','-crf','17','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-metadata','title=此间 · v3.4 换曲预览',
             '-video_track_timescale',str(SR),'-movflags','+faststart',clip]); products.append(Path(CLIP))
    if clip.is_file(): check_clip(clip,movie)
    report=dict(edition='v3.4',frames=frames,samplesPerChannel=ruler.total,audioPacketSHA256=audio,matchedV33AudioAndChapters=old.is_file(),
                unchangedV33FramesCompared=refs,topRows=HEIGHT,artistFace='LXGW WenKai Medium (proportional)',artistPx=FACE_PX,
                exactRibbonFrames=totalprobes,previewSeconds=LENGTH if clip.is_file() else None,tracks=log)
    name=Path(LABEL+'验收.json'); (work/name).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8'); products.append(name)
    return products
