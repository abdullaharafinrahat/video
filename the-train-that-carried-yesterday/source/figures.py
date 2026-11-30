"""figures.py - articulated procedural character rigs (profile + back view), shared face/hair system,
child variant, macro hand/ticket, background passers-by."""
import math
import numpy as np
import cv2
from core import *
from core import _p

SKIN = (216, 170, 138)
SKIN_SH = (160, 112, 92)
COAT = (86, 58, 40)
COAT_D = (52, 34, 24)
COAT_L = (122, 88, 62)
TROUS = (100, 102, 104)
SHOE = (28, 24, 22)
HAIR = (36, 26, 20)
BAG = (74, 66, 44)


def tone(c, amb):
    return tuple(int(clamp(c[i] * amb[i], 0, 255)) for i in range(3))


def rot(px, py, a):
    c, s = math.cos(a), math.sin(a)
    return px * c - py * s, px * s + py * c


# ---------------------------------------------------------------- face / hair
_F = [(0, -1.08), (0.55, -0.97), (0.85, -0.6), (0.88, -0.15), (0.84, 0.25), (0.72, 0.65), (0.4, 0.95), (0, 1.03),
      (-0.4, 0.95), (-0.72, 0.65), (-0.84, 0.25), (-0.88, -0.15), (-0.85, -0.6), (-0.55, -0.97)]
_P = [(0, -1.08), (0.6, -0.92), (0.86, -0.55), (0.88, -0.2), (1.1, 0.15), (0.9, 0.27), (0.9, 0.45), (0.78, 0.62),
      (0.7, 0.92), (0.0, 1.03), (-0.55, 0.8), (-0.9, 0.2), (-0.95, -0.35), (-0.62, -0.9)]
_HO_P = [(0.86, -0.45), (0.9, -0.8), (0.55, -1.12), (0.0, -1.28), (-0.55, -1.15), (-0.95, -0.7), (-1.08, -0.1),
         (-1.0, 0.35), (-0.85, 0.65), (-0.7, 0.5)]
_HO_F = [(0.95, 0.3), (1.0, -0.45), (0.7, -1.08), (0.25, -1.27), (-0.25, -1.27), (-0.7, -1.08), (-1.0, -0.45),
         (-0.95, 0.3), (-0.85, 0.45), (-0.8, 0.2)]
_HI_P = [(-0.6, 0.1), (-0.45, -0.35), (-0.1, -0.7), (0.3, -0.82), (0.65, -0.72), (0.84, -0.5)]
_HI_F = [(-0.75, 0.1), (-0.7, -0.45), (-0.3, -0.75), (0.25, -0.62), (0.65, -0.72), (0.78, -0.4)]
_SP = [hash01(i, 77) for i in range(16)]


def draw_head(img, cx, cy, r, f=1, yaw=1.0, pitch=0.0, expr=None, amb=(1, 1, 1), t=0.0, wind=0.0,
              kind='man', light=1.0, rim=None, blink=0.0):
    """yaw: 1 = profile, 0 = frontal, <0 = turned away (back of head). f = facing sign (+1 right)."""
    e = {'brow': 0.0, 'mouth': 0.0, 'gx': 0.0, 'gy': 0.0, 'open': 1.0}
    if expr:
        e.update(expr)
    child = kind == 'child'
    skin, skin_sh = tone(SKIN, amb), tone(SKIN_SH, amb)
    hair = tone(HAIR if not child else (46, 33, 24), amb)
    ys = clamp(yaw, 0, 1)

    def T(px, py):
        x, y = px * r, py * r
        if pitch:
            x, y = rot(x, y, pitch * f)
        return cx + f * x, cy + y

    if yaw < 0:  # back of head
        a = clamp(-yaw)
        circle(img, cx, cy + r * 0.05, r * 0.82, skin)
        ellipse(img, cx, cy - r * 0.08, r * 1.0, r * 1.12, hair)
        pts = []
        for i in range(9):
            ang = math.pi + i * math.pi / 8
            rr = 1.0 + 0.18 * _SP[i] + wind * 0.05 * math.sin(t * 5 + i)
            pts.append((cx + math.cos(ang) * r * rr * 1.0, cy - r * 0.1 + math.sin(ang) * r * rr * 1.12))
        fill(img, pts + [(cx + r * 0.9, cy + r * 0.3), (cx, cy + r * 0.62), (cx - r * 0.9, cy + r * 0.3)], hair)
        # ears hint
        circle(img, cx - r * 0.98, cy + r * 0.12, r * 0.18, skin)
        circle(img, cx + r * 0.98, cy + r * 0.12, r * 0.18, skin)
        return
    sc = 1.0
    pts = [(_F[i][0] * (1 - ys) + _P[i][0] * ys, _F[i][1] * (1 - ys) + _P[i][1] * ys) for i in range(14)]
    if child:
        pts = [(p[0] * 0.95, p[1] * (0.96 if p[1] > 0 else 1.0)) for p in pts]
        pts[4] = (pts[4][0] - 0.1 * ys, pts[4][1] - 0.04)
    # back skull fill for profile
    fill(img, [T(*p) for p in pts], skin_sh)
    lp = [(p[0] * 0.93 + 0.07 * light * (1 if ys > 0.5 else 0.4), p[1] * 0.95 - 0.02) for p in pts]
    fill(img, [T(*p) for p in lp], skin)
    # neck stub
    # ear
    ex = lerp(-0.95, -0.12, ys ** 3)
    ex_f = ex
    ey = 0.12
    ellipse(img, *T(ex_f, ey), r * 0.17, r * 0.24, skin_sh)
    ellipse(img, *T(ex_f, ey), r * 0.1, r * 0.16, tone((190, 130, 105), amb))
    # features
    eyeY = -0.12 + (0.1 if child else 0.0)
    ew = (0.17 if not child else 0.2) * r
    eh = (0.11 if not child else 0.15) * r * clamp(e['open'] * (1 - blink), 0.05, 1)
    eyes = [(lerp(0.4, 0.56, ys), 1)]
    if ys < 0.8:
        eyes.append((lerp(-0.4, 0.2, ys), 0))
    for ex_, near in eyes:
        px, py = T(ex_ + e['gx'] * 0.05, eyeY)
        wf = 1.0 if near else 0.8 * (1 - ys)
        ellipse(img, px, py, ew * wf * (1 if ys < 0.7 else 0.85), eh, (232, 226, 214))
        ellipse(img, px + e['gx'] * r * 0.06 * f, py + e['gy'] * r * 0.04, ew * 0.5 * wf, eh * 0.95, (34, 24, 20))
        # brow
        bt = e['brow']
        bx0, by0 = T(ex_ - 0.2 * wf, eyeY - 0.28 - bt * 0.04)
        bx1, by1 = T(ex_ + 0.22 * wf, eyeY - 0.28 + bt * 0.1 * (1 if near else -1))
        line(img, (bx0, by0), (bx1, by1), hair, max(1.0, r * 0.07))
        # lid line
        if blink > 0.3:
            line(img, (px - ew, py), (px + ew, py), skin_sh, max(1.0, r * 0.05))
    # nose shading
    nx0, ny0 = T(lerp(0.0, 0.88, ys), 0.0)
    nx1, ny1 = T(lerp(0.05, 1.08, ys), 0.17)
    if ys > 0.2:
        line(img, (nx0 + r * 0.02, ny0 + r * 0.02), (nx1, ny1), skin_sh, max(1.0, r * 0.04), 0.55)
    else:
        line(img, T(0.04, -0.05), T(0.07, 0.2), skin_sh, max(1.0, r * 0.05), 0.5)
    # cheeks (child)
    if child:
        ellipse(img, *T(lerp(0.5, 0.55, ys), 0.32), r * 0.2, r * 0.12, (226, 130, 120), 0.35)
    # mouth
    mx = lerp(0.0, 0.84, ys)
    m = e['mouth']
    mw = 0.26 if ys < 0.7 else 0.14
    p0 = T(mx - mw * (1 - ys * 0.5), 0.52 - m * 0.04)
    pm = T(mx, 0.56 + m * 0.07)
    p1 = T(mx + mw * (1 - ys * 0.3), 0.52 - m * 0.06)
    cv2.polylines(img, [_p(np.array([p0, pm, p1]))], False, tone((110, 62, 56), amb), max(1, int(round(r * 0.06))),
                  cv2.LINE_AA, SH)
    # ---- hair
    ho = [(_HO_F[i][0] * (1 - ys) + _HO_P[i][0] * ys, _HO_F[i][1] * (1 - ys) + _HO_P[i][1] * ys) for i in range(10)]
    hi = [(_HI_F[i][0] * (1 - ys) + _HI_P[i][0] * ys, _HI_F[i][1] * (1 - ys) + _HI_P[i][1] * ys) for i in range(6)]
    out = []
    hs = 0.9 if child else 1.0
    for i, (px, py) in enumerate(ho):
        d = math.hypot(px, py) + 1e-6
        sp = (0.05 + 0.2 * _SP[i]) * (0.55 if child else 1.0)
        fl = wind * 0.25 * math.sin(t * 4.2 + i * 1.7) * (0.4 + 0.6 * (i / 9.0))
        px2 = px * hs + px / d * sp - wind * 0.35 * (0.3 + _SP[i + 3]) * (1 if i > 2 else 0.3) + fl * 0.4
        py2 = py * hs + py / d * sp + fl * 0.3
        out.append((px2, py2))
        if i in (1, 3, 4, 6):  # jagged tuft tips
            out.append((px2 + px / d * 0.16 - wind * 0.25, py2 + py / d * 0.16 + 0.04))
    poly = [T(*p) for p in out] + [T(p[0] * (1 if not child else 1.0), p[1] + (0.05 if child else 0)) for p in hi]
    fill(img, poly, hair)
    # hair highlight
    hl = [T(p[0] * 0.9, p[1] * 0.9 - 0.06) for p in ho[2:5]]
    polyline(img, hl, tone((84, 62, 48), amb), max(1.0, r * 0.05))
    if rim is not None:
        # rim light along forehead/nose
        pr = [T(p[0], p[1]) for p in pts[1:6]]
        polyline(img, pr, rim, max(1.0, r * 0.06))


# ---------------------------------------------------------------- profile man rig
def _leg_angles(phi, amp):
    a = 0.42 * amp * math.sin(phi)
    k = 0.10 + 0.95 * amp * max(0.0, math.cos(phi)) ** 1.4 * 0.75
    return a, k


def man_side(img, x, y, s, pose, t, facing=1, amb=(1, 1, 1), rim=None, wind=0.4, light=1.0):
    """x,y = ground contact between feet (pixels), s = pixels per metre."""
    f = facing
    ph = pose.get('phase')
    amp = pose.get('amp', 1.0)
    L1, L2, Lt = 0.46, 0.46, 0.52
    # legs
    if ph is None:
        lg = [(0.05, 0.04), (-0.07, 0.03)]
    else:
        lg = [_leg_angles(ph, amp), _leg_angles(ph + math.pi, amp)]
    ext = []
    for a, k in lg:
        ext.append(L1 * math.cos(a) + L2 * math.cos(a - k))
    foot_h = 0.085
    hip_y = y - foot_h * s - max(ext) * s + pose.get('crouch', 0.0) * s
    bob = 0.0
    px, py = x, hip_y
    breathe = math.sin(t * 1.9) * 0.004
    lean = pose.get('lean', 0.04 + (0.03 * amp if ph is not None else 0))
    sway = math.sin(t * 0.7) * 0.01 if ph is None else math.sin(ph) * 0.012
    Sx = px + f * math.sin(lean) * Lt * s
    Sy = py - math.cos(lean) * Lt * s * (1 + breathe)
    Sx += f * 0.01 * s
    # coat swing
    swing = 0.0 if ph is None else (lg[0][0] + lg[1][0]) * 0.5
    coat_c, coat_d, coat_l = tone(COAT, amb), tone(COAT_D, amb), tone(COAT_L, amb)
    tr = tone(TROUS, amb)

    def leg_pts(a, k):
        kx, ky = px + f * math.sin(a) * L1 * s, py + math.cos(a) * L1 * s
        sa = a - k
        ax, ay = kx + f * math.sin(sa) * L2 * s, ky + math.cos(sa) * L2 * s
        return (kx, ky), (ax, ay), sa

    def draw_leg(a, k, shade):
        kn, an, sa = leg_pts(a, k)
        c = tuple(int(v * shade) for v in tr)
        capsule(img, (px, py), kn, 0.082 * s, 0.062 * s, c)
        capsule(img, kn, an, 0.062 * s, 0.044 * s, c)
        fa = clamp(-sa * 0.7, -0.55, 0.55)
        loc = [(-0.065, 0.03), (-0.05, -0.05), (0.05, -0.055), (0.15, 0.0), (0.21, 0.065), (0.2, 0.085), (-0.065, 0.085)]
        pts = []
        for lx, ly in loc:
            rx_, ry_ = rot(lx * f, ly, fa * f)
            pts.append((an[0] + rx_ * s, an[1] + ry_ * s))
        shoe = tuple(int(v * shade) for v in tone(SHOE, amb))
        fill(img, pts, shoe)
        line(img, pts[-1], pts[-2], tone((70, 62, 56), amb), max(1.0, s * 0.012))

    # arms (angles from straight down, positive forward)
    def arm_pose(which):
        if which in pose:
            return pose[which]
        if ph is None:
            return (0.04 if which == 'arm_n' else -0.03), 0.18
        base = lg[1][0] if which == 'arm_n' else lg[0][0]
        return 0.55 * base * amp / 0.42 * 0.8, 0.25 + 0.3 * amp * max(0, math.cos(ph if which == 'arm_n' else ph + math.pi))

    def draw_arm(which, col, shade, hand_extra=None):
        sh, el = arm_pose(which)
        ox = -0.03 * f * s if which == 'arm_f' else 0.0
        sx_, sy_ = Sx + ox, Sy + 0.05 * s
        ex = sx_ + f * math.sin(sh) * 0.30 * s
        ey = sy_ + math.cos(sh) * 0.30 * s
        fa = sh + el
        hx_ = ex + f * math.sin(fa) * 0.27 * s
        hy_ = ey + math.cos(fa) * 0.27 * s
        c = tuple(int(v * shade) for v in col)
        capsule(img, (sx_, sy_), (ex, ey), 0.055 * s, 0.047 * s, c)
        capsule(img, (ex, ey), (hx_, hy_), 0.047 * s, 0.036 * s, c)
        line(img, (hx_ - 0.03 * s * math.cos(fa) * f, hy_), (hx_ + 0.03 * s * math.cos(fa) * f, hy_), coat_d, max(1.0, s * 0.012))
        # hand
        hxe = hx_ + f * math.sin(fa) * 0.05 * s
        hye = hy_ + math.cos(fa) * 0.05 * s
        sk = tuple(int(v * shade) for v in tone(SKIN, amb))
        ellipse(img, hxe, hye, 0.038 * s, 0.05 * s, sk, ang=math.degrees(-fa * f))
        # thumb
        capsule(img, (hxe, hye - 0.02 * s), (hxe + f * 0.04 * s, hye + 0.025 * s), 0.014 * s, 0.011 * s, sk)
        return (hxe, hye), fa

    bag_c = tone(BAG, amb)
    # ---- far arm / far leg
    draw_arm('arm_f', coat_d, 0.85)
    draw_leg(lg[1][0], lg[1][1], 0.78)
    draw_leg(lg[0][0], lg[0][1], 1.0)
    # bag (behind body, hangs at hip)
    bx, by = px - f * (0.16 + 0.015 * math.sin(t * 2 + (ph or 0))) * s, py - 0.03 * s
    bagw = [(bx - 0.1 * s, by - 0.06 * s), (bx + 0.1 * s, by - 0.06 * s), (bx + 0.11 * s, by + 0.13 * s), (bx - 0.11 * s, by + 0.13 * s)]
    fill(img, bagw, bag_c)
    fill(img, [(bx - 0.1 * s, by - 0.06 * s), (bx + 0.1 * s, by - 0.06 * s), (bx + 0.105 * s, by + 0.03 * s), (bx - 0.105 * s, by + 0.03 * s)], tone((92, 82, 54), amb))
    circle(img, bx, by + 0.03 * s, 0.014 * s, tone((170, 140, 70), amb))
    # ---- coat body
    fr = [0.0, 0.18, 0.42, 0.68, 1.0]
    Hx = px + f * (swing * 0.22 * s) + f * sway * s
    Hy = py + 0.46 * s
    front, back = [], []
    for q in fr:
        cxp = Sx + (Hx - Sx) * q
        cyp = Sy + (Hy - Sy) * q
        belly = 0.012 * math.sin(q * math.pi)
        wf = wind * (0.55 + 0.45 * math.sin(t * 3.1 + q * 4.0)) * q * q
        fw = (0.115 + 0.04 * q + 0.09 * q ** 3 + belly) * s
        bw = (0.125 + 0.035 * q + 0.09 * q ** 3) * s
        sw = swing * 0.25 * q ** 2 * s
        front.append((cxp + f * (fw + sw) - f * wf * 0.05 * s, cyp))
        back.append((cxp - f * bw - f * wf * 0.20 * s + f * sw * 0.2 * 0, cyp + wf * 0.01 * s))
    body = front + back[::-1]
    fill(img, body, coat_c)
    # back panel shading + vent
    fill(img, [back[1], back[2], back[3], back[4], ((back[4][0] + front[4][0]) / 2, back[4][1]), ((back[3][0] + front[3][0]) / 2, back[3][1] - s * 0.1)], coat_d, 0.5)
    polyline(img, front, coat_l, max(1.0, s * 0.012))
    polyline(img, back, coat_d, max(1.0, s * 0.014))
    # hem
    fill(img, [front[4], back[4], (back[4][0], back[4][1] - 0.04 * s), (front[4][0], front[4][1] - 0.04 * s)], coat_d, 0.8)
    # belt + buttons + lapel
    by2 = Sy + (Hy - Sy) * 0.35
    line(img, (Sx - f * 0.1 * s, by2), (Sx + f * 0.11 * s, by2 + 0.01 * s), coat_d, max(1.0, s * 0.03))
    for q in (0.2, 0.5, 0.75):
        cxp = Sx + (Hx - Sx) * q + f * 0.05 * s
        circle(img, cxp, Sy + (Hy - Sy) * q, max(1.0, s * 0.011), tone((28, 20, 16), amb))
    # collar
    col = [(Sx - f * 0.09 * s, Sy - 0.03 * s), (Sx + f * 0.06 * s, Sy - 0.06 * s), (Sx + f * 0.1 * s, Sy + 0.06 * s), (Sx - f * 0.02 * s, Sy + 0.09 * s)]
    fill(img, col, coat_l)
    # strap across torso
    line(img, (Sx - f * 0.02 * s, Sy - 0.0 * s), (px - f * 0.15 * s, py - 0.02 * s), tone((52, 44, 30), amb), max(1.0, s * 0.028))
    if rim is not None:
        polyline(img, back[:4], rim, max(1.0, s * 0.012))
    # ---- near arm
    near_hand, near_fa = draw_arm('arm_n', coat_c, 1.0)
    # ---- neck + head
    pit = pose.get('head_pitch', 0.0)
    hc = (Sx + f * (0.035 + pit * 0.04) * s, Sy - 0.2 * s + abs(pit) * 0.01 * s)
    capsule(img, (Sx + f * 0.01 * s, Sy), hc, 0.042 * s, 0.04 * s, tone(SKIN_SH, amb))
    draw_head(img, hc[0], hc[1] - 0.02 * s, 0.112 * s, f, pose.get('yaw', 1.0), pit, pose.get('expr'), amb, t, wind, 'man', light, rim, pose.get('blink', 0.0))
    return {'hand': near_hand, 'head': hc, 'shoulder': (Sx, Sy), 'hip': (px, py)}


# ---------------------------------------------------------------- back-view man (down-track shots / over-the-shoulder)
def man_back(img, x, y, s, t, phase=None, amp=1.0, amb=(1, 1, 1), rim=None, wind=0.4, head_turn=0.0, lean=0.0, arms=None):
    coat_c, coat_d, coat_l = tone(COAT, amb), tone(COAT_D, amb), tone(COAT_L, amb)
    tr, shoe = tone(TROUS, amb), tone(SHOE, amb)
    bobv = 0.0 if phase is None else abs(math.sin(phase)) * 0.012 * amp
    sway = 0.0 if phase is None else math.sin(phase) * 0.012
    hipy = y - 0.92 * s + bobv * s
    cxm = x + sway * s
    # legs
    for i in (0, 1):
        ph = (phase or 0) + math.pi * i
        lift = 0.0 if phase is None else max(0.0, math.cos(ph)) * 0.09 * amp
        fwd = 0.0 if phase is None else math.sin(ph) * 0.1 * amp
        lx = cxm + (-0.065 + 0.13 * i) * s
        fy = y - lift * s
        sc = 1.0 - 0.15 * (1 - i)
        capsule(img, (lx, hipy + 0.2 * s), (lx, fy - 0.07 * s), 0.07 * s * sc, 0.048 * s * sc, tuple(int(v * (0.85 + 0.15 * i)) for v in tr))
        ellipse(img, lx, fy - 0.03 * s - fwd * 0.0 * s, 0.062 * s, 0.045 * s, shoe)
    # coat (trapezoid with hem flutter)
    sy = hipy - 0.52 * s
    shw = 0.2 * s
    hemy = hipy + 0.46 * s
    fl = wind * 0.05 * s
    pts = [(cxm - shw, sy + 0.03 * s), (cxm - shw * 0.5, sy - 0.02 * s), (cxm + shw * 0.5, sy - 0.02 * s), (cxm + shw, sy + 0.03 * s),
           (cxm + 0.19 * s + fl * math.sin(t * 3), hipy + 0.1 * s), (cxm + 0.26 * s + fl * math.sin(t * 3.4 + 1), hemy),
           (cxm + 0.02 * s, hemy + 0.02 * s + fl * 0.3 * math.sin(t * 4)), (cxm - 0.26 * s - fl * math.sin(t * 3.1 + 2), hemy),
           (cxm - 0.19 * s - fl * math.sin(t * 2.8), hipy + 0.1 * s)]
    fill(img, pts, coat_c)
    # centre seam + vent, shading
    line(img, (cxm, sy), (cxm, hemy), coat_d, max(1.0, s * 0.012))
    fill(img, [(cxm - shw, sy + 0.03 * s), (cxm - shw * 0.5, sy - 0.02 * s), (cxm - 0.05 * s, sy), (cxm - 0.12 * s, hemy), pts[7], pts[8]], coat_d, 0.35)
    line(img, (cxm - 0.19 * s, hipy - 0.02 * s), (cxm + 0.19 * s, hipy - 0.02 * s), coat_d, max(1.0, s * 0.03))
    # bag strap across back
    line(img, (cxm - shw * 0.8, sy + 0.04 * s), (cxm + 0.2 * s, hipy + 0.08 * s), tone((54, 46, 32), amb), max(1.0, s * 0.03))
    fill(img, [(cxm + 0.17 * s, hipy + 0.02 * s), (cxm + 0.3 * s, hipy + 0.02 * s), (cxm + 0.31 * s, hipy + 0.2 * s), (cxm + 0.17 * s, hipy + 0.2 * s)], tone(BAG, amb))
    # arms
    for i, sg in enumerate((-1, 1)):
        ph = (phase or 0) + math.pi * (0 if sg < 0 else 1)
        sw = 0.0 if phase is None else math.sin(ph) * 0.06 * amp
        ax = cxm + sg * (shw + 0.02 * s / s)
        if arms and ('r' if sg > 0 else 'l') in arms:
            hand = arms['r' if sg > 0 else 'l']
            capsule(img, (cxm + sg * shw, sy + 0.07 * s), hand, 0.053 * s, 0.04 * s, coat_c)
            ellipse(img, hand[0], hand[1], 0.04 * s, 0.045 * s, tone(SKIN, amb))
            continue
        hand = (cxm + sg * (shw + 0.025 * s), sy + 0.58 * s + sw * s * 0.4)
        capsule(img, (cxm + sg * shw, sy + 0.07 * s), (cxm + sg * (shw + 0.015 * s), sy + 0.3 * s), 0.055 * s, 0.048 * s, coat_c)
        capsule(img, (cxm + sg * (shw + 0.015 * s), sy + 0.3 * s), hand, 0.048 * s, 0.038 * s, coat_c)
        ellipse(img, hand[0], hand[1] + 0.03 * s, 0.037 * s, 0.047 * s, tone(SKIN, amb))
    if rim is not None:
        polyline(img, [pts[0], pts[1], pts[2], pts[3], pts[4], pts[5]], rim, max(1.0, s * 0.012))
    # neck + head
    hx = cxm + head_turn * 0.04 * s
    capsule(img, (cxm, sy), (hx, sy - 0.12 * s), 0.05 * s, 0.045 * s, tone(SKIN_SH, amb))
    # collar
    fill(img, [(cxm - 0.13 * s, sy + 0.02 * s), (cxm - 0.06 * s, sy - 0.1 * s), (cxm + 0.06 * s, sy - 0.1 * s), (cxm + 0.13 * s, sy + 0.02 * s)], coat_l)
    yw = -1.0 if abs(head_turn) < 0.5 else 0.55
    draw_head(img, hx, sy - 0.25 * s, 0.112 * s, 1 if head_turn >= 0 else -1, yw, 0.0, None, amb, t, wind, 'man', 1.0, rim)
    return {'head': (hx, sy - 0.25 * s), 'shoulder': (cxm, sy), 'hand_r': (cxm + shw, sy + 0.58 * s)}


# ---------------------------------------------------------------- macro: hand holding the ticket
def hand_ticket(img, cx, cy, s, t, ink=1.0, amb=(1, 1, 1), tremble=1.0, lift=0.0):
    """s = pixels per palm-width. Hand enters from lower left; fingers pinch a paper ticket."""
    tx = math.sin(t * 2.3) * 0.008 * s * tremble
    ty = math.sin(t * 1.7 + 1) * 0.01 * s * tremble - lift * s
    cx, cy = cx + tx, cy + ty
    skin, skin_sh = tone((205, 156, 126), amb), tone((150, 102, 82), amb)
    skin_hi = tone((226, 182, 150), amb)

    def P(x, y):
        return cx + x * s, cy + y * s

    # sleeve / cuff
    fill(img, [P(-2.6, 0.1), P(-1.5, -0.2), P(-1.25, 0.9), P(-2.7, 1.5)], tone((70, 48, 34), amb))
    fill(img, [P(-1.7, -0.22), P(-1.3, -0.25), P(-1.2, 0.95), P(-1.62, 0.92)], tone((46, 30, 22), amb))
    line(img, P(-1.62, -0.2), P(-1.5, 0.93), tone((120, 86, 60), amb), max(1.0, s * 0.015))
    # wrist + palm
    palm = [P(-1.5, -0.05), P(-0.9, -0.38), P(-0.2, -0.5), P(0.35, -0.38), P(0.55, 0.15), P(0.5, 0.62), P(-0.1, 0.85), P(-0.8, 0.88), P(-1.3, 0.8)]
    fill(img, palm, skin_sh)
    fill(img, [P(-1.45, -0.0), P(-0.9, -0.33), P(-0.2, -0.44), P(0.3, -0.33), P(0.45, 0.1), P(0.0, 0.45), P(-0.9, 0.55)], skin)
    # ticket
    ang = math.radians(-10 + 2 * math.sin(t * 0.9))
    tw, th = 1.9, 1.05
    tcx, tcy = 0.85, -0.55
    corners = [(-tw / 2, -th / 2), (tw / 2, -th / 2), (tw / 2, th / 2), (-tw / 2, th / 2)]
    cp = []
    for qx, qy in corners:
        rx_, ry_ = rot(qx, qy, ang)
        cp.append(P(tcx + rx_, tcy + ry_))
    # paper shadow
    fill(img, [(p[0] + s * 0.05, p[1] + s * 0.07) for p in cp], (20, 14, 10), 0.35)
    fill(img, cp, tone((226, 214, 184), amb))
    # aged edge gradient
    fill(img, [cp[0], cp[1], ((cp[1][0] + cp[2][0]) / 2, (cp[1][1] + cp[2][1]) / 2), ((cp[0][0] + cp[3][0]) / 2, (cp[0][1] + cp[3][1]) / 2)], tone((208, 190, 150), amb), 0.5)
    for i in range(4):
        a_, b_ = cp[i], cp[(i + 1) % 4]
        line(img, a_, b_, tone((168, 146, 106), amb), max(1.0, s * 0.012), 0.8)
    # perforation + stub line
    px0 = tcx - tw * 0.28
    for k in range(9):
        yy = -th / 2 + (k + 0.5) * th / 9
        rx_, ry_ = rot(px0, yy, ang)
        circle(img, *P(tcx + rx_, tcy + ry_), max(1.0, s * 0.017), tone((120, 100, 70), amb))
    # printed text (fades)
    if ink > 0.01:
        inkc = tone((70, 46, 40), amb)
        layer = np.zeros_like(img)
        def txt(str_, ox, oy, sc, th_=1, col=inkc):
            rx_, ry_ = rot(ox, oy, ang)
            x_, y_ = P(tcx + rx_, tcy + ry_)
            M = cv2.getRotationMatrix2D((x_, y_), -math.degrees(ang), 1.0)
            tmp = np.zeros((int(s * 0.5), int(s * 1.5), 3), np.uint8)
            cv2.putText(tmp, str_, (4, int(s * 0.3)), cv2.FONT_HERSHEY_DUPLEX, sc * s / 300.0, col, th_, cv2.LINE_AA)
            Mr = cv2.getRotationMatrix2D((0, 0), -math.degrees(ang), 1.0)
            Mr[0, 2] += x_
            Mr[1, 2] += y_
            cv2.warpAffine(tmp, Mr, (W, H), layer, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_TRANSPARENT)
        txt("HOLLOWMERE", -0.2, -0.42, 1.25, max(1, int(s / 220)))
        txt("TO: YESTERDAY", -0.2, -0.12, 0.95, max(1, int(s / 280)))
        txt("PLATFORM 2   11:59 PM", -0.2, 0.12, 0.62, max(1, int(s / 380)))
        txt("No. 000 417", -0.2, 0.32, 0.6, max(1, int(s / 380)))
        mask = layer.sum(2) > 0
        base = img.astype(np.float32)
        a = (layer.astype(np.float32) / 255.0)
        # use darkness of layer as ink alpha
        al = (layer.max(2).astype(np.float32) / max(1, max(inkc))) * ink * 0.92
        al = np.clip(al, 0, 1)[..., None]
        img[:] = np.clip(base * (1 - al) + np.array(inkc, np.float32) * al, 0, 255).astype(np.uint8)
        # red stamp
        circle(img, *P(tcx + 0.55, tcy + 0.1), s * 0.17, (150, 60, 50), 0.35 * ink)
    # thumb over the front, fingers around bottom edge
    fill(img, [P(-0.3, -0.45), P(0.15, -0.62), P(0.75, -0.62), P(1.0, -0.5), P(0.9, -0.34), P(0.4, -0.33), P(0.0, -0.18)], skin)
    line(img, P(0.25, -0.57), P(0.85, -0.55), skin_hi, max(1.0, s * 0.02))
    ellipse(img, *P(0.93, -0.48), s * 0.1, s * 0.07, tone((226, 196, 170), amb), ang=-10)
    for i in range(4):
        by = 0.1 + i * 0.2
        pts = [P(0.45, by - 0.02), P(0.95 + i * 0.03, by + 0.12 + i * 0.01), P(1.15 + i * 0.02, by + 0.2), P(1.1, by + 0.3), P(0.4, by + 0.22)]
        fill(img, pts, skin if i % 2 == 0 else skin_sh)
        line(img, P(0.5, by + 0.22), P(1.1, by + 0.3), skin_sh, max(1.0, s * 0.012))
    # knuckle highlights
    for i in range(3):
        circle(img, *P(0.2 + i * 0.05, -0.05 + i * 0.18), s * 0.03, skin_hi, 0.6)
    # back-of-hand veins
    polyline(img, [P(-0.8, 0.1), P(-0.4, 0.05), P(0.0, 0.18)], skin_sh, max(1.0, s * 0.012))


# ---------------------------------------------------------------- background people (station memory)
_BG = [
    dict(h=1.72, coat=(120, 84, 80), hat='cloche', acc='bag', skirt=True),
    dict(h=1.80, coat=(84, 90, 110), hat='fedora', acc='case', skirt=False),
    dict(h=1.74, coat=(90, 100, 70), hat='cap', acc='duffel', skirt=False),
    dict(h=1.15, coat=(170, 140, 90), hat='none', acc='balloon', skirt=True),
    dict(h=1.62, coat=(100, 96, 100), hat='bonnet', acc='cane', skirt=True),
    dict(h=1.78, coat=(130, 110, 90), hat='none', acc='umbrella', skirt=False),
]


def bg_person(img, x, y, s, kind, t, a=1.0, amb=(1, 1, 1), walk=0.0, face=1, phase=0.0):
    d = _BG[kind % len(_BG)]
    hgt = d['h'] * s
    ph = phase + t * 3.2 * (1 if walk else 0)
    layer = img
    col = tone(d['coat'], amb)
    dark = tuple(int(c * 0.6) for c in col)
    skin = tone(SKIN, amb)
    bob = abs(math.sin(ph)) * 0.01 * hgt * walk
    top = y - hgt - bob
    # legs
    for i in (0, 1):
        sw = math.sin(ph + math.pi * i) * 0.09 * hgt * walk
        fill(layer, [(x - 0.05 * hgt + sw * 0 + i * 0.05 * hgt, y - 0.4 * hgt), (x + 0.0 + i * 0.05 * hgt, y - 0.4 * hgt),
                     (x + sw * face + i * 0.04 * hgt, y), (x + sw * face - 0.05 * hgt + i * 0.04 * hgt, y)], tone((40, 36, 36), amb), a)
    # body
    bw = 0.13 * hgt
    if d['skirt']:
        fill(layer, [(x - bw * 0.8, top + 0.2 * hgt), (x + bw * 0.8, top + 0.2 * hgt), (x + bw * 1.5, y - 0.1 * hgt), (x - bw * 1.5, y - 0.1 * hgt)], col, a)
    else:
        fill(layer, [(x - bw * 0.9, top + 0.2 * hgt), (x + bw * 0.9, top + 0.2 * hgt), (x + bw * 1.0, y - 0.35 * hgt), (x - bw * 1.0, y - 0.35 * hgt)], col, a)
    fill(layer, [(x - bw * 0.2, top + 0.2 * hgt), (x + bw * 0.9, top + 0.2 * hgt), (x + bw * 1.1, y - 0.2 * hgt), (x + bw * 0.2, y - 0.2 * hgt)], dark, a * 0.4)
    # arms
    swa = math.sin(ph) * 0.06 * hgt * walk
    capsule(layer, (x - bw * 0.9, top + 0.24 * hgt), (x - bw * 1.1 + swa, top + 0.5 * hgt), 0.03 * hgt, 0.025 * hgt, dark, a)
    capsule(layer, (x + bw * 0.9, top + 0.24 * hgt), (x + bw * 1.1 - swa, top + 0.5 * hgt), 0.03 * hgt, 0.025 * hgt, dark, a)
    # head
    hr = 0.065 * hgt
    ellipse(layer, x, top + 0.1 * hgt, hr, hr * 1.12, skin, a)
    hc = d['hat']
    hairc = tone((60, 44, 34), amb)
    if hc == 'cloche':
        ellipse(layer, x, top + 0.075 * hgt, hr * 1.2, hr * 0.85, tone((110, 78, 82), amb), a)
    elif hc == 'fedora':
        ellipse(layer, x, top + 0.065 * hgt, hr * 1.7, hr * 0.35, tone((50, 46, 50), amb), a)
        rect(layer, x - hr * 0.9, top - 0.015 * hgt, x + hr * 0.9, top + 0.065 * hgt, tone((60, 56, 60), amb), a)
    elif hc == 'cap':
        ellipse(layer, x, top + 0.07 * hgt, hr * 1.1, hr * 0.7, tone((60, 70, 50), amb), a)
        rect(layer, x, top + 0.07 * hgt, x + hr * 1.6 * face, top + 0.09 * hgt, tone((50, 58, 44), amb), a)
    elif hc == 'bonnet':
        ellipse(layer, x, top + 0.09 * hgt, hr * 1.3, hr * 1.2, tone((150, 140, 150), amb), a)
    else:
        ellipse(layer, x, top + 0.055 * hgt, hr * 1.05, hr * 0.7, hairc, a)
    ac = d['acc']
    hx, hy = x + bw * 1.1 - swa, top + 0.5 * hgt
    if ac == 'case':
        rect(layer, hx - 0.08 * hgt, hy + 0.04 * hgt, hx + 0.08 * hgt, hy + 0.16 * hgt, tone((86, 56, 40), amb), a)
    elif ac == 'bag':
        rect(layer, hx - 0.05 * hgt, hy + 0.0, hx + 0.05 * hgt, hy + 0.08 * hgt, tone((70, 50, 50), amb), a)
    elif ac == 'duffel':
        ellipse(layer, x - bw * 1.5, top + 0.45 * hgt, 0.07 * hgt, 0.1 * hgt, tone((80, 76, 56), amb), a)
    elif ac == 'balloon':
        sway = math.sin(t * 1.5 + x) * 0.05 * hgt
        line(layer, (hx, hy), (hx + sway, top - 0.45 * hgt), (200, 190, 170), 1, a)
        ellipse(layer, hx + sway, top - 0.55 * hgt, 0.12 * hgt, 0.15 * hgt, tone((170, 70, 62), amb), a)
    elif ac == 'cane':
        line(layer, (hx, hy), (hx + 0.03 * hgt, y), tone((60, 44, 30), amb), max(1, hgt * 0.015), a)
    elif ac == 'umbrella':
        line(layer, (hx, hy - 0.1 * hgt), (hx + 0.01 * hgt, y - 0.1 * hgt), tone((40, 36, 36), amb), max(1, hgt * 0.012), a)
