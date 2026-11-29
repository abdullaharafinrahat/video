"""
render.py — Per-frame compositor, multiprocess renderer, preview inspection,
and FFmpeg H.264 MP4 encoding for THE DOOR AT THE END OF THE OCEAN.
"""
import os
import sys
import time
import subprocess
import multiprocessing as mp
import numpy as np
import cv2
import imageio_ffmpeg

from core import W, H, FPS, DURATION, NFRAMES, BLACK_AT, cinematic_grade, fbm
from world import build_sky_panoramas
from ocean import render_sky_and_ocean
from door import build_door_texture, draw_door
from transitions import render_portal_and_room
from figures import ManRig, draw_man, draw_paper_boat_3d
from shots import (
    SHOT_BOUNDS,
    shot_index_at,
    FOOTSTEP_EVENTS,
    door_state_at,
    floating_boat_pos_at,
    man_pose_at,
    child_pose_at,
    camera_at,
)


def prewarm_caches():
    """Precomputes all static procedural textures and noise fields before multiprocessing fork."""
    build_sky_panoramas()
    build_door_texture()
    fbm(512, 8, 4, seed=91)
    fbm(256, 8, 4, seed=55)


def render_frame(frame_idx):
    """Renders frame `frame_idx` (0..1439) at 1920x1080 RGB uint8."""
    t = frame_idx / float(FPS)
    if t >= BLACK_AT:
        return np.zeros((H, W, 3), dtype=np.uint8)

    cam = camera_at(t)
    open_angle, handle_turn, room_glow = door_state_at(t)
    m_pose = man_pose_at(t)
    c_pose = child_pose_at(t)
    boat_state = floating_boat_pos_at(t)

    active_steps = [
        ev for ev in FOOTSTEP_EVENTS
        if 0.0 < (t - ev[0]) < 5.2
    ]
    boat_xy = (boat_state[0], boat_state[1]) if boat_state is not None else None

    # 1. Sky dome + multi-frequency ocean surface + reflections + vector ripples
    canvas = render_sky_and_ocean(
        cam,
        t,
        man_pos=m_pose["root"],
        door_open_amt=open_angle / 1.28,
        room_glow_amt=room_glow,
        footsteps=active_steps,
        boat_pos=boat_xy,
        scale=2,
    )

    # 2. Interior room & Shot 07 artistic dissolution visible through the open doorway portal
    if open_angle > 0.015:
        render_portal_and_room(canvas, cam, t, open_angle, c_pose)

    # 3. Depth-sorted 3D wooden doorframe/leaf and Character A (The Man)
    m_rig = ManRig(m_pose, t)
    z_door = float(cam.to_cam(np.array([0.0, 1.0, 0.0]))[2])
    z_man = float(cam.to_cam(m_rig.chest)[2])

    if z_door >= z_man:
        draw_door(canvas, cam, t, open_angle=open_angle, handle_turn=handle_turn, room_glow=room_glow)
        draw_man(canvas, cam, m_rig, t, room_glow=room_glow)
    else:
        draw_man(canvas, cam, m_rig, t, room_glow=room_glow)
        draw_door(canvas, cam, t, open_angle=open_angle, handle_turn=handle_turn, room_glow=room_glow)

    # 4. Floating paper boat on the water surface in Shot 08
    if boat_state is not None:
        bx, bz, byaw, bpitch, broll = boat_state
        draw_paper_boat_3d(
            canvas,
            cam,
            center_3d=(bx, 0.018, bz),
            yaw=byaw,
            pitch=bpitch,
            roll=broll,
            scale=0.30,
            warm_light=0.35,
            t=t,
        )

    # 5. Cinematic post-processing (highlight bloom, act warmth, painterly canvas weave, film grain)
    shot_id = shot_index_at(t)
    bloom_str = 0.34 if shot_id in (4, 5, 6, 7) else 0.24
    warmth = 0.22 if shot_id in (3, 4, 5, 6) else (-0.06 if shot_id == 8 else 0.0)
    return cinematic_grade(canvas, frame_idx, t, bloom_strength=bloom_str, warmth=warmth)


def render_preview_stills(out_dir):
    """
    Renders representative preview frames from all 8 shots (plus key transitions)
    and builds a high-resolution contact sheet for visual quality inspection.
    """
    os.makedirs(out_dir, exist_ok=True)
    prewarm_caches()

    # Representative timestamps across all 8 shots & emotional beats
    sample_times = [
        (1, 3.0, "shot01_endless_ocean.png"),
        (2, 11.2, "shot02_distant_door.png"),
        (3, 18.0, "shot03_the_journey.png"),
        (4, 25.6, "shot04a_hesitation_at_handle.png"),
        (4, 29.0, "shot04b_door_opens_light_spill.png"),
        (5, 33.0, "shot05a_the_other_side_folding.png"),
        (5, 37.2, "shot05b_child_looks_up.png"),
        (6, 41.8, "shot06a_recognition_boat_in_hand.png"),
        (6, 45.8, "shot06b_reaching_toward_child.png"),
        (7, 50.2, "shot07a_memory_dissolving_ripples.png"),
        (7, 54.2, "shot07b_empty_doorway_in_ocean.png"),
        (8, 58.2, "shot08_paper_boat_drifting.png"),
    ]

    saved_paths = []
    frames_rgb = []
    for shot_num, t_sec, fname in sample_times:
        f_idx = int(round(t_sec * FPS))
        t0 = time.time()
        rgb = render_frame(f_idx)
        dt = time.time() - t0
        out_path = os.path.join(out_dir, fname)
        cv2.imwrite(out_path, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        saved_paths.append(out_path)
        frames_rgb.append((shot_num, t_sec, fname, rgb))
        print(f"  [Preview Shot {shot_num:02d} @ {t_sec:05.2f}s | frame {f_idx:04d}] -> {fname} ({dt:.2f}s)", flush=True)

    # Build 4x3 contact sheet
    cols, rows = 4, 3
    tw, th = W // 3, H // 3
    sheet = np.zeros((rows * th, cols * tw, 3), dtype=np.uint8)
    for k, (shot_num, t_sec, fname, rgb) in enumerate(frames_rgb):
        thumb = cv2.resize(rgb, (tw, th), interpolation=cv2.INTER_AREA)
        label = f"SHOT {shot_num:02d} | {t_sec:05.2f}s"
        cv2.putText(thumb, label, (18, th - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (15, 15, 18), 3, cv2.LINE_AA)
        cv2.putText(thumb, label, (18, th - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (242, 236, 224), 1, cv2.LINE_AA)
        r_idx, c_idx = divmod(k, cols)
        sheet[r_idx * th : (r_idx + 1) * th, c_idx * tw : (c_idx + 1) * tw] = thumb

    sheet_path = os.path.join(out_dir, "contact_sheet.png")
    cv2.imwrite(sheet_path, cv2.cvtColor(sheet, cv2.COLOR_RGB2BGR))
    print("  [Contact Sheet] ->", sheet_path, flush=True)
    return saved_paths, sheet_path


def render_full_film(out_mp4_path, wav_path, workers=2):
    """
    Renders all 1440 frames (60.0s @ 24 FPS, 1920x1080) using a multiprocessing pool
    and encodes directly to H.264 MP4 with synchronized stereo AAC audio via FFmpeg.
    """
    prewarm_caches()
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4_path)), exist_ok=True)
    log_path = os.path.join(os.path.dirname(os.path.abspath(out_mp4_path)), "ffmpeg_encode.log")

    cmd = [
        ffmpeg_exe,
        "-y",
        "-f", "rawvideo",
        "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}",
        "-r", str(FPS),
        "-i", "-",
        "-i", wav_path,
        "-map", "0:v:0",
        "-map", "1:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "16",
        "-pix_fmt", "yuv420p",
        "-profile:v", "high",
        "-movflags", "+faststart",
        "-c:a", "aac",
        "-b:a", "192k",
        "-frames:v", str(NFRAMES),
        "-t", f"{DURATION:.2f}",
        out_mp4_path,
    ]

    t_start = time.time()
    print(f"Starting full 1440-frame render ({W}x{H} @ {FPS}fps) on {workers} workers...", flush=True)
    with open(log_path, "w") as log_f:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log_f)
        with mp.Pool(processes=workers) as pool:
            for i, frame_rgb in enumerate(pool.imap(render_frame, range(NFRAMES), chunksize=2)):
                proc.stdin.write(frame_rgb.tobytes())
                if (i + 1) % 48 == 0 or (i + 1) == NFRAMES:
                    elapsed = time.time() - t_start
                    fps_rate = (i + 1) / max(elapsed, 1e-6)
                    eta = (NFRAMES - (i + 1)) / max(fps_rate, 1e-6)
                    print(
                        f"  Frame {i+1:04d}/{NFRAMES} ({(i+1)/FPS:05.1f}s / {DURATION:.0f}s) | "
                        f"{fps_rate:.1f} fps | elapsed {elapsed:.1f}s | ETA {eta:.1f}s",
                        flush=True,
                    )
        proc.stdin.close()
        ret = proc.wait()

    if ret != 0:
        with open(log_path, "r") as lf:
            err_tail = lf.read()[-1500:]
        raise RuntimeError(f"FFmpeg exited with code {ret}:\n{err_tail}")

    total_time = time.time() - t_start
    size_mb = os.path.getsize(out_mp4_path) / (1024.0 * 1024.0)
    print(f"Render complete: {out_mp4_path} ({size_mb:.2f} MB) in {total_time:.1f}s", flush=True)
    return out_mp4_path
