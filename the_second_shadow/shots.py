"""shots.py - global timeline: protagonist performance, independent shadow state machine,
seven-shot camera plan and lamp flicker.  All functions are deterministic functions of time."""
import math
import numpy as np
from core import kf, seg, smooth, smoother, tn, lerp, clamp, FPS, NFRAMES
from camera import Camera, cam_from_keys

# ------------------------------------------------------------------ layout constants
STOP = np.array([-0.45, -2.90])                 # where he halts, (x, z)
DIR_C = np.array([0.38, -0.925]); DIR_C /= np.linalg.norm(DIR_C)
YAW_AWAY = math.atan2(DIR_C[0], DIR_C[1]) - 2 * math.pi   # facing the way he leaves (-3.27)
SHOT_CUTS = [0.0, 3.0, 5.0, 8.0, 11.0, 14.0, 17.0, 20.0]
BLACK_AT = 19.58                                 # cut to black


def ease_soft(x):
    x = clamp(x)
    return 0.4 * smoother(x) + 0.6 * x


# ------------------------------------------------------------------ locomotion integration
def _speed(t):
    v = 0.0
    if t < 4.35:
        v = 1.30
    elif t < 5.05:
        v = 1.30 * (1 - smooth((t - 4.35) / 0.70))
    if 11.95 <= t < 14.3:
        v = 2.05 * seg(t, 11.95, 12.55) * (1 - seg(t, 13.4, 14.3))
    return v


def _bump(t, a, b, fade=0.18):
    return float(smooth((t - a) / fade) * (1 - smooth((t - (b - fade)) / fade)))


def _pivot(t):
    return max(_bump(t, 11.5, 12.1), _bump(t, 14.5, 15.6, 0.25))


_DT = 1.0 / 960
_T = np.arange(0, 20.0 + _DT, _DT)
_V = np.array([_speed(t) for t in _T])
_S = np.cumsum(_V) * _DT
_PHI = np.zeros_like(_T)
_acc = 0.0
for _i, (_t, _v) in enumerate(zip(_T, _V)):
    stride = 1.48 * (max(_v, 0.3) / 1.3) ** 0.6
    om = 2 * math.pi * _v / stride + 2 * math.pi * 1.5 * _pivot(_t)
    _acc += om * _DT
    _PHI[_i] = _acc
S_A = float(_S[int(5.1 / _DT)])


def _samp(arr, t):
    return float(np.interp(t, _T, arr))


# ------------------------------------------------------------------ protagonist performance
IDLE_R = np.array([0.04, 0.06, 0.20])
IDLE_L = np.array([0.04, 0.06, 0.22])
RAISED = np.array([1.36, 0.10, 0.45])


def pose_at(t):
    t = float(t)
    v = _samp(_V, t)
    s = _samp(_S, t)
    phi = _samp(_PHI, t)
    pv = _pivot(t)
    A = min(1.4, (v / 1.3) ** 0.6) * float(smooth(v / 0.25)) if v > 0.0 else 0.0
    A = max(A, 0.42 * pv)
    # --- root path
    if t < 11.9:
        z = STOP[1] - (S_A - s)
        x = STOP[0] + 0.012 * math.sin(2.1 * t)
    else:
        d = (s - S_A) * DIR_C
        x, z = STOP[0] + d[0], STOP[1] + d[1]
    yaw = float(kf(t, [(0, 0.0), (11.5, 0.0), (12.12, YAW_AWAY), (14.45, YAW_AWAY), (15.6, -0.03)]))
    # --- head performance (relative to chest; +yaw = toward his right, +pitch = looking down)
    hyaw = float(kf(t, [(0, 0.0), (5.3, 0.0), (5.9, 0.28), (6.7, 0.62), (8.0, 0.55), (9.4, 0.82), (10.15, 0.88),
                        (10.5, 0.70), (10.9, 1.28), (11.25, 1.22), (11.5, 0.55), (12.0, 0.0), (12.6, 0.0),
                        (13.1, -1.15), (13.6, -1.1), (13.95, 0.0), (15.6, 0.0)]))
    hpit = float(kf(t, [(0, 0.05), (5.3, 0.02), (5.9, 0.22), (6.7, 0.52), (9.6, 0.56), (10.4, 0.30), (10.9, -0.06),
                        (11.25, -0.10), (11.5, 0.42), (12.0, 0.0), (14.2, 0.04), (15.6, 0.02)]))
    hrol = 0.04 * tn(t, 3.0) + float(kf(t, [(0, 0), (10.5, 0.0), (10.95, -0.10), (11.6, 0.0)]))
    hyaw += 0.025 * tn(t, 1.0)
    hpit += 0.02 * tn(t, 2.0)
    # --- expression
    brow = float(kf(t, [(0, 0), (10.2, 0), (10.7, 0.95), (11.5, 0.7), (12.5, 0.3), (14.4, 0.85), (15.6, 0.95)]))
    eyes = float(kf(t, [(0, 0.80), (10.2, 0.85), (10.7, 1.3), (11.6, 1.1), (12.5, 0.95), (14.4, 1.2)]))
    mouth = float(kf(t, [(0, 0), (10.3, 0), (10.8, 0.40), (11.4, 0.12), (14.5, 0.32)]))
    furrow = float(kf(t, [(0, 0), (10.6, 0), (11.4, 0.6), (12.5, 0.3), (14.5, 0.55)]))
    gaze = (0.0, float(kf(t, [(0, 0), (6.0, 0), (6.8, 0.8), (10.3, 0.8), (10.9, -0.2), (11.4, 0.8), (12.0, 0.0)])))
    # --- torso
    lean = 0.035 * A + float(kf(t, [(0, 0.02), (10.2, 0.02), (10.65, -0.07), (11.4, 0.02), (14.4, 0.05), (15.6, 0.0)]))
    twist = 0.075 * A * math.sin(phi) + float(kf(t, [(0, 0), (12.6, 0), (13.1, -0.28), (13.7, -0.25), (14.0, 0)]))
    shrug = float(kf(t, [(0, 0), (10.4, 0), (10.8, 0.022), (11.5, 0.016), (14.5, 0.02)]))
    breath = math.sin(2 * math.pi * 0.27 * t)
    sway = 0.012 * tn(t, 5.0) * (1 - A)
    # --- arms
    swing = 0.62 * A
    up = float(seg(t, 8.45, 9.4) - seg(t, 9.95, 10.6))
    tense = float(seg(t, 10.35, 10.9))
    fistR = tense * 0.85 * (1 - up)
    fistL = tense * 0.9
    tens_base = np.array([0.06, 0.15, 0.50])
    aR = lerp(IDLE_R, tens_base, tense * (1 - up)) if True else IDLE_R
    aR = aR + (RAISED - aR) * up
    aR = aR + np.array([-swing * math.sin(phi) * 0.8, 0.0, 0.25 * A + 0.25 * A * max(0, math.sin(phi))])
    aL = lerp(IDLE_L, tens_base, tense)
    aL = aL + np.array([swing * math.sin(phi) * 0.8, 0.0, 0.25 * A + 0.25 * A * max(0, -math.sin(phi))])
    tremble = 0.012 * tense * math.sin(2 * math.pi * 7.3 * t)
    aR = aR + np.array([tremble, 0, 0]) * (1 - up)
    aL = aL + np.array([-tremble, 0, 0])
    return dict(root=np.array([x, z]), yaw=yaw, A=A, phase=phi, lean=lean, twist=twist, sway=sway,
                breath=breath, shrug=shrug, head=(hyaw, hpit, hrol), aR=tuple(aR), aL=tuple(aL),
                fistR=fistR, fistL=fistL, neck_ext=0.0,
                expr=dict(brow=brow, eyes=eyes, mouth=mouth, furrow=furrow, gaze=gaze))


# ------------------------------------------------------------------ the shadow's own clock
def shadow_times(t):
    """Independent time-warps for every part of the shadow.  Identical to real time until
    ~4.4 s (perfect sync), then the shadow lags, hesitates and finally acts alone."""
    t_root = min(t, 11.5)
    t_body = t - 0.22 * seg(t, 4.6, 5.4)
    t_legs = t - 0.50 * smooth((t - 4.3) / 0.45)
    t_legs = min(t_legs, 11.5)
    # right arm: mirrors the raise a touch late, hesitates on the way down, then lowers very slowly
    if t < 8.45:
        t_arm = t
    elif t < 10.0:
        t_arm = t - 0.16 * seg(t, 8.45, 9.2)
    else:
        hold_until = 10.55
        t_arm_hold = 10.0 - 0.16
        if t < hold_until:
            t_arm = t_arm_hold
        else:
            t_arm = t_arm_hold + 0.42 * (t - hold_until)
        t_arm = min(t_arm, 11.4)
    return t_root, t_body, t_legs, t_arm


def shadow_lift(t):
    return float(seg(t, 14.35, 16.3))


def shadow_head_progress(t):
    keys = [(15.80, 0.0), (16.7, 0.17), (17.6, 0.50), (18.5, 0.90), (18.58, 0.90), (18.86, 1.0), (19.6, 1.035)]
    if t < keys[0][0]:
        return 0.0
    return float(kf(t, keys, ease=lambda x: x))


def shadow_pose(t, cam_eye=None):
    t_root, t_body, t_legs, t_arm = shadow_times(t)
    base = dict(pose_at(t_body))
    legs = pose_at(t_legs)
    arm = pose_at(t_arm)
    root = pose_at(t_root)
    base["A"], base["phase"] = legs["A"], legs["phase"]
    base["root"] = root["root"]
    base["yaw"] = 0.0
    base["aR"], base["fistR"] = arm["aR"], arm["fistR"]
    base["aL"] = legs["aL"]
    base["fistL"] = 0.0
    base["shrug"] = 0.0
    # head: mimics with a delay, then drifts to a neutral upright stance on its own, then turns alone
    th = t - 0.45 * seg(t, 5.5, 6.0)
    th = min(th, 11.45)
    hh = pose_at(th)["head"]
    rel = float(seg(t, 13.6, 15.2))
    hy, hp_, hr_ = hh
    hy, hp_, hr_ = hy * (1 - rel), hp_ * (1 - rel) + 0.0 * rel, hr_ * (1 - rel)
    base["breath"] = math.sin(2 * math.pi * 0.21 * t + 1.0) * seg(t, 11.5, 14.0)
    sl = shadow_lift(t)
    p = shadow_head_progress(t)
    if p > 0 and cam_eye is not None:
        # direction from the head to the lens, expressed in the shadow's own forward/right frame
        hc = np.array([base["root"][0], 1.6, base["root"][1]])
        d = np.asarray(cam_eye) - hc
        d[1] = 0
        d /= np.linalg.norm(d)
        fwd = np.array([0, 0, 1.0]); right = np.array([-1.0, 0, 0])
        yaw_cam = math.atan2(d @ right, d @ fwd)
        hy = hy * (1 - p) + (yaw_cam * 1.0) * p
        hp_ = hp_ * (1 - p) - 0.10 * p
        hr_ = hr_ * (1 - p) + 0.17 * p
        base["neck_ext"] = 0.04 * p
        base["lean"] = base["lean"] * (1 - p) - 0.02 * p
    base["head"] = (hy, hp_, hr_)
    base["sway"] = 0.01 * tn(t, 9.0) * sl
    return base


# ------------------------------------------------------------------ lamp
def lamp_flicker(t):
    f = 1.0 + 0.018 * math.sin(2 * math.pi * 7.1 * t) * 0.5 + 0.012 * tn(t * 9, 4.0)
    for (c, w, d) in ((2.20, 0.10, 0.12), (7.45, 0.12, 0.30), (12.95, 0.10, 0.22), (15.05, 0.08, 0.10)):
        f *= 1 - d * math.exp(-((t - c) / w) ** 2)
    # THE flicker: shot 7
    for (c, w, d) in ((18.60, 0.035, 0.88), (18.70, 0.03, 0.55), (18.82, 0.03, 0.75)):
        f *= 1 - d * math.exp(-((t - c) / w) ** 2)
    return max(f, 0.04)


# ------------------------------------------------------------------ cameras
def shot_index(t):
    for i in range(7):
        if SHOT_CUTS[i] <= t < SHOT_CUTS[i + 1]:
            return i
    return 6


def camera_at(t):
    i = shot_index(t)
    if i == 0:
        keys = [(0.0, (-3.9, 1.50, -24.5), (-0.3, 1.9, 2.0), 36.0), (3.0, (-3.9, 1.50, -20.0), (-0.3, 1.9, 2.0), 36.0)]
    elif i == 1:
        keys = [(3.0, (-8.0, 1.40, -7.4), (-0.9, 1.10, -5.8), 40.0), (5.0, (-8.0, 1.40, -5.0), (-0.9, 1.10, -3.4), 40.0)]
    elif i == 2:
        keys = [(5.0, (-4.2, 0.80, -1.5), (-1.0, 0.25, -3.9), 50.0), (8.0, (-4.0, 0.72, -2.3), (-1.0, 0.30, -4.3), 46.0)]
    elif i == 3:
        keys = [(8.0, (-4.7, 1.50, -0.9), (-1.5, 1.05, -3.5), 48.0), (11.0, (-3.9, 1.42, -1.5), (-1.2, 1.12, -3.3), 42.0)]
    elif i == 4:
        keys = [(11.0, (-8.0, 2.0, -3.0), (-0.45, 0.85, -3.0), 52.0), (14.0, (-8.0, 2.0, -5.4), (-0.45, 0.85, -5.0), 52.0)]
    elif i == 5:
        keys = [(14.0, (-10.0, 1.55, -3.4), (-0.9, 1.60, -3.4), 42.0), (17.0, (-8.4, 1.45, -3.0), (-0.9, 1.62, -3.5), 36.0)]
    else:
        keys = [(17.0, (-4.4, 0.60, -0.3), (-0.3, 1.55, -3.1), 56.0), (20.0, (-4.2, 0.52, -0.5), (-0.2, 1.62, -3.2), 53.0)]
    return cam_from_keys(t, keys, ease=ease_soft)
