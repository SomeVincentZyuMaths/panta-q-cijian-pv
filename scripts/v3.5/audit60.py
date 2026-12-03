"""Validate the 60 Hz container, full decode, audio packets and representative encoded pictures."""
import json
from fractions import Fraction
import subprocess as sp
import av
import numpy as np
from preview import COLORS, LEFT, TOP, HEIGHT, DEST, NAME as PREVIEW, Ruler
from score import ROOT, W, H, SR
from audit33 import chapter_clock, stream_hash

RATE=60

def rgb_at(container,seconds):
    stream=container.streams.video[0];at=Fraction(seconds)
    container.seek(int(at/stream.time_base),stream=stream,backward=True)
    for frame in container.decode(stream):
        if frame.pts*frame.time_base==at:return frame.to_ndarray(format='rgb24')
        if frame.pts*frame.time_base>at:break
    raise ValueError(f'No frame at {at}')


def verify(movie,plan,tracks):
    probe=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(movie)]))
    v=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
    total=sum(c['samples'] for c in plan);frames=(total*RATE+SR-1)//SR
    assert v['codec_name']=='h264' and (v['width'],v['height'],v['pix_fmt'])==(W,H,'yuv420p')
    assert Fraction(v['r_frame_rate'])==Fraction(v['avg_frame_rate'])==RATE and int(v['nb_frames'])==frames
    # Decode-order packets may be reordered for B frames; all presentation slots must still exist exactly once.
    packet_pts=sp.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_packets','-show_entries','packet=pts','-of','csv=p=0',str(movie)])
    tick=Fraction(1,RATE)/Fraction(v['time_base']);assert tick.denominator==1
    assert sorted(map(int,packet_pts.splitlines()))==list(range(0,frames*tick.numerator,tick.numerator))
    assert a['codec_name']=='aac' and int(a['sample_rate'])==SR and a['channels']==2
    assert abs(float(a['duration'])-total/SR)<.025 and abs(float(v['duration'])-total/SR)<1/RATE
    assert chapter_clock(movie)==[(f'{i+1:02} · {m["name"]}',Fraction(c['start'],SR),Fraction(c['start']+c['samples'],SR)) for i,(m,c) in enumerate(zip(tracks,plan))]
    audio=stream_hash(movie);old=ROOT/'output/v3.4/此间·云起时-v3.4-全专辑.mp4'
    if old.is_file():assert stream_hash(old)==audio and chapter_clock(old)==chapter_clock(movie)
    # Read actual decoded pictures at chapter boundaries and on selected lyric/rail review frames.
    ruler=Ruler(plan,fps=RATE);rw=W-2*LEFT;checks=0;diffs=[]
    with av.open(str(movie)) as cont:
        for i,c in enumerate(plan):
            for n in [c['frame'],c['frame']+c['frames']//2,c['frame']+c['frames']-1]:
                rgb=rgb_at(cont,Fraction(n,RATE));front=ruler.front(i,(n*SR//RATE-c['start'])/SR)
                for j,(l,r) in enumerate(zip(ruler.edges,ruler.edges[1:])):
                    mid=(l+r)/2
                    if mid+8<front:
                        x=round(LEFT+rw*mid/W);measured=np.median(rgb[TOP+4:TOP+HEIGHT-4,x-3:x+4],axis=(0,1))
                        assert np.max(np.abs(measured-COLORS[j]))<20,(n,j,measured)
                checks+=1
        preview=DEST/PREVIEW
        if preview.is_file():
            with av.open(str(preview)) as ref:
                for sec,original in [(12,1452+12),(13,1452+13),(15,1452+15),(16,1452+16),(41,985+7),(42,985+8)]:
                    x=rgb_at(cont,original).astype('int16');y=rgb_at(ref,sec).astype('int16')
                    for region in [np.s_[:68],np.s_[801:882,106:690]]:
                        error=float(np.abs(x[region]-y[region]).mean());assert error<5,(sec,region,error);diffs.append(round(error,3))
    print('Checking every video/audio frame for decode errors…',flush=True)
    sp.run(['ffmpeg','-v','error','-xerror','-nostdin','-i',str(movie),'-map','0:v:0','-map','0:a:0','-f','null','-'],check=True)
    return dict(edition='v3.5',fps=RATE,uniformPresentationClock=True,resolution=[W,H],frames=frames,seconds=frames/RATE,chapters=len(plan),audioPacketSHA256=audio,matchedV34Audio=old.is_file(),ribbonFrames=checks,previewRegionMeanErrors=diffs,fullDecode=True,bytes=movie.stat().st_size)
