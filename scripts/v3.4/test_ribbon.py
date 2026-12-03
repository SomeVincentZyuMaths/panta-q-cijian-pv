"""Fast preflight: chapter boundaries, subpixel movement, and actual mixed-script credit glyphs."""
import math
import unittest

import numpy as np
from PIL import Image, ImageDraw

from ribbon import COLORS, FACE_PX, PAPER, Ruler, font, signature, wenkai
from score import FPS, SR, W, clocks


class RibbonTests(unittest.TestCase):
    def setUp(self):
        # Deliberately unequal durations and unaligned sample/frame boundaries.
        self.plan=clocks([s*SR+j*79 for j,s in enumerate((211,287,226,267,239,284,198,205))]); self.r=Ruler(self.plan)

    def test_sample_clock_through_all_cuts(self):
        tips=[]
        for i,c in enumerate(self.plan):
            for n in range(c['frame'],c['frame']+c['frames']):
                t=(n*(SR//FPS)-c['start'])/SR; tips.append(self.r.front(i,t))
        self.assertEqual((tips[0],tips[-1]),(0,W)); step=np.diff(tips)
        self.assertGreaterEqual(step.min(),0); self.assertLess(step.max(),.09)
        ideal=np.arange(len(tips))*W*(SR//FPS)/self.r.total
        self.assertLess(np.max(np.abs(ideal-tips)),.51); self.assertGreater(len(set(np.diff(self.r.edges))),5)

    def test_each_pigment_and_permanent_seams(self):
        self.assertEqual(len(set(COLORS)),8)
        for i,(a,b) in enumerate(zip(self.r.edges,self.r.edges[1:])):
            wash,ink=self.r.rows[:,(a+b)//2]; self.assertTupleEqual(tuple(ink),COLORS[i]); self.assertFalse(np.array_equal(wash,ink)); self.assertFalse(np.array_equal(wash,PAPER))
        for edge in self.r.edges[1:-1]: self.assertTrue((self.r.rows[:,edge-1:edge+1]==PAPER).all())
        with self.assertRaises(ValueError): Ruler(self.plan[:7])
        broken=[*self.plan]; broken[4]=dict(broken[4],start=5)
        with self.assertRaises(ValueError): Ruler(broken)

    def test_artist_names_are_whole_proportional_wenkai_runs(self):
        names=['Panta.Q 郭曲','龚爽','LUlu戴星露']; actual=np.array(signature(3,names).getchannel('A'))
        face=wenkai(FACE_PX); prefix=font('latin',18)
        x=68+sum(prefix.getlength(ch)+1.1 for ch in '04 / 08')
        # Draw the complete expected strings independently. This also tests the period, the space,
        # the LUlu capitalization, and the tight Latin/Han join without an inserted gap.
        for name in names:
            want=Image.new('L',(1100,54)); ImageDraw.Draw(want).text((x,33),name,anchor='ls',font=face,fill=255)
            lo=math.floor(x)-1; hi=math.ceil(x+face.getlength(name))+2
            np.testing.assert_array_equal(actual[:,lo:hi],np.asarray(want)[:,lo:hi]); x+=face.getlength(name)+34
        self.assertNotEqual(face.getlength('iiii'),face.getlength('WWWW'))
        with self.assertRaises(ValueError): signature(0,['很长的署名'*18])


if __name__=='__main__': unittest.main()
