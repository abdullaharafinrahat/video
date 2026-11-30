"""
LAST STOP AT VERMILION — memory-safe isolated per-shot subprocess master renderer.

Spawns each of the 14 shots in its own Python worker process so RSS stays well below
the 1.9 GiB cgroup ceiling, streams RGB24 frames to ffmpeg, and encodes a crisp
1080p24 H.264 master (`last_stop.mp4`) guaranteed < 90 MB for native GitHub storage.
"""
import gc
import os
import subprocess
import sys
import time
import numpy as np
import imageio_ffmpeg

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import W, H, FPS, NFRAMES, post
import shots

FF = imageio_ffmpeg.get_ffmpeg_exe()


def rss_mb():
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    except Exception:
        return 0.0


def shot_ranges():
    ranges = []
    for cls in shots.SHOTS:
        f0 = int(round(cls.T0 * FPS))
        f1 = int(round(cls.T1 * FPS))
        ranges.append((cls.__name__, f0, f1))
    ranges[0] = (ranges[0][0], 0, ranges[0][2])
    ranges[-1] = (ranges[-1][0], ranges[-1][1], NFRAMES)
    return ranges


def render_segment(cls_name, f0, f1, out_path, log_every=36):
    cls = getattr(shots, cls_name)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    cmd = [
        FF, "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-an",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15",
        "-threads", "2", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        out_path,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    t0 = time.time()
    sh = cls()
    black = np.zeros((H, W, 3), dtype=np.uint8)
    print(f"[{cls_name}] init {time.time() - t0:.2f}s | frames {f0}..{f1} | rss={rss_mb():.0f}MB", flush=True)

    for fi in range(f0, f1):
        tg = fi / FPS
        tl = tg - cls.T0
        img, grade = sh.frame(tl, tg, fi)
        frame = post(img, fi, grade) if img is not None else black
        proc.stdin.write(frame.tobytes())
        del img, frame
        if (fi - f0) % 16 == 15:
            gc.collect()
        if log_every and (fi - f0) % log_every == 0 and fi > f0:
            dt = time.time() - t0
            print(f"  f{fi:04d} ({tg:5.2f}s) | {(fi - f0) / max(dt, 1e-3):4.2f} fps | rss={rss_mb():.0f}MB", flush=True)

    proc.stdin.close()
    rc = proc.wait()
    dt = time.time() - t0
    print(f"[{cls_name}] done rc={rc} in {dt:.1f}s ({(f1 - f0) / max(dt, 1e-3):.2f} fps) -> {out_path}", flush=True)
    return rc


def concat_segments(segs, out_path, cleanup=True):
    seg_dir = os.path.dirname(os.path.abspath(segs[0]))
    list_path = os.path.join(seg_dir, "seg_list.txt")
    with open(list_path, "w") as f:
        for s in segs:
            f.write(f"file '{os.path.abspath(s)}'\n")

    # High-profile H.264 encode capped safely below GitHub's 100 MB blob limit (~8.5 Mbps = ~60 MB)
    cmd = [
        FF, "-y", "-f", "concat", "-safe", "0", "-i", list_path,
        "-c:v", "libx264", "-preset", "slow", "-crf", "20",
        "-maxrate", "9M", "-bufsize", "18M",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        out_path,
    ]
    print(f"Encoding final concatenated H.264 stream -> {out_path} ...", flush=True)
    r = subprocess.run(cmd, stderr=subprocess.PIPE)
    if r.returncode != 0:
        print(r.stderr.decode(errors="ignore")[-2000:])
        raise SystemExit("ffmpeg concat failed")
    if cleanup:
        for s in segs:
            if os.path.exists(s):
                os.remove(s)
        if os.path.exists(list_path):
            os.remove(list_path)
        try:
            os.rmdir(seg_dir)
        except OSError:
            pass


def master_render(out_path="last_stop.mp4"):
    base_dir = os.path.dirname(os.path.abspath(__file__))
    seg_dir = os.path.join(base_dir, "tests", "segments")
    os.makedirs(seg_dir, exist_ok=True)
    segs = []
    t_all = time.time()

    for idx, (name, f0, f1) in enumerate(shot_ranges()):
        seg_path = os.path.join(seg_dir, f"seg_{idx:02d}_{name}.mp4")
        if not (os.path.exists(seg_path) and os.path.getsize(seg_path) > 16384):
            rc = subprocess.run(
                [sys.executable, os.path.abspath(__file__), "--shot", name, str(f0), str(f1), seg_path],
                cwd=base_dir,
            ).returncode
            if rc != 0:
                raise SystemExit(f"Shot worker {name} failed with exit code {rc}")
        segs.append(seg_path)

    concat_segments(segs, out_path, cleanup=True)
    print(f"MASTER VIDEO COMPLETE in {time.time() - t_all:.1f}s -> {out_path}", flush=True)


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "--shot":
        sys.exit(render_segment(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]))
    target = sys.argv[1] if len(sys.argv) > 1 else "last_stop.mp4"
    master_render(target)
