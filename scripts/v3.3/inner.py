"""Lay out the finished page first. Each immutable glyph has exactly one musical birth time."""
from bisect import bisect_right
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import cv2
import moderngl as gl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent/'v2.2/full'))
from score import ROOT, W, H
from lettering import heading

FONT = ROOT/'local-assets/v3.3/lxgw/LXGWWenKai-Medium.ttf'
WIDTH, BOTTOM, FADE = 1030, 770, .84
CLOSE = '，。、！？；：）》」』】”’％'
OPEN = '《（「『【“‘'
TOKEN = re.compile(r'Sara Sissa|Panta\.Q(?:郭曲)?|《Homesick》|全新概念专辑|《此间》|谭维维|阎维文|邓蒲生|邓奶奶|石倚洁|戴欣梦露|龚爽|雷佳|余光中|山河|中学|——|[A-Za-z0-9]+|.', re.S)
BODY, MUTED, SEAL = (47,66,66), (75,91,91), (144,78,57)


@lru_cache(maxsize=32)
def font(px):
    return ImageFont.truetype(str(FONT), px)


@lru_cache(maxsize=1)
def book():
    copy = (HERE/'原文.md').read_text('utf8')
    sections = re.split(r'^## (.+?)\s*$', copy, flags=re.M)[1:]
    # Paragraph whitespace belongs to the source file; ordinary spaces inside names are significant.
    prose = {k: ''.join(line.strip() for line in body.splitlines()) for k, body in zip(sections[::2], sections[1::2])}
    ed = json.loads((HERE/'edition.json').read_text('utf8'))
    keys = [p['key'] for tr in ed['tracks'] for p in tr['pages']]
    if ed['albumId'] != 154710970 or len(keys) != 12 or len(set(keys)) != 12 or set(keys) != set(prose):
        raise ValueError('Page order/coverage has changed')
    return prose, ed['tracks']


def protected(score):
    mask = Image.new('L', (WIDTH, BOTTOM))
    mask.paste(heading().getchannel('A'), (118,72)); mask.paste(score.title.getchannel('A'), (118,203))
    return np.asarray(mask)


@lru_cache(maxsize=1)
def layout_lock():
    return json.loads((HERE/'layout.lock.json').read_text('utf8'))


def portions(text, events):
    start = 0; spans = []; times = []
    for idx,(t,suffix) in enumerate(events):
        if not suffix and idx != len(events)-1: raise ValueError('Early end-of-page marker')
        end = len(text) if suffix is None else text.index(suffix,start)+len(suffix)
        if end<=start or (times and t <= times[-1]+FADE): raise ValueError('Overlapping or empty prose cue')
        spans.append(text[start:end]); times.append(t); start=end
    if ''.join(spans)!=text or len(spans)>12: raise ValueError('Incomplete page')
    return tuple(times), spans


@dataclass
class Page:
    key: str
    text: str
    times: tuple
    end: float
    note: bool
    box: tuple
    rgba: np.ndarray
    groups: np.ndarray
    rows: list
    size: int

    def active(self,t): return self.times[0] <= t < self.end


def typeset(score, i, spec, duration, *, check_lock=True):
    key=spec['key']; text=book()[0][key]; times, chunks=portions(text,spec['events']); song=key.isdigit()
    end=duration if song else spec['end']
    if times[0]<20 or end>duration or end-times[-1]-FADE < (12 if song else 3):
        raise ValueError(f'Insufficient opening or dwell time: {key}')
    tokens=[(m.group(),j+1) for j,chunk in enumerate(chunks) for m in TOKEN.finditer(chunk)]
    # Reject invisible breaks inside Latin names or the paired em dash, including across a cue boundary.
    if [a for a,_ in tokens] != TOKEN.findall(text): raise ValueError(f'Split token: {key}')
    offsets={};at=0
    for n,(token,_) in enumerate(tokens):offsets[at]=n;at+=len(token)
    forced=set()
    for word in spec.get('newlines',[]):
        if text.count(word)!=1 or text.index(word) not in offsets:raise ValueError('Ambiguous editorial line break: '+word)
        forced.add(offsets[text.index(word)])
    guard=protected(score); title=score.title.getchannel('A').getbbox(); outer=118+title[2]+31
    right=(979,1017,982,990,964,949,958,981)[i]
    dense=len(text)>155; medium=len(text)>108
    # A long title keeps its entire original silhouette. Rows beside it nest around its actual ink;
    # below it, the paper opens back to the original left margin. No intermediate state is reflowed.
    def line_left(top,sz):
        if top<235: return max(outer,432 if top<144 else 0)
        strip=guard[max(0,top-17):min(BOTTOM,top+sz+18)]
        occupied=np.flatnonzero(strip.max(axis=0)>0)
        return max(118,int(occupied[-1])+35) if len(occupied) else 118
    choices = ([(48,58,86),(47,58,86),(46,57,84),(45,55,86),(44,55,84)] if dense else
               [(50,67,175),(50,65,151),(49,63,132),(48,61,117),(46,58,104)] if medium else
               [(51,71,209),(51,68,177),(50,65,148),(48,62,120)])
    result=None
    for size,step,top0 in choices:
        face=font(size); widths={s:face.getlength(s) for s,j in tokens}; pos=0; rows=[]
        for top in range(top0,BOTTOM-size,step):
            if pos==len(tokens):break
            x=line_left(top,size); stop=pos; width=0
            # In chapter 6 the far bank enters the middle-left margin below y=480.
            # Keep the entire last two lines on open water, not just the moving sail clear.
            edge=min(right,700) if i==5 and top+size>=485 else right
            while stop<len(tokens) and (stop==pos or stop not in forced) and width+widths[tokens[stop][0]]<=edge-x:
                width+=widths[tokens[stop][0]]; stop+=1
            if stop<len(tokens):
                while stop>pos and (tokens[stop][0][0] in CLOSE or tokens[stop-1][0][-1] in OPEN):stop-=1
            if stop==pos:break
            rows.append((x,top,pos,stop));pos=stop
        if pos==len(tokens):result=(size,face,rows,widths);break
    if result is None:raise ValueError(f'Cannot fit the whole page without touching the title/lyrics: {key}')
    size,face,rows,widths=result
    masks=[Image.new('L',(WIDTH,BOTTOM)) for _ in times]; draws=[ImageDraw.Draw(m) for m in masks]
    breaks=[]
    for x,top,lo,hi in rows:
        breaks.append((''.join(s for s,_ in tokens[lo:hi]),x,top))
        for word,j in tokens[lo:hi]:
            draws[j-1].text((x,top+size*.83),word,font=face,anchor='ls',fill=255);x+=widths[word]
    if ''.join(row[0] for row in breaks)!=text:raise ValueError('Typesetter lost copy')
    stops=[];idx=0
    for line,x,y in breaks:idx+=len(line);stops.append([idx,x,y])
    if check_lock and layout_lock()[key]!={'sha256':sha256(text.encode()).hexdigest(),'px':size,'rows':stops}:
        raise ValueError(f'Text or final line geometry differs from the approved page: {key}')
    # A quiet folio, not a second karaoke line: one clay-coloured stroke and a small letterpress heading.
    top=rows[0][1]; hy=top-17
    occupied=np.flatnonzero(guard[max(0,hy-29):hy+9].max(axis=0)>0)
    hx=max(rows[0][0],int(occupied[-1])+32 if len(occupied) else 0)
    header=Image.new('RGBA',(WIDTH,BOTTOM));d=ImageDraw.Draw(header)
    d.line((hx,hy-8,hx+24,hy-8),fill=(*SEAL,240),width=2)
    label='曲目手记' if song else ('专辑卷首' if key.startswith('卷首') else '专辑卷末')
    x=hx+36;d.text((x,hy),label,font=font(25),anchor='ls',fill=(*MUTED,255));x+=font(25).getlength(label)+15
    detail=(key+' / 08') if song else (key.split('·')[1]+'   /   网易云音乐《此间》 · 2022')
    d.text((x,hy-1),detail,font=font(21),anchor='ls',fill=(*SEAL,247))
    rgba=np.array(header); groups=np.zeros((BOTTOM,WIDTH),'uint8'); groups[rgba[:,:,3]>0]=1
    for j,m in enumerate(masks,1):
        a=np.asarray(m); loc=a>0
        if not loc.any():raise ValueError('Empty glyph group')
        if np.any(loc & (groups!=0)):raise ValueError('Overlapping text/cues: '+key)
        rgba[loc,:3]=BODY;rgba[loc,3]=a[loc];groups[loc]=j
    nearby=cv2.dilate((guard>0).astype('uint8'),np.ones((17,17),'uint8'))
    if np.any((rgba[:,:,3]>0)&(nearby!=0)):raise ValueError(f'Overprinted original lettering: {key}')
    y,x=np.nonzero(rgba[:,:,3]);l,r=x.min(),x.max()+1;u,b=y.min(),y.max()+1
    return Page(key,text,times,end,song,(int(l),int(u),int(r-l),int(b-u)),
                np.ascontiguousarray(rgba[u:b,l:r]),np.ascontiguousarray(groups[u:b,l:r]),breaks,size)


def pages_for(i, meta, score, duration):
    track=book()[1][i]
    if track['id']!=meta['id']:raise ValueError('Track order mismatch')
    pages=[typeset(score,i,p,duration) for p in track['pages']]
    if pages[-1].key!=f'{i+1:02}' or any(a.end>b.times[0] for a,b in zip(pages,pages[1:])):raise ValueError('Page turn order')
    for page in pages:
        if score.visible(page.times[0]*1000) is not None:raise ValueError(f'First ink must land in a lyric gap: {page.key}')
    return pages


VERT='''#version 330
uniform vec4 rect;
void main(){vec2 p=vec2(gl_VertexID&1,gl_VertexID>>1);gl_Position=vec4((rect.xy+p*rect.zw)/vec2(960,540)-1.,0.,1.);}'''
FRAG='''#version 330
uniform sampler2D ink;uniform usampler2D groups;uniform vec4 rect;
uniform float birth[12],clockSec,gain;out vec4 dst;
void main(){ivec2 q=ivec2(gl_FragCoord.xy-rect.xy);vec4 c=texelFetch(ink,q,0);uint g=texelFetch(groups,q,0).r;
float t=birth[int(max(g,1u))-1];dst=vec4(c.rgb,c.a*gain*smoothstep(t,t+0.84,clockSec));}'''


class Margin:
    def __init__(self,ctx,i,meta,score,duration):
        self.ctx=ctx; self.pages=pages_for(i,meta,score,duration);self.tex=[];self.bound=-1
        self.p=ctx.program(vertex_shader=VERT,fragment_shader=FRAG);self.mesh=ctx.vertex_array(self.p,[])
        self.p['ink'].value=12;self.p['groups'].value=13
        for pg in self.pages:
            size=pg.box[2:]; a=ctx.texture(size,4,pg.rgba.tobytes(),alignment=1)
            b=ctx.texture(size,1,pg.groups.tobytes(),dtype='u1',alignment=1)
            for tex in (a,b):tex.filter=(gl.NEAREST,gl.NEAREST)
            self.tex.append((a,b))
        self.starts=[p.times[0] for p in self.pages]

    def draw(self,t,strength):
        k=bisect_right(self.starts,t)-1
        if k<0:return
        pg=self.pages[k]
        if t>=pg.end:return
        if self.bound!=k:
            self.tex[k][0].use(12);self.tex[k][1].use(13);self.p['rect'].value=pg.box
            self.p['birth'].value=tuple(pg.times)+(1e6,)*(12-len(pg.times));self.bound=k
        u=min(1.,max(0.,(pg.end-t)/.65));self.p['gain'].value=strength*(1. if pg.note else u*u*(3.-2.*u))
        self.p['clockSec'].value=t;self.ctx.enable(gl.BLEND)
        self.ctx.blend_func=(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);self.mesh.render(gl.TRIANGLE_STRIP,vertices=4);self.ctx.disable(gl.BLEND)

    def close(self):
        for pair in self.tex:
            for t in pair:t.release()
        self.mesh.release();self.p.release()


if __name__=='__main__':
    # For intentional editorial changes; prints the proposed geometry, never overwrites a lock.
    import argparse
    from score import FullFlow,sources
    parser=argparse.ArgumentParser(description='Print the candidate layout lock for review');parser.add_argument('--print-layout-lock',action='store_true',required=True);parser.parse_args()
    result={};ms,views,_=sources()
    for i,(m,v) in enumerate(zip(ms,views)):
        s=FullFlow(i,m,v,m['duration'])
        for spec in book()[1][i]['pages']:
            p=typeset(s,i,spec,m['duration'],check_lock=False);idx=0;rows=[]
            for line,x,y in p.rows:idx+=len(line);rows.append([idx,x,y])
            result[p.key]={'sha256':sha256(p.text.encode()).hexdigest(),'px':p.size,'rows':rows}
    print('{\n'+',\n'.join('  '+json.dumps(k,ensure_ascii=False)+':'+json.dumps(v,separators=(',',':')) for k,v in result.items())+'\n}')
