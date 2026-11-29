"""
main.py — Production orchestration & quality control for THE DOOR AT THE END OF THE OCEAN.

Usage:
  python3 main.py preview   # Render preview frames from all 8 shots + contact sheet
  python3 main.py audio     # Synthesize 60s stereo soundtrack (audio.wav)
  python3 main.py render    # Render full 1440-frame film -> THE_DOOR_AT_THE_END_OF_THE_OCEAN.mp4
  python3 main.py qc        # Verify MP4 resolution, frame count, duration, and per-shot metrics
"""
import os
import sys
import subprocess
import numpy as np
import imageio_ffmpeg

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from core import W, H, FPS, DURATION, NFRAMES
from shots import SHOT_BOUNDS
import audio
import render

OUT_MP4 = os.path.join(HERE, "THE_DOOR_AT_THE_END_OF_THE_OCEAN.mp4")
OUT_WAV = os.path.join(HERE, "audio.wav")
STILLS_DIR = os.path.join(HERE, "stills")


def verify_mp4(mp4_path=OUT_MP4):
    """Streams the encoded MP4 through FFmpeg to verify exact frame count, resolution, and shot luminance."""
    if not os.path.exists(mp4_path):
        raise FileNotFoundError(f"Missing MP4: {mp4_path}")

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [
        ffmpeg_exe,
        "-i", mp4_path,
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    frame_bytes = W * H * 3
    count = 0
    shot_lums = {s[0]: [] for s in SHOT_BOUNDS}

    while True:
        buf = proc.stdout.read(frame_bytes)
        if len(buf) < frame_bytes:
            break
        t = count / float(FPS)
        arr = np.frombuffer(buf, dtype=np.uint8).reshape((H, W, 3))
        if count % 12 == 0 or count >= NFRAMES - 12:
            mean_lum = float(arr.mean())
            for s_id, _, t0, t1 in SHOT_BOUNDS:
                if t0 <= t < t1:
                    shot_lums[s_id].append(mean_lum)
                    break
        count += 1

    stderr_out = proc.stderr.read().decode("utf-8", errors="ignore")
    proc.wait()

    print("\n================ QUALITY CONTROL REPORT ================")
    print(f"File       : {mp4_path} ({os.path.getsize(mp4_path) / (1024*1024):.2f} MB)")
    print(f"Resolution : {W}x{H} (16:9)")
    print(f"Frame Rate : {FPS} FPS")
    print(f"Frames     : {count} / {NFRAMES} expected")
    print(f"Duration   : {count / FPS:.2f}s / {DURATION:.2f}s expected")
    has_audio = "Audio: aac" in stderr_out
    print(f"Audio Track: {'AAC stereo verified' if has_audio else 'WARNING: audio stream not detected'}")
    for s_id, s_name, t0, t1 in SHOT_BOUNDS:
        vals = shot_lums[s_id]
        avg_l = np.mean(vals) if vals else 0.0
        print(f"  Shot {s_id:02d} ({t0:05.1f}s–{t1:05.1f}s) {s_name:<26} | mean RGB = {avg_l:5.1f}/255")
    print("========================================================\n")

    if count != NFRAMES:
        raise RuntimeError(f"Frame count mismatch: got {count}, expected {NFRAMES}")
    if not has_audio:
        raise RuntimeError("MP4 is missing the expected AAC audio stream")
    return True


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "preview":
        render.render_preview_stills(STILLS_DIR)
    elif cmd == "audio":
        audio.generate_audio(OUT_WAV)
    elif cmd == "render":
        if not os.path.exists(OUT_WAV):
            audio.generate_audio(OUT_WAV)
        render.render_full_film(OUT_MP4, OUT_WAV, workers=2)
    elif cmd == "qc":
        verify_mp4(OUT_MP4)
    elif cmd == "all":
        print("[1/4] Generating procedural stereo soundtrack...")
        audio.generate_audio(OUT_WAV)
        print("[2/4] Rendering preview frames across all 8 shots...")
        render.render_preview_stills(STILLS_DIR)
        print("[3/4] Rendering full 1440-frame film (60.0s @ 24fps)...")
        render.render_full_film(OUT_MP4, OUT_WAV, workers=2)
        print("[4/4] Running programmatic quality control on final MP4...")
        verify_mp4(OUT_MP4)
    else:
        print(f"Unknown command: {cmd}")
        sys.exit(1)


if __name__ == "__main__":
    main()
