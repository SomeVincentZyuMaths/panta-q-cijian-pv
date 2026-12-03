"""Causal, seekable lyric animation. Source word clocks remain exactly those of 2.1."""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image
from lettering import paste
from voice import Singing, SUNG, WAIT, X

FRESH=np.array([164,66,43],dtype='float32')
DRY=np.array(SUNG,dtype='float32'); PALE=np.array(WAIT,dtype='float32')
PEN=(160,77,55)


def curve(z):
    z=np.clip(z,0.,1.);return z*z*(3.-2.*z)


def unit(z):
    z=max(0.,min(1.,z));return z*z*(3.-2.*z)


def ink(start,end,t,x):
    """x is normalized position within the sourced word, not estimated syllable time."""
    length=end-start; wick=min(46.,.15*length)
    age=t-start-wick*x
    attack=min(162.,max(86.,.23*length+58.),max(28.,length*.68)); release=min(198.,max(115.,length*.17+102.))
    enter=curve(age/attack);leave=curve((t-end-(.3*wick*x))/release)
    return enter,enter*(1.-leave)


@dataclass(frozen=True)
class Piece:
    start:float
    end:float
    left:float
    right:float


def strokes(line,rows,positions):
    """A physical pen may bridge adjacent words, never a long rest or a row break."""
    result=[]
    for k,(lo,hi) in enumerate(rows):
        run=[]
        for w in line.words:
            a,b=max(lo,w.lo),min(hi,w.hi)
            if a>=b:continue
            x=positions[k];dur=w.end-w.start
            p=Piece(w.start+dur*(a-w.lo)/(w.hi-w.lo),w.start+dur*(b-w.lo)/(w.hi-w.lo),x[a-lo],x[b-lo])
            if run and p.start-run[-1].end>=170:
                result.append((k,tuple(run)));run=[]
            run.append(p)
        if run:result.append((k,tuple(run)))
    return result


def pen_at(run,t):
    first,last=run[0],run[-1];gain=unit((t-first.start)/116.)*(1.-unit((t-last.end)/186.))
    if gain<=0:return None
    origin=first.left+3.;left=right=last_l=last_r=origin
    for p in run:
        if t<=p.start:break
        w=p.right-p.left; l0=p.left+min(3.,w*.12);r0=p.left+w*.52
        l1=p.left+w*.22;r1=p.right-min(3.,w*.12);age=t-p.start;dur=p.end-p.start
        # Two continuous paths. The nib leads and a softer tail follows; fast notes
        # can overlap in time without discontinuity, a reset, or state from the last frame.
        right+=(r0-last_r)*unit(age/min(158.,max(108.,dur*.19+81.)))+(r1-r0)*unit(age/max(109.,dur))
        left+=(l0-last_l)*unit(age/min(205.,max(132.,dur*.24+103.)))+(l1-l0)*unit(age/max(125.,dur))
        last_l,last_r=l1,r1
    left+=(right-left)*.59*unit((t-last.end)/202.)
    return left,max(left,right),gain


def paint_pen(im,x,y,s,gain):
    l,r,a=s;size=r-l
    if size<.10 or a*gain<.002:return
    low=int(np.floor(l))-2;high=int(np.ceil(r))+2
    xx=np.arange(low,high,dtype='float32')+.5;u=np.clip((xx-l)/size,0.,1.)
    cap=curve((xx-l+1.)/2.1)*curve((r-xx+1.)/2.7)
    # Subpixel analytic coverage: a tapered two-pixel bristle, no integer line endpoint hops.
    arc=.36*np.sin(np.pi*u)-.12*u;radius=.39+.73*np.sin(np.pi*u).clip(0,1)**.68
    dy=np.arange(-3,4,dtype='float32')[:,None]-.15
    mask=np.clip(radius+.5-np.abs(dy-arc),0,1)*cap*(199*a*gain)
    im.paste(PEN,(x+low,y-3),Image.fromarray(np.uint8(np.rint(mask))))


class Flow(Singing):
    def visible(self,t):
        k=bisect_right(self.show,t)-1
        if k<0:return None
        line=self.timeline[k];end=line.words[-1].end+395.
        if k+1<len(self.show):end=min(end,self.show[k+1]);
        if t>=end:return None
        # A page change lifts the old ink in place; the pen never races back across the page.
        attack=min(130.,max(83.,line.words[0].start-self.show[k]));release=min(182.,max(93.,end-line.words[-1].end))
        return line,unit((t-self.show[k])/attack)*unit((end-t)/release)

    @lru_cache(maxsize=128)
    def layout(self,line):
        mask,rows,xs=self.line_art(line.index);parts=[]
        for k,(a,b) in enumerate(rows):
            row=[];pos=xs[k]
            for w in line.words:
                lo,hi=max(w.lo,a),min(w.hi,b)
                if lo>=hi:continue
                xl=pos[lo-a];xr=pos[hi-a];left=max(0,round(xl));right=min(mask.width,round(xr));
                frac=(lo-w.lo+(hi-lo)*np.clip((np.arange(left,right,dtype='float32')+.5-xl)/(xr-xl),0.,1.))/(w.hi-w.lo)
                row.append((w,left,right,frac))
            width=min(mask.width,max(1,int(np.ceil(pos[-1]))+3));part=mask.crop((0,k*61,width,k*61+61))
            parts.append((part,width,row))
        return parts,strokes(line,rows,xs),785 if len(rows)>1 else 809

    def letters(self,im,local,gain=1):
        if gain<.004:return
        paste(im,self.title,(118,203),gain);paste(im,self.footer,(119,958),gain)
        t=(self.start+local)*1000;seen=self.visible(t)
        if not seen:return
        line,alpha=seen;alpha*=gain
        if alpha<.002:return
        parts,runs,y=self.layout(line)
        for k,(mask,width,row) in enumerate(parts):
            rgb=np.empty((width,3),dtype='float32');rgb[:]=PALE
            for w,left,right,frac in row:
                if t<=w.start:continue
                if t>=w.end+230.:rgb[left:right]=DRY;continue
                dw,wet=ink(w.start,w.end,t,frac);base=PALE+(DRY-PALE)*dw[:,None]
                rgb[left:right]=base+(FRESH-base)*wet[:,None]
            layer=Image.fromarray(np.rint(rgb)[None,:,:].astype('uint8')).resize(mask.size,Image.Resampling.NEAREST)
            m=mask if alpha>=.999 else mask.point(lambda v:round(v*alpha));im.paste(layer,(X,y+61*k),m)
        for k,run in runs:
            pen=pen_at(run,t)
            if pen:paint_pen(im,X,y+61*k+56,pen,alpha)
