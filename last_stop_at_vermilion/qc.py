"""
LAST STOP AT VERMILION — automated 14-shot video & 60.0s true-stereo audio QC suite.
"""
import os
import subprocess
import wave
import numpy as np
import imageio_ffmpeg
from core import FPS, DUR, NFRAMES, SEMAPHORE_RESET_T, CUT_TO_BLACK_T
import shots

FF = imageio_ffmpeg.get_ffmpeg_exe()


def qc_video(mp4_path="last_stop_final.mp4"):
    print(f"=== VIDEO QC: {os.path.abspath(mp4_path)} ===")
    size_mb = os.path.getsize(mp4_path) / (1024.0 * 1024.0)
    print(f"File size      : {size_mb:.2f} MB (GitHub limit < 100.00 MB)")
    assert size_mb < 95.0, f"MP4 exceeds GitHub safe blob limit: {size_mb:.2f} MB"

    qw, qh = 320, 180
    cmd = [FF, "-i", mp4_path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{qw}x{qh}", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    fbytes = qw * qh * 3

    lums, r_minus_b = [], []
    while True:
        buf = proc.stdout.read(fbytes)
        if len(buf) < fbytes:
            break
        arr = np.frombuffer(buf, dtype=np.uint8).reshape(qh, qw, 3).astype(np.float32) / 255.0
        lum = float(0.299 * arr[..., 0].mean() + 0.587 * arr[..., 1].mean() + 0.114 * arr[..., 2].mean())
        rb = float(arr[..., 0].mean() - arr[..., 2].mean())
        lums.append(lum)
        r_minus_b.append(rb)
    proc.stdout.close()
    proc.wait()

    n_dec = len(lums)
    cut_f = int(round(CUT_TO_BLACK_T * FPS))
    early_blacks = sum(1 for v in lums[:cut_f - 1] if v < 0.012)
    tail_blacks = sum(1 for v in lums[cut_f + 1:] if v < 0.005)
    exp_tail = NFRAMES - (cut_f + 1)

    print(f"Frames decoded : {n_dec} (expected {NFRAMES}, duration {DUR:.3f}s)")
    print(f"Early blacks   : {early_blacks} (expected 0)")
    print(f"Tail blacks    : {tail_blacks} (expected {exp_tail})")
    assert n_dec == NFRAMES, f"Expected {NFRAMES} frames, got {n_dec}"
    assert early_blacks == 0, f"Unexpected early black frames: {early_blacks}"
    assert tail_blacks >= exp_tail - 1, f"Missing tail black frames: {tail_blacks}"

    for cls in shots.SHOTS:
        f0 = int(round(cls.T0 * FPS))
        f1 = min(int(round(cls.T1 * FPS)), cut_f)
        sl = lums[f0:f1]
        srb = r_minus_b[f0:f1]
        print(f"  {cls.__name__:6s} | frames={f1 - f0:3d} [{f0:04d}..{f1 - 1:04d}] | lum={min(sl):.3f}..{max(sl):.3f} | R-B={np.mean(srb):+.3f}")

    # Verify Golden-Hour -> Indigo-Twilight color arc!
    act1_rb = float(np.mean(r_minus_b[0:420]))
    act3_rb = float(np.mean(r_minus_b[1164:cut_f]))
    print(f"  Color arc check: Act I R-B = {act1_rb:+.3f} (warm gold) -> Act III R-B = {act3_rb:+.3f} (cool twilight)")
    assert act1_rb > act3_rb + 0.04, "Expected warm-to-cool sunset progression across Acts I -> III!"


def qc_audio(wav_path="last_stop.wav"):
    print(f"=== AUDIO QC: {os.path.abspath(wav_path)} ===")
    with wave.open(wav_path, "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)

    dur = n / float(sr)
    sig = np.frombuffer(raw, dtype=np.int16).reshape(n, ch).astype(np.float32) / 32768.0
    diff_rms = float(np.sqrt(np.mean((sig[:, 0] - sig[:, 1]) ** 2)))

    # Score hard-cut check around 54.20s
    i_pre0, i_pre1 = int(49.0 * sr), int(54.0 * sr)
    i_post0, i_post1 = int(54.7 * sr), int(58.5 * sr)
    rms_pre = float(np.sqrt(np.mean(sig[i_pre0:i_pre1] ** 2)))
    rms_post = float(np.sqrt(np.mean(sig[i_post0:i_post1] ** 2)))

    # Silence check after CUT_TO_BLACK_T (58.80s)
    i_sil = int((CUT_TO_BLACK_T + 0.02) * sr)
    tail_peak = float(np.max(np.abs(sig[i_sil:])))

    print(f"Format         : {sr} Hz, {ch} channels, {dur:.3f}s")
    print(f"Stereo width   : L-R RMS diff = {diff_rms:.4f}")
    print(f"54.2s Score Cut: RMS pre-reset = {rms_pre:.4f} -> post-reset wind = {rms_post:.4f}")
    print(f"58.8s Silence  : peak after {CUT_TO_BLACK_T:.2f}s = {tail_peak:.6f} (expected 0.000000)")

    assert ch == 2 and sr == 44100 and abs(dur - DUR) < 0.01
    assert diff_rms > 0.015, "Audio lacks true stereo separation!"
    assert rms_pre > rms_post * 2.2, "Score did not drop cleanly at 54.20s semaphore reset!"
    assert tail_peak == 0.0, f"Non-zero audio after cut to black: {tail_peak}"


if __name__ == "__main__":
    base = os.path.dirname(os.path.abspath(__file__))
    os.chdir(base)
    qc_video()
    qc_audio()
    print("ALL 14-SHOT VIDEO & 60s AUDIO QC GATES PASSED.")
