"""v2.1: the cover cut, with active-word karaoke, new credits and world-space staging."""
import argparse
from functools import lru_cache
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent;sys.path.insert(1,str(HERE.parent/'v2'))
import film as cover
from stage import Stage
from voice import Singing
from reviews import SNAPS,LYRIC_STRIP,frame_at,strip,motion_cut,audit


class InkFilm(cover.Film):
    version='V2.1'
    def typesetter(self,i,meta,art,cut,lyricdir):
        return Singing(i,meta,art,cut,lyricdir,self.dt)

    @lru_cache(maxsize=2)
    def plate(self,i):return Stage(self.src,self.paper,i,self.art[i])

    def image(self,i,g):return self.plate(i).frame(g-i*self.dt,self.dt)


def main():
    a=argparse.ArgumentParser();a.add_argument('--work',type=Path,required=True);a.add_argument('--out',type=Path,default=cover.ROOT/'output/v2.1');a.add_argument('--proof',type=Path);q=a.parse_args()
    cover.cv.setNumThreads(3);film=InkFilm();fps=film.fps
    frames=[round((i*film.dt+off)*fps) for i,off in enumerate(SNAPS)]
    strip_frames=[round(t*fps) for t in LYRIC_STRIP]
    def stills(at,dest):
        imgs=[at(n) for n in frames];cover.save_jpg(cover.contact(imgs,film.version),dest/'board.jpg');cover.save_jpg(imgs[1],dest/'hero.jpg')
        cover.save_jpg(strip([at(n) for n in strip_frames],strip_frames,fps),dest/'voice.jpg')
    if q.proof:
        q.proof.mkdir(parents=True,exist_ok=True); stills(lambda f:film.frame(f/fps),q.proof);return
    q.work.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='ink-cut-',dir=q.work) as tmp:
        w=Path(tmp);movie=cover.encode(film,w);cover.v1.verify(movie,film.meta,film.dt,fps);audit(movie,film)
        stills(lambda n:frame_at(movie,n,fps),w);motion=motion_cut(movie,w,film.dt)
        prefix='此间·云起时-v2.1-';q.out.mkdir(parents=True,exist_ok=True)
        for src,suffix in [(movie,f'{film.n*film.dt:g}秒样片.mp4'),(w/'hero.jpg','主视觉.jpg'),(w/'board.jpg','八帧一览.jpg'),(w/'voice.jpg','逐字细看.jpg'),(motion,'动作近看.mp4')]:
            out=q.out/(prefix+suffix);cover.v1.deliver(src,out);print(out,flush=True)


if __name__=='__main__':main()
