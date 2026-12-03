"""Fast offline regression checks for the sample's timing and physical motion constraints."""
import unittest
import numpy as np
from preview import InkFilm,cover
from voice import Span,Line,get_lines
from afloat import PERIOD,PHI,PLANT,cruise,pole
from flight import gait


class Invariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cover.cv.setNumThreads(2);cls.film=InkFilm()

    def test_current_word_not_future_breath_or_previous(self):
        a=Span(100,240,0,2);b=Span(360,800,2,3);line=Line(0,(a,b))
        self.assertEqual(line.state(99),(0,None,0.));self.assertEqual(line.state(100),(0,a,0.))
        self.assertEqual(line.state(170),(0,a,.5));self.assertEqual(line.state(240),(2,None,0.))
        self.assertEqual(line.state(359),(2,None,0.));self.assertEqual(line.state(360),(2,b,0.))
        self.assertEqual(line.state(800),(3,None,0.))

    def test_all_chapters_have_character_changes_and_rests(self):
        for s in self.film.types:
            frames=[s.snapshot(t/self.film.fps) for t in range(round(self.film.fps*self.film.dt))]
            active={(v[2].start,v[2].lo) for v in frames if v and v[2]}
            self.assertGreater(len(active),5);self.assertTrue(any(v is None or v[2] is None for v in frames))
        s=self.film.types[1];meta=self.film.meta[1]
        with self.assertRaisesRegex(ValueError,'No verified sample timing'):
            get_lines(s.ink,meta,cover.ROOT/'lyric',s.start+1,self.film.dt)

    def test_fixed_shore_in_paint_coordinates(self):
        for idx in (2,3):
            p=self.film.plate(idx);x,y=round(p.x),round(p.y)
            ref=np.asarray(p.world(0)); rect=np.s_[y-75:y+10,x-118:x+120]
            for t in (1.1,2.85,4.6,7.2,9.45):
                changed=np.any(ref!=np.asarray(p.world(t)),axis=2)
                if idx==3:changed[y-24:y-9,x-1:x+10]=False  # only the window may breathe
                self.assertFalse(np.any(changed[rect]),f'Architecture slipped in chapter {idx+1}')
            # The attached scenery *does* move on screen with the shared camera.
            early=np.asarray(p.frame(.8,10))[rect];late=np.asarray(p.frame(8.8,10))[rect]
            self.assertGreater(np.abs(early.astype(int)-late).mean(),1.)

    def test_pole_plant_vs_hull_and_no_reverse_slide(self):
        t=np.arange(-.35,10.38,1/24)
        self.assertTrue(np.all(np.diff([cruise(a,False) for a in t])>0))
        self.assertTrue(np.all(np.diff([cruise(a,True) for a in t])<0))
        for n in (0,1,2):
            times=[(n+u-PHI)*PERIOD for u in np.linspace(.02,PLANT-.005,22)]
            planted=np.array([pole(t,800,700,1.11)[:2] for t in times]);self.assertLess(np.ptp(planted,axis=0).max(),1.e-8)
            self.assertGreater(cruise(times[-1],False)-cruise(times[0],False),15)
            recovery=pole((n+(1+PLANT)/2-PHI)*PERIOD,800,700,1.11);self.assertLess(recovery[1],planted[0,1]-15)

    def test_independent_flight_and_glides(self):
        for j in range(4):
            a=np.array([gait(t,j) for t in np.arange(0,10,1/24)])
            self.assertGreater(sum(a[:,0]==0),25)
            stroke=a[:,0]*np.sin(a[:,1]);self.assertGreater(stroke.max(),.95);self.assertLess(stroke.min(),-.95)
        self.assertNotEqual(gait(4,0),gait(4,1))


if __name__=='__main__':unittest.main(verbosity=2)
