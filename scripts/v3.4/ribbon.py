"""Two changes to the v3.3 painting: a sample-clock top edge and a single-face byline."""
from functools import partial
import json
from pathlib import Path
import sys

import moderngl as gl
import numpy as np
from PIL import Image, ImageColor, ImageDraw

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / 'v3.3'))
from inner import Margin, font as wenkai
from lettering import font, tracked
from score import FPS, H, SR, W, FullFlow
from voice import SIGNATURE

HEIGHT = 8  # Topmost 1080p rows; the last row softens the edge against the native painting.
PAPER = (234, 233, 219)
PIGMENTS = json.loads((HERE / 'pigments.json').read_text('utf8'))
COLORS = tuple(ImageColor.getrgb(p['hex']) for p in PIGMENTS)
FACE_PX = 31
KITE_FRAME = (16*60+48)*FPS


def signature(i, names):
    """Typeset *each whole name* in the pinned proportional WenKai, with its own kerning/spaces."""
    im = Image.new('RGBA', (1100, 54)); d = ImageDraw.Draw(im)
    end = tracked(d, (0, 31), f'{i+1:02d} / 08', font('latin', 18), (71, 90, 90, 255), 1.1)
    d.line((end+19, 25, end+51, 25), fill=(111, 125, 117, 190), width=1)
    x = end+68; face = wenkai(FACE_PX)
    for j, name in enumerate(names):
        if j:
            cx = x+16
            d.polygon([(cx,22),(cx+2,24),(cx,26),(cx-2,24)], fill=(153,81,55,235)); x += 34
        box = d.textbbox((x,33), name, font=face, anchor='ls')
        if not name or box[0] < 0 or box[1] < 0 or box[2] > im.width-4 or box[3] > im.height:
            raise ValueError(f'Artist credit clips: {name!r} at {box}')
        d.text((x,33), name, font=face, anchor='ls', fill=(*SIGNATURE,255))
        x += face.getlength(name)
    return im


Score34 = partial(FullFlow, credit_builder=signature)


class Ruler:
    def __init__(self, plan, fps=FPS):
        self.fps = fps
        if len(plan) != len(COLORS) or len(set(COLORS)) != 8:
            raise ValueError('Expected eight different pigments')
        self.plan = plan; self.total = sum(c['samples'] for c in plan)
        sample = 0
        for c in plan:
            if c['start'] != sample or c['samples'] <= 0: raise ValueError('Non-contiguous chapter clock')
            sample += c['samples']
        self.edges = tuple((W*c['start'] + self.total//2)//self.total for c in plan) + (W,)
        if min(b-a for a,b in zip(self.edges,self.edges[1:])) < 6: raise ValueError('Segment too narrow')
        self.rows = np.empty((2, W, 3), dtype=np.uint8)
        for a,b,ink in zip(self.edges,self.edges[1:],COLORS):
            self.rows[0,a:b] = np.rint(.77*np.array(PAPER)+.23*np.array(ink))  # future: a wash of its ink
            self.rows[1,a:b] = ink
        for edge in self.edges[1:-1]: self.rows[:,edge-1:edge+1] = PAPER  # paper seams never blink on a cut

    def front(self, i, seconds):
        c = self.plan[i]; played = seconds*SR
        if i == len(self.plan)-1 and round((c['start']+played)*self.fps/SR) >= c['frame']+c['frames']-1:
            return float(W)  # the last presented frame must already be complete
        a,b = self.edges[i:i+2]
        return a+(b-a)*min(1., max(0., played/c['samples']))


VERT = '''#version 330
uniform float extent;
void main() {vec2 p=vec2(gl_VertexID&1,gl_VertexID>>1); gl_Position=vec4(2.*p.x-1.,2.*p.y*extent-1.,0.,1.);}'''
FRAG = '''#version 330
uniform sampler2D pigments;
uniform float front, softRow;
out vec4 dst;
void main() {int x=int(gl_FragCoord.x); vec3 wash=texelFetch(pigments,ivec2(x,0),0).rgb;
 vec3 ink=texelFetch(pigments,ivec2(x,1),0).rgb;
 dst=vec4(mix(wash,ink,clamp(front-float(x),0.,1.)), gl_FragCoord.y<softRow?1.:0.56);}'''


class EdgeAndNotes:
    def __init__(self, ruler, ctx, i, meta, score, duration):
        if PIGMENTS[i]['id'] != meta['id']: raise ValueError('Pigment/track order mismatch')
        self.ctx, self.i, self.ruler = ctx, i, ruler
        self.notes = Margin(ctx, i, meta, score, duration)
        self.prog = ctx.program(vertex_shader=VERT, fragment_shader=FRAG)
        self.mesh = ctx.vertex_array(self.prog, [])
        self.lut = ctx.texture((W,2), 3, ruler.rows.tobytes(), alignment=1)
        self.lut.filter = (gl.NEAREST, gl.NEAREST); self.lut.use(14)
        self.prog['pigments'].value = 14; self.prog['extent'].value = HEIGHT/H
        self.prog['softRow'].value = HEIGHT-1.

    def draw(self, t, strength):
        self.notes.draw(t, strength)
        # Unlike a chapter's ink/title, the album clock never fades back to paper at a cut.
        self.prog['front'].value = self.ruler.front(self.i, t)
        self.ctx.enable(gl.BLEND); self.ctx.blend_func = (gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA)
        self.mesh.render(gl.TRIANGLE_STRIP, vertices=4); self.ctx.disable(gl.BLEND)

    def close(self):
        self.mesh.release(); self.prog.release(); self.lut.release(); self.notes.close()


def bind_layers(plan): return partial(EdgeAndNotes, Ruler(plan))
