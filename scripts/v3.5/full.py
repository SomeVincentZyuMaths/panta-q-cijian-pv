"""Native 1080p60 edition; the preview and historical editions retain their 24 Hz clocks."""
import argparse
import json
from pathlib import Path
from preview import DEST, Rail, Ruler, Score35, sources
from master import render, publish
from inner import pages_for
from score import SR

RATE=60
NAME='此间·云起时-v3.5-全专辑-1080p60.mp4'

def main(work):
    tracks,views,_=sources()
    def layers(plan):
        ruler=Ruler(plan,fps=RATE)
        # Validate all eight layouts and lyric entrances before spending time on the master.
        for i,(m,v,c) in enumerate(zip(tracks,views,plan)):
            duration=c['samples']/SR;score=Score35(i,m,v,duration);pages_for(i,m,score,duration)
        return lambda ctx,i,m,s,d:Rail(ctx,ruler,i,tracks,s,d)
    render(work,'auto',fps=RATE,score_factory=Score35,album_layers=layers,metadata={
        'title':'此间 · 云起时（v3.5 全专辑 · 1080p60）','comment':'八曲原版录音 / 逐字歌词与八色曲程 / v3.5'})
    from audit60 import verify
    movie=work/'master.mp4';report=verify(movie,json.loads((work/'timeline.json').read_text()),tracks)
    receipt=work/'验收-1080p60.json';receipt.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n','utf8')
    DEST.mkdir(parents=True,exist_ok=True);publish(movie,DEST/NAME);publish(receipt,DEST/receipt.name);print('Verified:',DEST/NAME,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);main(p.parse_args().work)
