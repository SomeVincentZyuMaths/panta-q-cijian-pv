"""Render eight complete recordings on ONE frame clock; never join individually rounded cuts."""
import argparse
from fractions import Fraction
import json
import os
from pathlib import Path
import shutil
import time
import uuid

import av
import moderngl as gl
import numpy as np
from PIL import Image

from score import DEST, FPS, H, SR, TITLE, W, FullFlow, audio, chapters, cover, run, sources
from projector import Projector
import objects
import pigment

TICK = Fraction(1, FPS)


def video_stream(out, encoder, fps=FPS):
    s = out.add_stream(encoder, rate=fps)
    s.width, s.height, s.pix_fmt = W, H, 'yuv420p'
    c = s.codec_context
    c.time_base, c.framerate = Fraction(1,fps), Fraction(fps)
    c.colorspace = c.color_trc = c.color_primaries = c.color_range = 1  # BT.709 / TV range
    c.gop_size, c.max_b_frames = fps * 2, 2
    if encoder == 'h264_nvenc':
        c.bit_rate = 0
        c.options = {'preset':'p5', 'tune':'hq', 'rc':'vbr', 'cq':'18', 'maxrate':'18M',
                     'bufsize':'36M', 'spatial-aq':'1', 'aq-strength':'6', 'forced-idr':'1'}
    else:
        c.thread_count = min(8, os.cpu_count() or 1)
        c.options = {'preset':'fast', 'crf':'18'}
    c.open()
    return s


def open_video(path, preference, fps=FPS):
    codecs = ['h264_nvenc', 'libx264'] if preference == 'auto' else [preference]
    for encoder in codecs:
        out = av.open(str(path), 'w', format='mp4')
        try:
            return out, video_stream(out, encoder, fps), encoder
        except (av.FFmpegError, ValueError) as e:
            out.close()
            if encoder == codecs[-1]: raise
            print(f'{encoder} unavailable: {e}; trying {codecs[-1]}', flush=True)


def render(work, encoder, *, layer_factory=None, metadata=None, score_factory=FullFlow, album_layers=None, fps=FPS):
    ms, views, path = sources()
    cover.cv.setNumThreads(2)
    print('Decoding and joining the eight original recordings at 48 kHz…', flush=True)
    if fps <= 0 or SR % fps: raise ValueError("Frame clock must divide audio sample rate")
    tick = Fraction(1,fps)
    plan = audio(work, ms, fps)
    if album_layers is not None:
        if layer_factory is not None: raise ValueError('Choose chapter-local or album-clock layers, not both')
        layer_factory = album_layers(plan)  # Bind once to decoded samples, never to rounded track metadata.
    total = sum(c['frames'] for c in plan)
    (work/'timeline.json').write_text(json.dumps(plan, indent=2), 'utf8')
    src = np.asarray(Image.open(path).convert('RGB')); paper = pigment.gesso(src); objects.configure(src)
    ctx = gl.create_standalone_context(require=330)
    try:
        out, stream, codec = open_video(work/'video.mp4', encoder, fps)
        print(f'{ctx.info["GL_RENDERER"]} / {codec}; {total} frames, {sum(c["samples"] for c in plan)} audio samples/channel', flush=True)
        t0 = time.monotonic()
        with out:
            for i, (m, v, c) in enumerate(zip(ms, views, plan)):
                duration = c['samples']/SR; first = c['frame']; end = first + c['frames']
                print(f'{i+1:02}/08 {m["name"]}  [{first}, {end})', flush=True)
                score = score_factory(i, m, v, duration)
                proj = Projector(ctx, src, paper, v, i, score)
                overlay = None
                try:
                    if layer_factory is not None:
                        overlay = layer_factory(ctx, i, m, score, duration)
                    for n in range(first, end):
                        # Direct integer sample offset, not an accumulated floating point counter.
                        t = (n*(SR//fps) - c['start']) / SR
                        data = proj.render(t, duration, first=(i == 0), last=(i == len(ms)-1), overlay=overlay)
                        frame = av.VideoFrame.from_numpy_buffer(np.frombuffer(data, np.uint8).reshape(H*3//2,W), format='yuv420p')
                        frame.pts, frame.time_base = n, tick
                        frame.color_range = frame.colorspace = 1
                        if n == first: frame.pict_type = av.video.frame.PictureType.I
                        for pkt in stream.encode(frame): out.mux(pkt)
                        if (n+1) % 2400 == 0:
                            print(f'  {n+1}/{total}  {(n+1)/(time.monotonic()-t0):.1f} fps', flush=True)
                finally:
                    if overlay is not None: overlay.close()
                    proj.close()
                    score.layout.cache_clear()
            for pkt in stream.encode(): out.mux(pkt)
    finally:
        ctx.release()
    run(['ffmpeg','-v','error','-xerror','-nostdin','-y','-i',work/'video.mp4','-i',work/'audio.m4a',
         '-f','ffmetadata','-i',chapters(work,ms,plan),'-map','0:v:0','-map','1:a:0','-map_metadata','2','-map_chapters','2',
         *[a for k,v in (metadata or {}).items() for a in ('-metadata',f'{k}={v}')],
         '-c','copy','-movie_timescale',str(SR),'-video_track_timescale',str(SR),'-movflags','+faststart',work/'master.mp4'])
    print(f'Muxed: {work/"master.mp4"}',flush=True)


def publish(src, target):
    # Replace only the verified deliverable, including when PV_TMP is on another drive.
    if src.stat().st_dev == target.parent.stat().st_dev:
        os.replace(src, target)
    else:
        stage = target.with_name(target.name+'.'+uuid.uuid4().hex+'.part')
        try:
            shutil.copyfile(src, stage); os.replace(stage, target)
        finally:
            stage.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path, required=True, help='Dedicated disposable directory')
    p.add_argument('--encoder', choices=['auto','h264_nvenc','libx264'], default='auto')
    g = p.add_mutually_exclusive_group()
    g.add_argument('--build-only', action='store_true', help='Leave the muxed film in --work; do not publish yet')
    g.add_argument('--finish', action='store_true', help='Verify and publish an existing build in --work')
    g.add_argument('--verify-only', action='store_true', help='Independently verify the published film')
    args = p.parse_args(); work = args.work.resolve(); work.mkdir(parents=True, exist_ok=True)
    if not args.finish and not args.verify_only: render(work, args.encoder)
    if args.build_only: return
    from verify_full import verify
    movie = DEST/(TITLE+'.mp4') if args.verify_only else work/'master.mp4'
    verify(movie, work/'eight.jpg')
    if not args.verify_only:
        DEST.mkdir(parents=True, exist_ok=True)
        publish(movie, DEST/(TITLE+'.mp4')); publish(work/'eight.jpg', DEST/(TITLE+'-八章一览.jpg'))
        print('Published:', DEST/(TITLE+'.mp4'), flush=True)


if __name__ == '__main__':
    main()
