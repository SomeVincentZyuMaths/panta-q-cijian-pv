"""v2.2 / Eight lyric-led painted landscapes, one continuous-ink lyric plate."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent
sys.path[1:1]=[str(HERE.parent/'v2.1'),str(HERE.parent/'v2')]
import film as cover
from flow import Flow
from valley import Valley
from folio_review import stills,closeup,audit
from reviews import frame_at


class FolioFilm(cover.Film):
    version='V2.2'

    def typesetter(self,i,meta,art,cut,lyricdir):return Flow(i,meta,art,cut,lyricdir,self.dt)

    def __init__(self):
        super().__init__();patch=json.loads((HERE/'folio.json').read_text('utf8'))['tracks']
        if [s['id'] for s in patch]!=[s['id'] for s in self.cuts]:raise ValueError('Folio/recording order mismatch')
        self.views=[v|d for v,d in zip(self.art,patch)]

    @lru_cache(maxsize=2)
    def plate(self,i):return Valley(self.src,self.paper,i,self.views[i])

    def image(self,i,g):return self.plate(i).frame(g-i*self.dt,self.dt)


def main():
    a=argparse.ArgumentParser();a.add_argument('--work',required=True,type=Path);a.add_argument('--out',type=Path,default=cover.ROOT/'output/v2.2');a.add_argument('--proof',type=Path);q=a.parse_args()
    cover.cv.setNumThreads(3);f=FolioFilm();fps=f.fps
    if q.proof:
        q.proof.mkdir(parents=True,exist_ok=True);stills(f,lambda n:f.frame(n/fps),q.proof);return
    q.work.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(prefix='folio-cut-',dir=q.work) as tmp:
        w=Path(tmp);movie=cover.encode(f,w);cover.v1.verify(movie,f.meta,f.dt,fps);audit(f,movie)
        stills(f,lambda n:frame_at(movie,n,fps),w);close=closeup(f,movie,w);q.out.mkdir(parents=True,exist_ok=True)
        for source,label in [(movie,f'{f.n*f.dt:g}秒样片.mp4'),(w/'board.jpg','八帧一览.jpg'),(w/'hero.jpg','主视觉.jpg'),(w/'flow.jpg','逐字六帧.jpg'),(close,'逐字近看.mp4')]:
            dest=q.out/('此间·云起时-v2.2-'+label);cover.v1.deliver(source,dest);print(dest,flush=True)


if __name__=='__main__':main()
