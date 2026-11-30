"""render.py - frame rendering (multiprocess, resumable chunks) and final encoding/muxing with FFmpeg."""
import os
import sys
import time
import subprocess
import numpy as np
import cv2
from core import W, H, FPS, NF

_FILM = None


def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return 'ffmpeg'


def film():
    global _FILM
    if _FILM is None:
        from shots import Film
        _FILM = Film()
    return _FILM


def render_frame(n):
    return film().render(n)


def save_still(n, path):
    img = render_frame(n)
    cv2.imwrite(path, cv2.cvtColor(img, cv2.COLOR_RGB2BGR))


def render_chunk(args):
    idx, a, b, outdir = args
    path = os.path.join(outdir, 'seg_%02d.mp4' % idx)
    if os.path.exists(path):
        return idx, 0.0
    tmp = path + '.part.mp4'
    cmd = [ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
           '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'fast', '-crf', '15', '-pix_fmt', 'yuv420p',
           '-g', str(FPS), '-bf', '2', '-movflags', '+faststart', tmp]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for n in range(a, b):
        p.stdin.write(render_frame(n).tobytes())
        if (n - a) % 20 == 0:
            print('chunk %d frame %d/%d  %.1fs' % (idx, n, b, time.time() - t0), flush=True)
    p.stdin.close()
    p.wait()
    os.replace(tmp, path)
    return idx, time.time() - t0


def render_all(outdir, workers=2, chunk=72):
    import multiprocessing as mp
    os.makedirs(outdir, exist_ok=True)
    jobs = [(i, a, min(NF, a + chunk), outdir) for i, a in enumerate(range(0, NF, chunk))]
    with mp.get_context('fork').Pool(workers) as pool:
        for idx, dt in pool.imap_unordered(render_chunk, jobs):
            print('DONE chunk', idx, '%.1fs' % dt, flush=True)
    return [os.path.join(outdir, 'seg_%02d.mp4' % j[0]) for j in jobs]


def mux(segs, wav, out):
    lst = os.path.join(os.path.dirname(segs[0]), 'list.txt')
    with open(lst, 'w') as f:
        for s in segs:
            f.write("file '%s'\n" % os.path.abspath(s))
    video = os.path.join(os.path.dirname(segs[0]), 'video_only.mp4')
    subprocess.check_call([ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', video])
    subprocess.check_call([ffmpeg_exe(), '-y', '-loglevel', 'error', '-i', video, '-i', wav, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
                           '-t', '60', '-movflags', '+faststart', out])


if __name__ == '__main__':
    if sys.argv[1] == 'stills':
        os.makedirs('../out', exist_ok=True)
        for s in sys.argv[2:]:
            t = float(s)
            n = int(round(t * FPS))
            t0 = time.time()
            save_still(n, '../out/f_%05.2f.png' % t)
            print(t, 'took %.2fs' % (time.time() - t0), flush=True)
