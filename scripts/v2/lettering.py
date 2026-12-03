"""Vertical brush titles, horizontal voice. The two don't compete for the same space."""
from bisect import bisect_right
from functools import lru_cache
from math import floor
from pathlib import Path
from random import Random
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from letterpress import font,TimedInk

ROOT=Path(__file__).resolve().parents[2];INK=(31,47,50);SECOND=(73,88,89);CINNABAR=(143,66,44)


@lru_cache(maxsize=22)
def brush(size):return ImageFont.truetype(str(ROOT/'local-assets/v2/mashanzheng/MaShanZheng-Regular.ttf'),size)


def tracked(d,xy,s,f,color,gap=1.5):
    x,y=xy
    for ch in s:d.text((x,y),ch,font=f,fill=color,anchor='ls');x+=f.getlength(ch)+gap
    return x


@lru_cache(maxsize=1)
def heading():
    # The only persistent album identifier. No plate frame, border or decorative HUD.
    im=Image.new('RGBA',(350,84));d=ImageDraw.Draw(im)
    d.text((0,48),'此间',font=brush(49),anchor='ls',fill=(*INK,225))
    d.line((115,32,139,32),fill=(81,99,101,135),width=1)
    tracked(d,(157,37),'PANTA.Q',font('latin',17),(*SECOND,240),2.5)
    return im


def stamp(idx):
    im=Image.new('RGBA',(34,35));d=ImageDraw.Draw(im);r=Random(811)
    for i,edge in [(0,240),(2,155)]:d.rounded_rectangle((2+i,2+i,31-i,32-i),radius=2,outline=(*CINNABAR,edge),width=1+(i==0))
    d.text((17,25),'一二三四五六七八'[idx],font=brush(23),anchor='ms',fill=(*CINNABAR,230))
    for _ in range(25):d.point((r.randrange(2,31),r.randrange(2,33)),fill=(151,76,54,r.randrange(0,155)))
    return im


def opacity(im,a):
    if a>=.999:return im
    out=im.copy();out.putalpha(im.getchannel('A').point(lambda x:round(x*max(0,min(1,a)))));return out


def paste(im,layer,xy,a=1):
    if a<.006:return
    la=opacity(layer,a);im.paste(la,xy,la)


class Setting:
    lyric_size=43
    def __init__(self,i,meta,art,cut,lyricdir):
        self.idx=i;self.start=cut['start'];self.ink=TimedInk(meta['stem'],lyricdir,meta['yrc']);self.lines={}
        cols=art['cols'];self.title=Image.new('RGBA',(405,531));d=ImageDraw.Draw(self.title)
        n=len(cols);mx=max(map(len,cols));size=83 if mx>=6 else (91 if n>1 else 109 if mx<=3 else 95);adv=size*(.94 if mx>=5 else .99)
        x0=53+(n-1)*85
        for k,col in enumerate(cols):
            cx=x0-k*85;top=5+k*(42 if n==3 else 34)
            for j,ch in enumerate(col):
                xx=cx+[0,2,-2,1,-1,1][j%6];yy=top+j*adv+size*.53
                d.text((xx,yy),ch,font=brush(size),fill=(*INK,251),anchor='mm')
            if n==3 and k<2:d.ellipse((cx+10,top+len(col)*adv+3,cx+14,top+len(col)*adv+7),fill=(*CINNABAR,230))
        # Stamp nestles in the empty column instead of intruding into the lyrics.
        sx=round(x0+size*.53+9);self.title.alpha_composite(stamp(i),(sx,12))
        self.footer=Image.new('RGBA',(940,48));f=ImageDraw.Draw(self.footer)
        end=tracked(f,(0,30),f'{i+1:02d} / 08',font('latin',19),(*SECOND,255),1.2);f.line((end+18,23,end+51,23),fill=(104,116,111,180));
        f.text((end+68,31),'   /   '.join(meta['artists']),font=font('sans',22),anchor='ls',fill=(*SECOND,255))

    def line_art(self,i):
        if i in self.lines:return self.lines[i]
        s=self.ink.entries[i][2];width=862;size=self.lyric_size;f=font('serif',size)
        while size>35 and f.getlength(s)>width*1.7:size-=1;f=font('serif',size)
        rows=[];start=0
        while start<len(s):
            end=start+1
            while end<len(s) and f.getlength(s[start:end+1])+(end-start)*1.4<width:end+=1
            if end<len(s):
                pts=[j for j in range(start+5,end+1) if s[j-1] in '，、；。！？ ,; ']
                if pts:end=pts[-1]
            rows.append((start,end));start=end
        mask=Image.new('L',(width,61*len(rows)+4));dr=ImageDraw.Draw(mask);ranges=[]
        for n,(a,b) in enumerate(rows):
            pos=3.;p=[pos]
            for ch in s[a:b]:dr.text((pos,46+n*61),ch,font=f,anchor='ls',fill=255);pos+=f.getlength(ch)+1.4;p.append(pos)
            ranges.append(p)
        self.lines[i]=(mask,rows,ranges);return self.lines[i]

    def letters(self,im,local,gain=1):
        if gain<.004:return
        paste(im,self.title,(118,203),gain);paste(im,self.footer,(119,960),gain)
        t=self.start+local;i=bisect_right(self.ink.times,t)-1
        if i<0:return
        begin,end,txt,words=self.ink.entries[i];nxt=self.ink.times[i+1] if i+1<len(self.ink.times) else 1e10
        end=min(nxt,end+.56 if words else end);a=np.clip(min((t-begin)/.12,(end-t)/.18),0,1)*gain
        if a<.008:return
        mask,rows,ranges=self.line_art(i);m=mask if a>=.998 else mask.point(lambda v:round(v*a));x=118;y=786 if len(rows)>1 else 813
        im.paste((87,101,104) if words else INK,(x,y,x+m.width,y+m.height),m)
        if not words:return
        value=0.
        for w0,d,w in words:
            if t>=w0+d:value+=len(w)
            elif t>=w0:value+=len(w)*np.clip((t-w0)/max(.001,d),0,1);break
            else:break
        for k,(lo,hi) in enumerate(rows):
            u=np.clip(value-lo,0,hi-lo);j=floor(u);xs=ranges[k];ix=round(xs[j] if j==hi-lo else xs[j]+(u-j)*(xs[j+1]-xs[j]));ix=min(m.width,max(0,ix))
            if ix:
                top=k*61;crop=m.crop((0,top,ix,top+61));im.paste(INK,(x,y+top,x+ix,y+top+61),crop)


def album_mark(im):paste(im,heading(),(118,72))
