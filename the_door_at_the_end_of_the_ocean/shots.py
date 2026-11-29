"""
shots.py — Eight-shot cinematic storyboard, camera choreography, character performance,
locomotion integration, and footstep water-ripple events for THE DOOR AT THE END OF THE OCEAN.

Timeline:
  SHOT 01 (00:00–00:07): An Endless Place          (frames    0..167)
  SHOT 02 (00:07–00:14): Something in the Distance (frames  168..335)
  SHOT 03 (00:14–00:22): The Journey               (frames  336..527)
  SHOT 04 (00:22–00:30): The Door                  (frames  528..719)
  SHOT 05 (00:30–00:39): The Other Side            (frames  720..935)
  SHOT 06 (00:39–00:47): The Recognition           (frames  936..1127)
  SHOT 07 (00:47–00:55): The Memory Disappears     (frames 1128..1319)
  SHOT 08 (00:55–01:00): The Paper Boat            (frames 1320..1439)
"""
import math
import numpy as np
from core import clamp, clampf, lerp, smooth, smoother, seg, kf, tn
from camera import Camera, cam_from_keys
from door import handle_world_pos

SHOT_BOUNDS = [
    (1, "AN ENDLESS PLACE", 0.0, 7.0),
    (2, "SOMETHING IN THE DISTANCE", 7.0, 14.0),
    (3, "THE JOURNEY", 14.0, 22.0),
    (4, "THE DOOR", 22.0, 30.0),
    (5, "THE OTHER SIDE", 30.0, 39.0),
    (6, "THE RECOGNITION", 39.0, 47.0),
    (7, "THE MEMORY DISAPPEARS", 47.0, 55.0),
    (8, "THE PAPER BOAT", 55.0, 60.0),
]


def shot_index_at(t):
    for idx, _, t0, t1 in SHOT_BOUNDS:
        if t < t1:
            return idx
    return 8


# ------------------------------------------------------------------ Deterministic Locomotion & Footsteps
def _walk_speed(t):
    """Protagonist forward walking speed (m/s) along +Z toward the door at Z = 0."""
    # Shot 01 (0..7s) into Shot 02 (7..10.6s): walks steadily, then slows to a stop as he spots the door
    if t < 10.8:
        v = 0.92 * (1.0 - seg(t, 9.2, 10.6))
        # Subtle organic cadence variation
        v *= (1.0 + 0.06 * math.sin(0.9 * t))
        return float(v)
    # Shot 02 hold (10.8..13.8s): standing still, looking at the distant door
    if t < 13.8:
        return 0.0
    # Shot 03 (13.8..22.0s) into Shot 04 (22.0..23.3s): resumes walking toward the door, stops right in front
    if t < 23.4:
        accel = seg(t, 13.8, 14.4)
        decel = 1.0 - seg(t, 22.1, 23.25)
        v = 1.34 * accel * decel * (1.0 + 0.05 * math.sin(1.2 * t + 0.7))
        return float(v)
    return 0.0


_DT = 1.0 / 480.0
_T_GRID = np.arange(0.0, 60.0 + _DT, _DT)
_V_GRID = np.array([_walk_speed(float(tt)) for tt in _T_GRID], dtype=np.float64)
_Z_GRID = np.zeros_like(_T_GRID)
_PHI_GRID = np.zeros_like(_T_GRID)

# Integrate Z position so that at t = 23.3s the man arrives cleanly at Z = -0.68m in front of the door
_z_acc = -21.85
_phi_acc = 0.0
FOOTSTEP_EVENTS = []  # (t_step, fx, fz, strength)
_last_step_half = -1

for _i, (_tt, _vv) in enumerate(zip(_T_GRID, _V_GRID)):
    _z_acc += _vv * _DT
    _Z_GRID[_i] = _z_acc
    if _vv > 0.04:
        stride_len = 1.22 * ((_vv / 1.1) ** 0.45)
        omega = 2.0 * math.pi * _vv / max(stride_len, 0.35)
        _phi_acc += omega * _DT
    _PHI_GRID[_i] = _phi_acc

    # Detect each half-cycle foot strike (left/right foot contact with water)
    half_idx = int(math.floor((_phi_acc + 0.35) / math.pi))
    if half_idx > _last_step_half and _vv > 0.08:
        _last_step_half = half_idx
        side = 1.0 if (half_idx % 2 == 0) else -1.0
        fx = side * 0.10
        fz = _z_acc + 0.14
        amp = clampf(_vv / 1.15, 0.45, 1.0)
        FOOTSTEP_EVENTS.append((float(_tt), float(fx), float(fz), float(amp)))

# Shift _Z_GRID so final arrival at t=23.4s is exactly Z = -0.68m
_z_end_offset = -0.68 - float(_Z_GRID[-1])
_Z_GRID += _z_end_offset
FOOTSTEP_EVENTS = [(ts, fx, fz + _z_end_offset, amp) for (ts, fx, fz, amp) in FOOTSTEP_EVENTS]

# Add subtle movement ripple events when he shifts weight in Shots 04, 07, and kneels in Shot 08
FOOTSTEP_EVENTS.extend([
    (24.2, 0.08, -0.64, 0.55),
    (27.4, -0.09, -0.66, 0.50),
    (44.5, 0.06, -0.56, 0.48),
    (55.9, 0.18, -0.58, 0.72),
    (56.7, 0.32, -0.42, 0.85),
])


def sample_locomotion(t):
    v = float(np.interp(t, _T_GRID, _V_GRID))
    z = float(np.interp(t, _T_GRID, _Z_GRID))
    phi = float(np.interp(t, _T_GRID, _PHI_GRID))
    return v, z, phi


# ------------------------------------------------------------------ Door & Paper Boat State
def door_state_at(t):
    """Returns (open_angle_rad, handle_turn_01, room_glow_01) at time t."""
    # Shot 04: fingers close around handle at 26.3s, turn handle 26.6..27.5s, door opens 27.3..29.8s
    handle_turn = seg(t, 26.4, 27.3) * (1.0 - seg(t, 28.6, 29.5))
    open_angle = 1.28 * seg(t, 27.25, 29.85)  # opens to ~73 degrees and stays open

    # Warm golden room glow spills out as door opens in Shot 04..06, then fades during Shot 07 dissolution
    glow_in = seg(t, 27.3, 29.6)
    glow_out = 1.0 - seg(t, 47.4, 53.6)
    room_glow = float(glow_in * glow_out)
    return float(open_angle), float(handle_turn), room_glow


def floating_boat_pos_at(t):
    """
    In Shot 08, at t = 56.40s the man places his paper boat onto the water surface.
    Returns None for t < 56.40s, or (bx, bz, yaw, pitch, roll) for t >= 56.40s.
    """
    if t < 56.40:
        return None
    dt = t - 56.40
    # Starts near the man's kneeling hand in front/side of the door and drifts across the open sunlit water toward the horizon
    bx = 0.68 + 0.42 * dt + 0.025 * math.sin(t * 2.1)
    bz = -1.15 + 0.42 * (dt ** 1.10)
    yaw = 0.48 + 0.08 * math.sin(t * 1.4)
    pitch = 0.06 * math.sin(t * 3.8)
    roll = 0.08 * math.cos(t * 3.1)
    return (float(bx), float(bz), float(yaw), float(pitch), float(roll))


# ------------------------------------------------------------------ Character A (The Man) Performance
def man_pose_at(t):
    v, z_walk, phi = sample_locomotion(t)
    walk_amp = clampf((v / 1.15) ** 0.65, 0.0, 1.15) if v > 0.04 else 0.0

    # Subtle lateral shift in Shots 04, 05, 06, 07, 08 for clean framing with the doorway
    x_pos = float(kf(t, [
        (0.0, 0.0),
        (21.9, 0.0),
        (23.2, -0.20),  # Shot 04: stand slightly left of center so right hand reaches across to handle
        (29.9, -0.22),
        (30.1, -0.44),  # Shot 05 OTS: frame man on left edge so open doorway & child are 100% unobstructed
        (38.9, -0.44),
        (39.1, -0.36),  # Shot 06 profile close-up: left of threshold, turned in profile
        (47.0, -0.38),  # Shot 07 pullback
        (53.5, -0.34),
        (54.8, -0.12),
        (55.1, 0.22),   # Shot 08 wide: standing beside the open doorway
        (60.0, 0.22),
    ]))
    x_pos += 0.016 * walk_amp * math.cos(phi)

    z_pos = z_walk
    if t >= 30.0:
        z_pos = float(kf(t, [
            (30.0, -0.62),
            (38.9, -0.62),
            (39.1, -0.46),
            (47.0, -0.48),
            (54.8, -0.58),
            (55.0, -0.62),
            (60.0, -0.62),
        ]))

    # Body yaw (0 = facing +Z; in Shot 06 turned ~52 deg right so his facial profile & hands are clearly seen)
    yaw = float(kf(t, [
        (0.0, 0.0),
        (22.0, 0.0),
        (23.5, 0.18),
        (29.9, 0.18),
        (30.2, 0.22),
        (38.9, 0.22),
        (39.2, 0.92),
        (46.8, 0.84),
        (47.2, 0.52),
        (53.0, 0.35),
        (54.8, 0.08),
        (55.2, 0.25),
        (60.0, 0.15),
    ]))

    # Head yaw & pitch (subtle movements, looking at door, looking at child, looking down at paper boat in Shot 06 & 08)
    head_yaw = float(kf(t, [
        (0.0, 0.0),
        (9.5, 0.0),
        (11.0, 0.04),
        (14.0, 0.0),
        (23.5, 0.0),
        (25.0, 0.08),   # looking at door handle
        (28.5, 0.0),    # looking into opening room
        (39.0, 0.12),   # Shot 06: looking at child
        (40.8, 0.12),
        (41.5, -0.18),  # glances toward paper boat in his left hand
        (42.8, -0.18),
        (43.5, 0.14),   # looks back up at the child
        (54.8, 0.08),
        (55.4, 0.18),   # Shot 08: looks down at paper boat
        (57.5, 0.05),   # watches boat drift toward horizon
        (60.0, 0.05),
    ])) + 0.018 * tn(t, 1.1)

    head_pitch = float(kf(t, [
        (0.0, 0.04),
        (10.5, -0.02),  # lifts gaze toward distant door
        (14.0, 0.02),
        (23.5, 0.02),
        (24.8, 0.18),   # looks down slightly at handle during hesitation
        (26.5, 0.14),
        (28.2, 0.02),   # looks into room
        (39.0, 0.04),   # looking at seated child
        (40.8, 0.04),
        (41.5, 0.34),   # looks down at the paper boat in his hand
        (42.8, 0.34),
        (43.6, 0.04),   # looks back at the child
        (53.0, 0.06),
        (54.5, 0.18),   # quiet loss after room disappears
        (55.5, 0.32),   # looking down to place paper boat on water
        (57.2, 0.12),
        (58.5, 0.02),   # gazing out toward horizon
        (60.0, 0.02),
    ])) + 0.012 * tn(t, 2.3)

    # Right hand reaching:
    # 1. Shot 04 (23.6..29.8s): approaches door handle, hesitates at 25.0..26.2s, then grasps & opens door
    # 2. Shot 06 & 07 (44.0..53.8s): slowly reaches toward the child across the threshold, lowers hand as room vanishes
    reach_door = (
        0.72 * seg(t, 23.6, 25.0)
        + 0.28 * seg(t, 26.1, 26.8)
    ) * (1.0 - seg(t, 29.4, 30.2))

    reach_child = seg(t, 44.0, 46.8) * (1.0 - seg(t, 52.8, 54.6))
    reach_r = max(reach_door, reach_child)

    open_angle, _, _ = door_state_at(t)
    if t < 31.0:
        h_pos = handle_world_pos(open_angle)
        # During hesitation (25.0..26.1s), hand hovers 6cm in front of the handle before closing onto it
        hover_off = np.array([-0.03, 0.02, -0.065]) * (1.0 - seg(t, 26.0, 26.7))
        reach_target = h_pos + hover_off
    else:
        # Reaching across the doorway threshold toward the child
        reach_target = np.array([-0.12, 1.06, 0.18 + 0.22 * seg(t, 47.0, 50.5)], dtype=np.float64)

    # Finger curl on right hand: open while approaching/hesitating, closes around handle at 26.4s, gently open when reaching to child
    finger_curl_r = float(kf(t, [
        (0.0, 0.45),
        (23.8, 0.45),
        (25.0, 0.18),   # fingers open in hesitation near handle
        (26.1, 0.18),
        (26.8, 0.85),   # fingers close around handle
        (29.5, 0.80),
        (30.5, 0.45),
        (44.0, 0.45),
        (46.2, 0.12),   # open reaching hand toward child
        (51.8, 0.15),
        (54.2, 0.55),   # gently closes/lowers as child disappears
        (60.0, 0.45),
    ]))

    # Left hand lifting slightly when he looks down at the paper boat in Shot 06 (41.0..43.2s) and Shot 08 (55.0..56.6s)
    look_boat = (
        seg(t, 40.9, 41.6) * (1.0 - seg(t, 42.8, 43.6))
        + seg(t, 55.1, 56.2) * (1.0 - seg(t, 56.6, 57.2))
    )

    # Slight crouch in Shot 06 so man's profile face aligns with child's eye level; full kneel in Shot 08 to place boat
    crouch_s6 = 0.34 * seg(t, 38.9, 39.3) * (1.0 - seg(t, 46.8, 47.2))
    kneel_s8 = seg(t, 55.45, 56.35) * (1.0 - seg(t, 56.65, 57.75))
    kneel = max(crouch_s6, kneel_s8)
    has_boat = (t < 56.40)

    lean = float(kf(t, [
        (0.0, 0.04),
        (25.0, 0.07),
        (30.0, 0.03),
        (44.0, 0.04),
        (48.5, 0.11),   # leans forward slightly as room begins dissolving
        (54.0, 0.04),
        (60.0, 0.03),
    ]))

    return {
        "root": (x_pos, z_pos),
        "yaw": yaw,
        "walk_amp": walk_amp,
        "phase": phi,
        "lean": lean,
        "kneel": float(kneel),
        "head_yaw": head_yaw,
        "head_pitch": head_pitch,
        "reach_r": float(reach_r),
        "reach_target": reach_target,
        "finger_curl_r": finger_curl_r,
        "look_boat": float(look_boat),
        "has_boat": has_boat,
        "eye_open": float(kf(t, [(0.0, 0.88), (35.0, 0.96), (41.5, 0.82), (43.5, 0.98), (53.5, 0.78), (60.0, 0.85)])),
    }


# ------------------------------------------------------------------ Character B (The Child) Performance
def child_pose_at(t):
    """
    In Shot 05 (30..39s): child sits at wooden table folding a paper boat (30..34.8s),
    then pauses and looks up at the older man (34.8..39s).
    In Shot 06 (39..47s): child places his paper boat on the table (41.5..43.8s) and looks warmly at the man.
    """
    # Head pitch: +0.34 = looking down at paper boat on table; -0.06 = looking up at the standing man
    head_pitch = float(kf(t, [
        (0.0, 0.34),
        (34.5, 0.34),
        (36.4, -0.06),  # looks up at the man in the doorway
        (41.2, -0.05),
        (42.2, 0.18),   # glances at table as he sets the boat down
        (43.5, -0.06),  # looks back at the man
        (60.0, -0.06),
    ]))
    head_yaw = float(kf(t, [
        (0.0, -0.08),
        (34.5, -0.06),
        (36.4, 0.14),   # turns gaze directly toward the doorway
        (60.0, 0.14),
    ]))
    place_boat = seg(t, 41.4, 43.6)
    fold_phase = t if t < 34.8 else 34.8
    return {
        "yaw": -2.82,
        "head_yaw": head_yaw,
        "head_pitch": head_pitch,
        "fold_phase": fold_phase,
        "place_boat": float(place_boat),
    }


# ------------------------------------------------------------------ Eight-Shot Camera Direction
def camera_at(t):
    """
    Returns the 3D `Camera` for global time `t` in [0.0, 60.0), executing the
    eight-shot storyboard with deliberate framing, scale, and controlled movement.
    """
    v, z_man, _ = sample_locomotion(t)

    # SHOT 01 — AN ENDLESS PLACE (00:00–00:07)
    # Extreme wide composition. Slow cinematic forward movement. Enormous sky and shallow ocean.
    if t < 7.0:
        u = seg(t, 0.0, 7.0, ease_fn=lambda x: 0.35 * smoother(x) + 0.65 * x)
        eye = lerp(np.array([-1.65, 2.35, -31.8]), np.array([-1.25, 2.05, -26.4]), u)
        target = lerp(np.array([0.0, 1.35, -12.0]), np.array([0.0, 1.25, -8.0]), u)
        return Camera(eye, target, fov_deg=47.0)

    # SHOT 02 — SOMETHING IN THE DISTANCE (00:07–00:14)
    # Medium-wide composition. Controlled push-in past the man to reveal the solitary wooden door in the distance.
    if t < 14.0:
        u = seg(t, 7.0, 14.0)
        eye = lerp(np.array([0.78, 1.32, -18.2]), np.array([0.52, 1.24, -15.4]), u)
        target = lerp(np.array([-0.08, 1.12, -3.5]), np.array([0.0, 1.08, 0.0]), u)
        fov = lerp(35.0, 30.0, u)
        return Camera(eye, target, fov_deg=fov)

    # SHOT 03 — THE JOURNEY (00:14–00:22)
    # Side-tracking shot gliding alongside the man as he walks toward the door; footsteps ripple, coat billows, door grows.
    if t < 22.0:
        u = seg(t, 14.0, 22.0, ease_fn=lambda x: 0.25 * smoother(x) + 0.75 * x)
        eye = np.array([
            lerp(-2.55, -2.05, u),
            lerp(1.08, 1.04, u),
            z_man - lerp(1.35, 1.15, u),
        ])
        target = np.array([
            0.0,
            lerp(0.96, 1.02, u),
            z_man + lerp(1.15, 1.45, u),
        ])
        return Camera(eye, target, fov_deg=40.0)

    # SHOT 04 — THE DOOR (00:22–00:30)
    # Low-angle medium shot from the handle side (+X): man on right, handle & opening doorway unobstructed on left-center.
    if t < 30.0:
        u = seg(t, 22.0, 30.0)
        eye = lerp(np.array([0.54, 0.90, -2.25]), np.array([0.36, 0.98, -1.68]), u)
        target = lerp(np.array([0.04, 1.12, 0.0]), np.array([0.06, 1.06, 0.55]), u)
        fov = lerp(37.0, 33.0, u)
        return Camera(eye, target, fov_deg=fov)

    # SHOT 05 — THE OTHER SIDE (00:30–00:39)
    # Over-the-shoulder composition: man on right silhouette edge, warm sunlit room and child folding paper boat in center-left.
    if t < 39.0:
        u = seg(t, 30.0, 39.0)
        eye = lerp(np.array([-0.08, 1.34, -1.48]), np.array([-0.05, 1.30, -1.16]), u)
        target = lerp(np.array([-0.02, 0.96, 1.75]), np.array([0.00, 0.94, 1.85]), u)
        fov = lerp(35.0, 31.5, u)
        return Camera(eye, target, fov_deg=fov)

    # SHOT 06 — THE RECOGNITION (00:39–00:47)
    # Close-up / intimate medium-close profile composition with gentle push-in:
    # Framing the older man's profile head & paper boat on right, and the child at the table on left.
    if t < 47.0:
        u = seg(t, 39.0, 47.0)
        eye = lerp(np.array([0.16, 1.36, -1.62]), np.array([0.12, 1.34, -1.42]), u)
        target = lerp(np.array([-0.14, 1.18, 0.45]), np.array([-0.12, 1.16, 0.65]), u)
        fov = lerp(35.0, 31.5, u)
        return Camera(eye, target, fov_deg=fov)

    # SHOT 07 — THE MEMORY DISAPPEARS (00:47–00:55)
    # Slow controlled pullback maintaining spatial continuity as the room dissolves into ocean ripples and reflections.
    if t < 55.0:
        u = seg(t, 47.0, 55.0)
        eye = lerp(np.array([0.14, 1.34, -1.35]), np.array([0.04, 1.36, -2.95]), u)
        target = lerp(np.array([-0.08, 1.06, 0.85]), np.array([0.0, 1.02, 0.15]), u)
        fov = lerp(34.0, 39.0, u)
        return Camera(eye, target, fov_deg=fov)

    # SHOT 08 — THE PAPER BOAT (00:55–01:00)
    # Rising crane pullback: man places paper boat on water; boat drifts toward horizon; isolated door & man.
    u = seg(t, 55.0, 59.6)
    eye = lerp(np.array([0.92, 1.05, -2.45]), np.array([1.75, 2.85, -6.20]), u)
    target = lerp(np.array([0.35, 0.48, -0.45]), np.array([0.48, 0.38, 0.45]), u)
    fov = lerp(39.0, 44.0, u)
    return Camera(eye, target, fov_deg=fov)
