"""The close-up, six consecutive lyric states, and all eight stills come from the release bitstream."""
import numpy as np
from PIL import Image,ImageDraw
import film as cover
from lettering import brush,font,INK,SECOND
from reviews import frame_at
from voice import X

PAPER=(232,233,224);RULE=(177,177,160);RUST=(154,79,57)
CLOSE_START=11.25;CLOSE_SEC=8


def handoff(f,at):
    """Measure the ink on the *glyphs* and the centroid of the *separate* pen below them."""
    s=f.types[1];samples=[];first=round(14.333333*f.fps)
    for n in range(first,first+6):
        t=n/f.fps-f.dt;line,_=s.visible((s.start+t)*1000);mask,rows,xs=s.line_art(line.index)
        rgb=np.asarray(at(n),dtype='int16');y=785 if len(rows)>1 else 809
        delta=rgb[y:y+61,X:X+mask.width,0]-rgb[y:y+61,X:X+mask.width,1];glyph=np.asarray(mask)[:61]>212
        values=[]
        for w in line.words[1:3]:
            rect=np.s_[:,round(xs[0][w.lo]):round(xs[0][w.hi])];values.append(float(delta[rect][glyph[rect]].mean()))
        mass=np.maximum(0,delta[53:60,:round(xs[0][-1])]-8).sum(0)
        if mass.sum()<25:raise ValueError(f'Missing underline at frame {n}')
        samples.append((*values,np.average(np.arange(len(mass)),weights=mass)))
    old,new,pen=np.asarray(samples).T
    if not (old[0]>45 and old[-1]<15 and new[0]<12 and new[-1]>45 and
            np.max(np.diff(old))<9 and np.min(np.diff(new))>-9 and
            max(np.max(-np.diff(old)),np.max(np.diff(new)))<65 and
            pen[-1]-pen[0]>24 and np.min(np.diff(pen))>-2.5 and np.max(np.diff(pen))<24):
        raise ValueError(f'Ink handoff snapped or led the vocal: {samples}')
    return samples


def strip(at,fps):
    out=Image.new('RGB',(1176,548),PAPER);d=ImageDraw.Draw(out)
    d.text((40,72),'一字入墨',font=brush(58),anchor='ls',fill=INK);d.text((1135,66),'蝴蝶，姐姐，和歌   /   连续六帧   /   V2.2',font=font('serif',23),anchor='rs',fill=SECOND)
    d.line((39,91,1136,91),fill=RULE)
    for j in range(6):
        n=round(14.333333*fps)+j;x=40+j%2*558;y=111+j//2*139
        d.text((x+1,y+20),f'{j+1:02}     /     {n/fps:06.3f} s',font=font('latin',18),anchor='ls',fill=RUST)
        crop=at(n).crop((101,789,532,889));out.paste(crop.resize((524,121),Image.Resampling.LANCZOS),(x,y+24))
    return out


def stills(f,at,dest):
    imgs=[at(round((i*f.dt+v['still'])*f.fps)) for i,v in enumerate(f.views)]
    cover.save_jpg(cover.contact(imgs,f.version),dest/'board.jpg');cover.save_jpg(imgs[1],dest/'hero.jpg');cover.save_jpg(strip(at,f.fps),dest/'flow.jpg')


def closeup(f,movie,work):
    slate=Image.new('RGB',(1280,540),PAPER);d=ImageDraw.Draw(slate)
    d.text((48,60),'此间    /    云起时',font=font('serif',25),anchor='ls',fill=SECOND)
    d.text((46,162),'逐字近看',font=brush(82),anchor='ls',fill=INK)
    d.line((51,191,97,191),fill=RUST,width=2);d.text((116,199),'02    蝴蝶，姐姐，和歌',font=font('lyric',29),anchor='ls',fill=INK)
    d.text((52,249),'V2.2    /    24 FPS    /    1:1 TIME',font=font('latin',19),anchor='ls',fill=SECOND)
    d.line((48,280,1232,280),fill=RULE);plate=work/'study.png';slate.save(plate)
    movieout=work/'close.mp4'
    # No synthetic redraw or slowed-down illustrative captions: both windows are the exact same decoded frame.
    vf=('[0:v]setpts=PTS-STARTPTS,split[a][b];[a]scale=416:234:flags=lanczos[wide];'
        '[b]crop=600:116:94:781,scale=1184:228:flags=lanczos[glyph];'
        '[1:v][wide]overlay=816:26[mat];[mat][glyph]overlay=48:296:shortest=1,format=yuv420p[out]')
    cover.v1.run(['ffmpeg','-v','error','-nostdin','-y','-ss',str(CLOSE_START),'-i',movie,'-loop','1','-framerate',str(f.fps),'-i',plate,
                  '-filter_complex_threads','2','-filter_complex',vf,'-map','[out]','-map','0:a:0','-map_metadata','-1','-map_chapters','-1',
                  '-t',str(CLOSE_SEC),'-c:v','libx264','-crf','17','-preset','fast','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                  '-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart',movieout]);return movieout


def audit(f,movie):
    """Allow a short afterglow on a previous syllable; a future word must never turn vermilion early."""
    for i,s in enumerate(f.types):
        candidate=[]
        for line in s.timeline:
            for w in line.words:
                local=(w.start+.59*(w.end-w.start))/1000-s.start
                if w.end-w.start>=220 and .62<local<f.dt-.65:candidate.append((round((i*f.dt+local)*f.fps),line,w))
        if len(candidate)<2:raise ValueError(f'No stable test words for #{i+1}')
        for n,line,w in (candidate[0],candidate[-1]):
            im=np.asarray(frame_at(movie,n,f.fps),dtype='int16');mask,rows,xs=s.line_art(line.index);y=785 if len(rows)>1 else 809
            rgb=im[y:y+mask.height,X:X+mask.width];red=(rgb[:,:,0]-rgb[:,:,1]>50)&(rgb[:,:,0]-rgb[:,:,2]>53)
            glyph=np.asarray(mask)>200;hit=[];future=[]
            for k,(a,b) in enumerate(rows):
                def sample(l,r):
                    rect=np.s_[k*61:(k+1)*61,round(xs[k][l-a]):round(xs[k][r-a])];return red[rect][glyph[rect]]
                l,r=max(w.lo,a),min(w.hi,b)
                if l<r:hit.extend(sample(l,r))
                if max(w.hi,a)<b:future.extend(sample(max(w.hi,a),b))
            if len(hit)<10 or np.mean(hit)<.63 or (future and np.mean(future)>.045):raise ValueError(f'Chapter {i+1} / frame {n}: wrong active or future glyph')
    print('PASS: decoded active ink and unlit future glyphs at 16 independent musical positions.',flush=True)
    handoff(f,lambda n:frame_at(movie,n,f.fps));print('PASS: six consecutive decoded frames exchange ink and move the pen without a one-frame jump.',flush=True)
