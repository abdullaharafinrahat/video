"""main.py - production orchestration for THE SECOND SHADOW.
   python main.py audio            synthesise audio.wav
   python main.py render           render 480 frames + encode THE_SECOND_SHADOW.mp4
   python main.py preview N N ...  write preview frames"""
import os, sys, time, subprocess
import multiprocessing as mp
import numpy as np
import imageio_ffmpeg
from core import W, H, FPS, NFRAMES

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "THE_SECOND_SHADOW.mp4")


def render_all(workers=2):
    import render, audio
    from world import get_atlas, get_pano
    get_atlas(); get_pano()                       # build caches once before forking
    wav = audio.write(os.path.join(HERE, "audio.wav"))
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-crf", "15",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k",
           "-frames:v", str(NFRAMES), "-t", "20", OUT]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=open(os.path.join(HERE, "ffmpeg.log"), "w"))
    t0 = time.time()
    with mp.Pool(workers, initializer=render.init_worker) as pool:
        for i, fr in enumerate(pool.imap(render.render_frame, range(NFRAMES), chunksize=1)):
            p.stdin.write(fr.tobytes())
            if i % 10 == 0:
                print(f"frame {i}/{NFRAMES}  {time.time()-t0:.0f}s", flush=True)
    p.stdin.close()
    p.wait()
    print("done", OUT, time.time() - t0, flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "render"
    if cmd == "audio":
        import audio; audio.write(os.path.join(HERE, "audio.wav"))
    elif cmd == "render":
        render_all()
