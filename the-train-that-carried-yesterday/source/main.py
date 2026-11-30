"""main.py - production orchestration for 'THE TRAIN THAT CARRIED YESTERDAY'.

    python main.py            # build soundtrack, render 1440 frames, encode, mux, verify
    python main.py --preview  # one representative still per shot into ./preview

Requirements: numpy, scipy, opencv-python-headless, pillow, imageio-ffmpeg (for an ffmpeg binary).
Everything on screen and every sound is generated procedurally in Python - no external assets."""
import os
import sys
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render  # noqa: E402
from core import NF, FPS, W, H  # noqa: E402

OUT = os.path.join(HERE, 'output')
FINAL = os.path.join(OUT, 'the_train_that_carried_yesterday.mp4')
SHOT_STILLS = [3.0, 9.0, 16.0, 24.0, 33.0, 42.5, 46.0, 52.5, 59.0]


def preview():
    os.makedirs(os.path.join(HERE, 'preview'), exist_ok=True)
    for i, t in enumerate(SHOT_STILLS):
        render.save_still(int(t * FPS), os.path.join(HERE, 'preview', 'shot%02d.png' % (i + 1)))
        print('shot', i + 1, 'ok')


def verify(path):
    ff = render.ffmpeg_exe()
    r = subprocess.run([ff, '-i', path, '-f', 'null', '-'], stderr=subprocess.PIPE, text=True)
    txt = r.stderr
    print([l for l in txt.splitlines() if 'Stream' in l or 'Duration' in l or 'frame=' in l][-4:])


def main():
    os.makedirs(OUT, exist_ok=True)
    wav = os.path.join(OUT, 'soundtrack.wav')
    if not os.path.exists(wav):
        import audio
        audio.write_wav(wav, audio.build())
    segs = render.render_all(os.path.join(OUT, 'segments'), workers=2, chunk=72)
    render.mux(segs, wav, FINAL)
    verify(FINAL)
    print('film written to', FINAL)


if __name__ == '__main__':
    if '--preview' in sys.argv:
        preview()
    else:
        main()
