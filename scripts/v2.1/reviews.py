"""All deliverable stills and close-ups are sampled from the encoded release, not mock-ups."""
import numpy as np
from PIL import Image,ImageDraw
import film as cover
from lettering import font,INK,SECOND
from voice import X

SNAPS=(2.40,4.58,2.0,4.1,4.3,1.2,2.5,3.2)
LYRIC_STRIP=(13.63,14.58,15.55)


def frame_at(movie,number,fps):
    # Seek just before the exact display timestamp: the next decoded frame is number,
    # not number+1 due to decimal rounding in ffmpeg's -ss.
    return cover.still_time(movie,max(0,(number-.18)/fps))


def strip(images,frames,fps):
    board=Image.new('RGB',(1050,442),(230,235,231));d=ImageDraw.Draw(board)
    d.text((34,53),'一行歌词，三个瞬间',font=font('lyric',36),anchor='ls',fill=INK)
    d.text((1014,49),'蝴蝶，姐姐，和歌   /   V2.1',font=font('serif',20),anchor='rs',fill=SECOND)
    d.line((34,75,1015,75),fill=(168,178,173))
    for i,(im,n) in enumerate(zip(images,frames)):
        y=91+i*110; sec=n/fps;d.text((36,y+51),f'{int(sec//60):02d}:{sec%60:05.2f}',anchor='ls',font=font('latin',22),fill=SECOND)
        board.paste(im.crop((96,789,950,881)),(162,y))
    return board


def motion_cut(movie,work,dt):
    labels=Image.new('RGBA',(1280,720));d=ImageDraw.Draw(labels)
    for j,(name,track) in enumerate([('渡舟','01'),('石桥','03'),('归灯','04'),('归雁','08')]):
        x,y=640*(j%2)+19,360*(j//2)+18
        d.rounded_rectangle((x,y,x+111,y+34),radius=2,fill=(229,233,224,222));d.text((x+10,y+23),track,font=font('latin',16),anchor='ls',fill=SECOND)
        d.line((x+37,y+10,x+37,y+24),fill=(165,106,78));d.text((x+48,y+25),name,font=font('lyric',23),anchor='ls',fill=INK)
    d.line((639,0,639,719),fill=(220,224,216),width=2);d.line((0,359,1279,359),fill=(220,224,216),width=2)
    badge=work/'labels.png';labels.save(badge); ins=[];filters=[];sec=min(8,dt-1.4)
    for j,(idx,x,y) in enumerate([(0,708,675),(2,910,642),(3,844,600),(7,665,130)]):
        ins+=['-ss',f'{idx*dt+.75:.5f}','-t',str(sec),'-i',movie]
        filters.append(f'[{j}:v:0]setpts=PTS-STARTPTS,crop=640:360:{x}:{y}[c{j}]')
    filters+=['[c0][c1][c2][c3]xstack=inputs=4:layout=0_0|640_0|0_360|640_360[grid]','[grid][4:v]overlay=0:0,format=yuv420p[out]']
    out=work/'motion.mp4';cover.v1.run(['ffmpeg','-v','error','-nostdin','-y',*ins,'-i',badge,'-filter_complex_threads','2','-filter_complex',';'.join(filters),'-map','[out]','-map_metadata','-1','-map_chapters','-1','-an','-t',str(sec),'-c:v','libx264','-crf','18','-preset','fast','-movflags','+faststart',out]);return out


def check_mask(setting,line,active,image):
    mask,rows,positions=setting.line_art(line.index);glyph=np.asarray(mask)>175
    y=785 if len(rows)>1 else 809
    rgb=np.asarray(image.crop((X,y,X+mask.width,y+mask.height)),dtype='int16');r,g,b=rgb.transpose(2,0,1)
    red=(r-g>54)&(r-b>60); expected=np.zeros_like(red)
    for k,(u,v) in enumerate(rows):
        lo,hi=max(u,active.lo),min(v,active.hi)
        if lo<hi:
            expected[k*61:(k+1)*61,round(positions[k][lo-u]):round(positions[k][hi-u])]=True
    hit=red[glyph&expected];other=red[glyph&~expected]
    if len(hit)<15 or hit.mean()<.77 or (len(other) and other.mean()>.06):
        raise ValueError(f'Encoded karaoke mask mismatch: {hit.mean():.3f} active / {other.mean():.3f} other')


def audit(movie,film):
    for i,setting in enumerate(film.types):
        checked=0
        for line in setting.timeline:
            valid=[]
            for w in line.words:
                if w.end-w.start<125:continue
                local=(w.start+w.end)/2000-setting.start
                if .55<local<film.dt-.55:valid.append((local,w))
            if len(valid)<2:continue
            for local,w in (valid[0],valid[-1]):
                frame=round((i*film.dt+local)*film.fps); actual=setting.snapshot(frame/film.fps-i*film.dt)
                if actual is None or actual[2]!=w:raise ValueError('Source clock is off the frame grid')
                check_mask(setting,line,w,frame_at(movie,frame,film.fps)); checked+=1
            break
        if checked!=2:raise ValueError(f'No two audible test words for #{i+1}')
    print('PASS: decoded cinnabar glyph moves between two different sung words in every chapter (16 frames).',flush=True)
