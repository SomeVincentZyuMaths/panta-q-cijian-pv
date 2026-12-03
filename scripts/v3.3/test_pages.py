"""Offline non-rendering tests. Use the same Python environment as full.mjs."""
import unittest
import numpy as np

from inner import FADE, book, pages_for, portions, protected, typeset
from score import FullFlow,sources


class InnerPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ms,vs,_=sources();cls.chapters=[]
        for i,(m,v) in enumerate(zip(ms,vs)):
            f=FullFlow(i,m,v,m['duration']);cls.chapters.append((m,f,pages_for(i,m,f,m['duration'])))

    def test_all_source_sections(self):
        copy,ed=book();seen=[]
        for i,(m,f,pages) in enumerate(self.chapters):
            self.assertEqual(pages[-1].key,f'{i+1:02}')
            for p,spec in zip(pages,ed[i]['pages']):
                seen.append(p.key);self.assertEqual(''.join(z[0] for z in p.rows),copy[p.key]);self.assertEqual(''.join(portions(p.text,spec['events'])[1]),copy[p.key]);self.assertIsNone(f.visible(1000*p.times[0]))
            self.assertGreaterEqual(pages[0].times[0],20);self.assertGreaterEqual(m['duration']-pages[-1].times[-1]-FADE,12)
        self.assertCountEqual(seen,copy)

    def test_protected_paper_and_singers(self):
        for _,score,pages in self.chapters:
            guard=protected(score)
            for p in pages:
                x,y,w,h=p.box;self.assertLessEqual(y+h,770);self.assertLessEqual(x+w,1030)
                self.assertFalse(np.any((p.rgba[:,:,3]>0)&(guard[y:y+h,x:x+w]>0)))
        rows=[s for s,_,_ in self.chapters[3][2][-1].rows];self.assertTrue(any('Sara Sissa' in s for s in rows));self.assertTrue(any('《Homesick》' in s for s in rows))
        self.assertTrue(all('Panta.Q郭曲' in s for s,_,_ in self.chapters[1][2][-1].rows if 'Panta.Q' in s))
        coast=self.chapters[5][2][-1];x,y,w,h=coast.box
        self.assertFalse(np.any(coast.rgba[max(0,485-y):,max(0,700-x):,3]),'Dark far bank must stay clear')
        self.assertEqual(self.chapters[7][2][-1].rows[-1][0],'作品本身，才是成就。')

    def test_reject_truncation_and_unreadable_timing(self):
        with self.assertRaises(ValueError):portions('两个部分。',[(25,'两个')])
        with self.assertRaises(ValueError):portions('两个部分。',[(25,'两个'),(25.1,None)])
        m,score,_=self.chapters[0];spec=book()[1][0]['pages'][-1];too_late=dict(spec,events=[*spec['events'][:-1],[m['duration']-4,None]])
        with self.assertRaises(ValueError):typeset(score,0,too_late,m['duration'])


if __name__=='__main__':unittest.main()
