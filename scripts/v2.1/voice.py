"""Source-time karaoke: ink for the past, cinnabar only while this syllable sounds."""
from bisect import bisect_right
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw
from lettering import Setting, font, paste, tracked

SUNG = (36, 63, 65)
WAIT = (86, 102, 104)
LIVE = (168, 55, 31)
SIGNATURE = (62, 80, 79)
X = 118
HERE = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    lo: int
    hi: int


@dataclass(frozen=True)
class Line:
    index: int
    words: tuple[Span, ...]

    def state(self, t):
        past = 0
        for w in self.words:
            if t < w.start:
                break
            if t < w.end:
                return past, w, (t-w.start)/(w.end-w.start)
            past = w.hi
        return past, None, 0.0  # A breath, or the end of a held syllable.


def get_lines(ink, meta, lyricdir, start, length):
    a, b = round(start*1000), round((start+length)*1000)
    manual = {}
    if not meta['yrc']:
        guide = json.loads((HERE/'guide.json').read_text('utf8'))
        digest = sha256((lyricdir/(meta['stem']+'.lrc')).read_bytes()).hexdigest()
        recording = sha256((lyricdir.parent/'music'/(meta['stem']+'.mp3')).read_bytes()).hexdigest()
        if (guide['trackId'] != meta['id'] or meta['sha256'] != guide['audioSha256'] or
                recording != guide['audioSha256'] or digest != guide['lrcSha256'] or
                a < guide['scopeMs'][0] or b > guide['scopeMs'][1]):
            raise ValueError(f"No verified sample timing for {meta['name']} at {a}..{b} ms; update guide.json")
        manual = {r['lrcMs']: r for r in guide['lines']}
    lines = []
    for i,(ts, _, text, words) in enumerate(ink.entries):
        key = round(ts*1000)
        if words:
            runs = [(round(w*1000), round((w+d)*1000), len(s)) for w,d,s in words]
            if runs[-1][1] < a-800 or runs[0][0] > b+800:
                continue
        elif key in manual:
            row = manual.pop(key)
            edges = [*row['onsetsMs'], row['offMs']]
            if len(edges) != len(text)+1:
                raise ValueError('The annotated line has changed')
            runs = [(u,v,1) for u,v in zip(edges,edges[1:])]
        else:
            continue
        spans = []; pos = 0
        for u,v,n in runs:
            if v <= u or n < 1 or (spans and u < spans[-1].end):
                raise ValueError(f'Non-monotone sung interval: {meta["name"]} at {u}')
            spans.append(Span(u,v,pos,pos+n)); pos += n
        if pos != len(text):
            raise ValueError('Timing and printed line have different lengths')
        lines.append(Line(i,tuple(spans)))
    if manual or not lines:
        raise ValueError(f"Missing source lines for {meta['name']}")
    return sorted(lines,key=lambda l:l.words[0].start)


def cast(idx, names):
    """Chinese signatures in WenKai; preserve Latin names as Latin, on an optical baseline."""
    im = Image.new('RGBA',(1100,54)); d = ImageDraw.Draw(im)
    end = tracked(d,(0,31),f'{idx+1:02d} / 08',font('latin',18),(71,90,90,255),1.1)
    d.line((end+19,25,end+51,25), fill=(111,125,117,190),width=1)
    x=end+68
    for j,name in enumerate(names):
        if j:
            cx=x+16; d.polygon([(cx,22),(cx+2,24),(cx,26),(cx-2,24)],fill=(153,81,55,235)); x+=34
        prev=''
        for run in re.findall(r'[\x20-\x7e]+|[^\x20-\x7e]+',name):
            if prev and not (prev[-1].isspace() or run[0].isspace()): x+=3
            if run.isascii():
                f=font('italic',25); d.text((x,32),run,font=f,anchor='ls',fill=(*SIGNATURE,255));x+=f.getlength(run)
            else:
                x=tracked(d,(x,33),run,font('lyric',31),(*SIGNATURE,255),1.1)
            prev=run
    if x>im.width-4: raise ValueError('Artist credits overflow')
    return im


class Singing(Setting):
    lyric_size=49

    def __init__(self,i,meta,art,cut,lyricdir,duration):
        super().__init__(i,meta,art,cut,lyricdir)
        self.footer=cast(i,meta['artists'])
        self.timeline=get_lines(self.ink,meta,lyricdir,self.start,duration)
        self.show=[]; prev=-10**9
        for line in self.timeline:
            first=line.words[0].start
            self.show.append(min(first,max(first-190,prev)))
            prev=line.words[-1].end

    def snapshot(self,local):
        t=round((self.start+local)*1000); k=bisect_right(self.show,t)-1
        if k<0: return None
        line=self.timeline[k]; end=line.words[-1].end+360
        if k+1<len(self.show): end=min(end,self.show[k+1])
        if t>=end: return None
        # Never fade a live syllable out merely because the next one is close.
        fadeout=max(1,min(160,end-line.words[-1].end)); fadein=max(1,min(85,line.words[0].start-self.show[k]))
        alpha=min(1,(t-self.show[k]+1)/fadein,(end-t)/fadeout)
        return line, *line.state(t), max(0,alpha)

    def letters(self,im,local,gain=1):
        if gain<.004: return
        paste(im,self.title,(118,203),gain); paste(im,self.footer,(119,958),gain)
        state=self.snapshot(local)
        if state is None: return
        line,past,active,progress,a=state; a*=gain
        if a<.008: return
        mask,rows,xs=self.line_art(line.index); mask=mask if a>=.998 else mask.point(lambda v:round(v*a))
        y=785 if len(rows)>1 else 809
        im.paste(WAIT,(X,y),mask)
        def paint(lo,hi,color,marker=False):
            for k,(u,v) in enumerate(rows):
                left,right=max(lo,u),min(hi,v)
                if right<=left: continue
                x0,x1=round(xs[k][left-u]),min(mask.width,round(xs[k][right-u])); top=k*61
                sl=mask.crop((x0,top,x1,top+61)); im.paste(color,(X+x0,y+top),sl)
                if marker:
                    # A fine seal-colour stroke grows under the voiced word, including long vowels.
                    x0+=3; x1-=4; draw=ImageDraw.Draw(im,'RGBA'); yy=y+top+56
                    done=min(hi,right)-max(lo,left); amount=max(0,min(1,(progress*(hi-lo)-(left-lo))/max(1,done)))
                    draw.line((X+x0,yy,X+x0+max(3,(x1-x0)*amount),yy),fill=(*LIVE,round(210*a)),width=2)
        if past: paint(0,past,SUNG)
        if active: paint(active.lo,active.hi,LIVE,True)
