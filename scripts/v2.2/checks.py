"""Fast, offline regressions; --encoded additionally samples glyphs from the published H.264."""
import sys
import unittest
import numpy as np
from PIL import Image
from preview import FolioFilm,cover
from flow import ink,Piece,strokes,pen_at
from voice import Span,Line
from marks import ease
from folio_review import audit,handoff
from banks import HOMES,windows


class FolioChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cover.cv.setNumThreads(2);cls.f=FolioFilm()

    def test_attack_hold_release_no_lead_even_for_a_sixty_ms_note(self):
        x=np.linspace(0,1,25)
        for length in (60,160,390,3070):
            start=1000;end=1000+length
            for t in (start-80,start-1,start):self.assertFalse(np.any(ink(start,end,t,x)))
            self.assertGreater(ink(start,end,end-1,x)[1].min(),.90)
            wet=ink(start,end,start+min(length*.42,85),x)[1];self.assertGreater(wet[0],wet[-1])
            self.assertTrue(np.all(ink(start,end,end+225,x)[1]==0))

    def test_long_rest_picks_up_pen_and_wrap_never_draws_a_return_stroke(self):
        line=Line(0,(Span(0,180,0,1),Span(184,271,1,2),Span(580,950,2,4)))
        runs=strokes(line,[(0,3),(3,4)],[[3,54,105,156],[3,54]])
        self.assertEqual([k for k,_ in runs],[0,0,1]);self.assertIsNone(pen_at(runs[0][1],500))
        tail=runs[-1][1][0];self.assertEqual((tail.start,tail.end,tail.left),(765.,950.,3))
        self.assertIsNone(pen_at(runs[-1][1],764.99))

    def test_paths_remain_continuous_through_fast_notes(self):
        run=(Piece(100,450,3,52),Piece(450,510,52,101),Piece(510,870,101,150));xs=[]
        for t in np.arange(101,975,.75):
            left,right,alpha=pen_at(run,t);self.assertTrue(0<alpha<=1 and left<=right<=150);xs.append((left,right))
        self.assertLess(np.abs(np.diff(xs,axis=0)).max(),1.1)

    def test_visible_ink_and_pen_are_seekable_and_causal(self):
        f=self.f;s=f.types[1]
        def at(n):
            im=Image.new('RGB',(1920,1080),(227,230,225));s.letters(im,n/f.fps-f.dt);return im
        self.assertEqual(handoff(f,at),handoff(f,at));self.assertIsNone(s.visible(48100))

    def test_bridge_stays_on_its_bank_and_windows_are_anchored(self):
        f=self.f;p=f.plate(2);roi=(1150,738,1323,804)
        for t in [1.5,5.25,8.4]:
            expected=Image.blend(p.ground,p.lit,ease((t-.24)/(f.dt-.9)));self.assertEqual(p.world(t,f.dt).crop(roi).tobytes(),expected.crop(roi).tobytes())
        p=f.plate(3);roof=(1310,740,1355,755);quad=windows(*HOMES[5])[0];xy=(round(sum(a for a,_ in quad)/4),round(sum(b for _,b in quad)/4))
        for t,on in [(1.5,False),(8.6,True)]:
            expected=Image.blend(p.ground,p.lit,ease((t-.24)/(f.dt-.9)));im=p.world(t,f.dt)
            self.assertEqual(im.crop(roof).tobytes(),expected.crop(roof).tobytes());self.assertEqual(im.getpixel(xy)[0]-expected.getpixel(xy)[0]>40,on)

    def test_eight_distinct_sheets_and_local_light(self):
        f=self.f;small=[]
        for i in range(8):
            p=f.plate(i);base=np.asarray(p.ground.resize((96,54)),dtype=float);alt=np.asarray(p.lit.resize((96,54)),dtype=float)
            self.assertEqual(np.max(np.abs(base[:,:25]-alt[:,:25])),0);self.assertGreater(np.max(np.abs(base[:,48:]-alt[:,48:])),10)
            small.append(base[:,44:])
        self.assertGreater(min(np.abs(a-b).mean() for j,a in enumerate(small) for b in small[:j]),9)


if __name__=='__main__':
    if sys.argv[1:]==['--encoded']:
        cover.cv.setNumThreads(2);f=FolioFilm();audit(f,cover.ROOT/'output/v2.2'/f'此间·云起时-v2.2-{f.dt*f.n:g}秒样片.mp4')
    else:unittest.main()
