"""
LAST STOP AT VERMILION — final muxer & 20-panel (4x5) annotated contact sheet builder.
"""
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw
import imageio_ffmpeg
from core import W, H, FPS

FF = imageio_ffmpeg.get_ffmpeg_exe()

# 20 timestamps sampling all 14 shots + narrative beats + final silent black tail
SAMPLE_TIMES = [
    1.20,  3.80,  7.20,  11.50,
    15.20, 17.00, 19.30, 23.80,
    27.20, 29.50, 32.20, 34.20,
    37.40, 40.60, 42.60, 45.20,
    47.60, 50.80, 54.80, 59.40,
]


def mux_final(video_in="last_stop.mp4", audio_in="last_stop.wav", out_mp4="last_stop_final.mp4"):
    cmd = [
        FF, "-y",
        "-i", video_in,
        "-i", audio_in,
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "256k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        "-shortest",
        out_mp4,
    ]
    r = subprocess.run(cmd, stderr=subprocess.PIPE)
    if r.returncode != 0:
        print(r.stderr.decode(errors="ignore")[-2000:])
        raise SystemExit("Final mux failed")
    print(f"Muxed final deliverable -> {os.path.abspath(out_mp4)}")


def build_contact_sheet(mp4_path="last_stop_final.mp4", out_png="docs/contact_sheet.png"):
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    tw, th = 480, 270
    cols, rows = 4, 5
    pad = 10
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (12, 13, 18))
    draw = ImageDraw.Draw(sheet)

    target_frames = {int(round(ts * FPS)): idx for idx, ts in enumerate(SAMPLE_TIMES)}
    cmd = [
        FF, "-i", mp4_path,
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{tw}x{th}",
        "-",
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    frame_bytes = tw * th * 3
    fi = 0
    placed = 0

    while True:
        raw = proc.stdout.read(frame_bytes)
        if len(raw) < frame_bytes:
            break
        if fi in target_frames:
            idx = target_frames[fi]
            r_i, c_i = divmod(idx, cols)
            x0 = pad + c_i * (tw + pad)
            y0 = pad + r_i * (th + pad)
            tile = Image.frombytes("RGB", (tw, th), raw)
            sheet.paste(tile, (x0, y0))
            ts = fi / FPS
            draw.rectangle([x0 + 8, y0 + th - 26, x0 + 98, y0 + th - 7], fill=(10, 10, 14))
            draw.text((x0 + 13, y0 + th - 22), f"t = {ts:05.2f}s", fill=(238, 224, 198))
            placed += 1
        fi += 1

    proc.stdout.close()
    proc.wait()
    sheet.save(out_png, optimize=True)
    print(f"Wrote 4x5 contact sheet -> {os.path.abspath(out_png)} ({fi} decoded frames, {placed}/20 tiles)")


if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base)
    mux_final()
    build_contact_sheet()
