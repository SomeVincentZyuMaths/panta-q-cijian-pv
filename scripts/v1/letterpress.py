"""The typesetting plate and timed ink for the original LRC / YRC files."""
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from math import floor
from random import Random
import os, re
from PIL import Image, ImageDraw, ImageFont
from engraving import D, disk_mask, mix
from motifs import draw as draw_motif

INK=(34,57,54); SOFT=(75,89,79); RED=(155,71,47); HAIR=(177,167,143)
BX,BY=872,63
CW,CH=730,145
FONTS=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'


@lru_cache(maxsize=90)
def font(kind,size):
    options={
        'title':('PV_SERIF',['NotoSerifSC-VF.ttf','simsun.ttc']),
        'serif':('PV_SERIF',['NotoSerifSC-VF.ttf','simsun.ttc']),
        'lyric':('PV_KAI',['LXGWWenKaiMono-Medium.ttf','simkai.ttf','simsun.ttc']),
        'sans':('PV_SANS',['msyh.ttc','NotoSansSC-VF.ttf']),
        'latin':('PV_LATIN',['georgia.ttf','times.ttf']),
        'italic':('PV_ITALIC',['georgiai.ttf','timesi.ttf'])}
    env,names=options[kind];override=os.environ.get(env)
    fpath=next((p for p in ([Path(override)] if override else [FONTS/n for n in names]) if p.is_file()),None)
    if not fpath:raise RuntimeError(f'Font missing: set {env} to a suitable local font file ({kind}).')
    f=ImageFont.truetype(str(fpath),size)
    if kind in ('title','serif'):
        try:
            axes=f.get_variation_axes();f.set_variation_by_axes([min(a['maximum'],max(a['minimum'],640 if kind=='title' else 530)) if a.get('name',b'').lower()==b'weight' else a['default'] for a in axes])
        except (OSError,ValueError):pass
    return f


def track(d,x,y,text,f,color,spacing=0):
    for ch in text:
        d.text((x,y),ch,font=f,anchor='ls',fill=color);x+=f.getlength(ch)+spacing
    return x


def common(sheet):
    im=sheet.copy();d=ImageDraw.Draw(im)
    # Hand-inked seal and its broken fibre marks.
    x,y=139,91;d.rounded_rectangle((x,y,x+53,y+72),3,fill=RED)
    pale=(249,231,201)
    d.rectangle((x+3,y+3,x+50,y+69),outline=pale,width=1)
    d.text((x+27,y+34),'此',font=font('serif',27),anchor='ms',fill=pale)
    d.text((x+27,y+62),'间',font=font('serif',27),anchor='ms',fill=pale)
    rng=Random(52)
    for _ in range(50):
        xx=x+rng.randint(1,52);yy=y+rng.randint(1,70);d.point((xx,yy),fill=(208,148,112))
    track(d,216,122,'PANTA.Q',font('latin',28),INK,3.1)
    track(d,218,153,'此间',font('serif',19),SOFT,3);d.line((278,146,298,146),fill=HAIR);track(d,313,153,'2022',font('latin',18),SOFT,2)
    d.line((141,934,179,934),fill=RED,width=2)
    track(d,194,943,'一江八景',font('serif',25),INK,4)
    track(d,142,976,'EIGHT VIEWS OF ONE RIVER',font('latin',13),SOFT,2.35)
    return im


def type_plate(base, idx, spec, meta):
    im=base.copy();d=ImageDraw.Draw(im); x=137
    numeral='一二三四五六七八'[idx]; roman=['I','II','III','IV','V','VI','VII','VIII'][idx]
    end=track(d,x+3,337,'第'+numeral+'景',font('serif',25),RED,4)
    d.line((end+16,329,end+67,329),fill=HAIR);d.text((end+84,336),'Plate '+roman,font=font('italic',22),anchor='ls',fill=SOFT)
    title=meta['name'];size=94
    while size>60 and font('title',size).getlength(title)+(len(title)-1)*2.4>717:size-=2
    track(d,x-3,463,title,font('title',size),INK,2.4)
    credits='   /   '.join(meta['artists']); d.text((x+4,523),credits,font=font('sans',26),anchor='ls',fill=SOFT)
    d.line((x+4,626,x+60,626),fill=RED,width=2)
    # A bilingual caption for the drawing, deliberately separate from the actual song title.
    zh=spec['motif'];en=spec['en']; f=font('serif',23);e=font('italic',22)
    total=f.getlength(zh)+5+55+e.getlength(en);cx=BX+D/2-total/2
    end=track(d,cx,1023,zh,f,SOFT,4);d.line((end+11,1015,end+37,1015),fill=HAIR)
    d.text((end+52,1022),en,font=e,anchor='ls',fill=SOFT)
    return im


def safe_lines(s):
    return s.lstrip('\ufeff').splitlines()


class TimedInk:
    def __init__(self,stem,dirpath,allow_yrc=True):
        self.entries=[]; yf=dirpath/(stem+'.yrc');lf=dirpath/(stem+'.lrc')
        # Credit headers in NetEase v1 are JSON records, not sung lyrics.
        if allow_yrc and yf.exists():
            for line in safe_lines(yf.read_text('utf-8')):
                m=re.match(r'^\[(\d+),(\d+)\](.*)',line)
                if not m:continue
                words=[(int(a)/1000,int(b)/1000,w) for a,b,w in re.findall(r'\((\d+),(\d+),-?\d+\)([^()]*)',m[3]) if w]
                if not words:continue
                s=''.join(w for _,_,w in words);start=int(m[1])/1000
                if s.strip():self.entries.append((start,max(a+b for a,b,_ in words),s,words))
        if not self.entries and lf.exists():
            raw=lf.read_text('utf-8');off=re.search(r'\[offset:\s*([+-]?\d+)\]',raw,re.I);delta=-int(off[1])/1000 if off else 0
            for line in safe_lines(raw):
                tags=re.findall(r'\[(\d{1,3}):(\d{1,2}(?:\.\d+)?)\]',line)
                if not tags:continue
                s=re.sub(r'^(?:\[[^\]]+\])+','',line).strip()
                if not s or re.match(r'^(作曲|作词|编曲|制作人|录音|混音|母带|出品)\s*[:：]',s):continue
                for mm,ss in tags:
                    start=int(mm)*60+float(ss)+delta;self.entries.append((start,start+8.0,s,None))
        self.entries.sort(key=lambda e:e[0]);self.times=[r[0] for r in self.entries]; self.cache={}

    def art(self,idx):
        if idx in self.cache:return self.cache[idx]
        text=self.entries[idx][2]; fs=44;f=font('lyric',fs)
        while fs>36 and f.getlength(text)>2*(CW-10):fs-=1;f=font('lyric',fs)
        rows=[];i=0
        while i<len(text):
            j=i+1
            while j<len(text) and f.getlength(text[i:j+1])<=CW-12:j+=1
            if j<len(text):
                stops=[k for k in range(i+5,j+1) if text[k-1] in '，、；。！？ ,; ']
                if stops:j=stops[-1]
            rows.append((i,j));i=j
        h=max(CH,22+len(rows)*57); mask=Image.new('L',(CW,h));d=ImageDraw.Draw(mask);coords=[]
        for n,(a,b) in enumerate(rows):
            d.text((0,53+n*57),text[a:b],font=f,anchor='ls',fill=255)
            coords.append([f.getlength(text[a:k]) for k in range(a,b+1)])
        self.cache[idx]=(mask,rows,coords);return self.cache[idx]

    def paint(self,im,src_t):
        i=bisect_right(self.times,src_t)-1
        if i<0:return
        start,end,text,words=self.entries[i];nxt=self.times[i+1] if i+1<len(self.times) else 1e10
        # Do not leave lines on screen during a long instrumental break.
        end=min(nxt,end+.42 if words else end)
        if src_t>=end:return
        mask,rows,lengths=self.art(i);alpha=min(1,max(0,(src_t-start)/.13),max(0,(end-src_t)/.15))
        m=mask if alpha>=.995 else mask.point(lambda a:round(a*alpha))
        x,y=140,655;rect=(x,y,x+m.width,y+m.height)
        if not words:
            im.paste(INK,rect,m);return
        im.paste((99,107,94),rect,m);n=0.
        for a,b,w in words:
            if src_t>=a+b:n+=len(w)
            elif src_t>=a:n+=len(w)*min(1,(src_t-a)/max(.001,b));break
            else:break
        for k,(a,b) in enumerate(rows):
            u=min(b-a,max(0.,n-a));j=floor(u);ls=lengths[k];px=ls[j] if j==b-a else ls[j]+(u-j)*(ls[j+1]-ls[j]);px=min(CW,max(0,round(px)))
            if px:
                top=k*57;sl=m.crop((0,top,px,top+57));im.paste((33,67,61),(x,y+top,x+px,y+top+57),sl)


class Plate:
    def __init__(self,idx,spec,meta,base,lyricdir):
        from engraving import Landscape
        self.paper=type_plate(base,idx,spec,meta);self.land=Landscape(idx,spec['palette']);self.ink=TimedInk(meta['stem'],lyricdir,meta['yrc']);self.start=spec['start']

    def frame(self,global_time,local_time):
        out=self.paper.copy();img=self.land.frame(global_time,draw_motif);out.paste(img,(BX,BY),disk_mask());self.ink.paint(out,self.start+local_time);return out
