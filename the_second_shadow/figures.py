"""figures.py - procedural articulated character rig + painterly vector rendering.

The protagonist is a real 3D skeleton (forward kinematics) built from tapered capsules and
elliptical torso rings.  The *same* 3D geometry is rendered as the lit character and projected
onto the ground by shadow.py, so the shadow always matches the true silhouette of the pose."""
import math
import numpy as np
import cv2
from core import (clamp, lerp, col8, fog_mix, AMBER, AMBIENT, W, H, LAMP, lamp_E)

# ------------------------------------------------------------------ geometry helpers
def _sphere():
    pts = []
    for j, lat in enumerate((-68, -34, 0, 34, 68)):
        for k in range(16):
            lon = 2 * math.pi * (k + 0.5 * (j % 2)) / 16
            la = math.radians(lat)
            pts.append((math.cos(la) * math.cos(lon), math.sin(la), math.cos(la) * math.sin(lon)))
    pts += [(0, 1, 0), (0, -1, 0)]
    return np.array(pts, np.float64)


U = _sphere()


def R_up(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def R_right(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def R_fwd(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]])


def basis(psi):
    """world matrix whose columns are the figure's right, up, forward vectors"""
    c, s = math.cos(psi), math.sin(psi)
    return np.array([[-c, 0, s], [0, 1, 0], [s, 0, c]])


def unit(v):
    return v / (np.linalg.norm(v) + 1e-9)


def cap(p0, p1, r0, r1):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    return np.vstack([p0 + r0 * U, p1 + r1 * U]), np.vstack([U, U])


def rings(spec, C, scale=1.0):
    pts, nrm = [], []
    th = np.linspace(0, 2 * math.pi, 14, endpoint=False)
    for (y, ha, hc, upb, zoff) in spec:
        for t in th:
            p = np.array([ha * scale * math.cos(t), y, zoff + hc * scale * math.sin(t)])
            n = np.array([math.cos(t) / ha, upb, math.sin(t) / hc])
            pts.append(C @ p)
            nrm.append(C @ unit(n))
    return np.array(pts), np.array(nrm)


class Prim:
    __slots__ = ("name", "pts", "nrm", "col", "grp", "k_shade")

    def __init__(self, name, pts, nrm, col, grp, k_shade=1.0):
        self.name, self.pts, self.nrm, self.col, self.grp, self.k_shade = name, pts, nrm, np.asarray(col, float), grp, k_shade

    @property
    def ctr(self):
        return self.pts.mean(0)


# ------------------------------------------------------------------ colours (linear)
C_JACKET = (0.062, 0.063, 0.068)
C_JACKET_DK = (0.035, 0.036, 0.039)
C_TROUSER = (0.080, 0.064, 0.048)
C_SHOE = (0.030, 0.027, 0.024)
C_SOLE = (0.10, 0.09, 0.08)
C_SKIN = (0.36, 0.23, 0.17)
C_HAIR = (0.020, 0.015, 0.012)
C_BAG = (0.115, 0.095, 0.048)
C_STRAP = (0.05, 0.045, 0.03)

LEG_UP, LEG_LO = 0.43, 0.42


class Rig:
    pass


def build(pose):
    """FK -> Rig(prims in world space, head frame, details)."""
    psi = pose["yaw"]
    B = basis(psi)
    A, ph = pose["A"], pose["phase"]
    lean, twist, sway = pose.get("lean", 0.0), pose.get("twist", 0.0), pose.get("sway", 0.0)
    breath = pose.get("breath", 0.0)
    shrug = pose.get("shrug", 0.0)
    C = R_up(twist) @ R_right(lean) @ R_fwd(sway)
    hy, hp_, hr = pose["head"]
    Hb = C @ R_up(hy) @ R_right(hp_) @ R_fwd(hr)

    P = []                                    # prims in pelvis-local coords
    foot_pts = []

    # ---- legs
    for side, nm in ((1, "R"), (-1, "L")):
        p = ph + (0 if side == 1 else math.pi)
        hip = A * 0.40 * math.sin(p) + pose.get("stance_" + nm, 0.0)
        knee = 0.05 + A * 0.72 * max(0.0, math.cos(p + 0.5)) ** 2 + pose.get("knee_" + nm, 0.0)
        hs = hip - knee
        hj = np.array([side * 0.088, -0.03, 0.0])
        K = hj + LEG_UP * np.array([side * 0.010, -math.cos(hip), math.sin(hip)])
        An = K + LEG_LO * np.array([-side * 0.004, -math.cos(hs), math.sin(hs)])
        fp = float(np.clip(-hs * 0.8, -0.3, 0.7))
        fd = np.array([0, -math.sin(fp), math.cos(fp)])
        fu = np.array([0, math.cos(fp), math.sin(fp)])
        heel = An - fd * 0.045 - fu * 0.060
        toe = An + fd * 0.165 - fu * 0.052
        pt, nt = cap(hj, K, 0.083, 0.064)
        P.append(Prim("thigh" + nm, pt, nt, C_TROUSER, "leg" + nm))
        pt, nt = cap(K, An, 0.062, 0.046)
        P.append(Prim("shin" + nm, pt, nt, C_TROUSER, "leg" + nm))
        pt, nt = cap(heel, toe, 0.050, 0.041)
        P.append(Prim("shoe" + nm, pt, nt, C_SHOE, "leg" + nm))
        sole0, sole1 = heel - fu * 0.034, toe - fu * 0.030
        pt, nt = cap(sole0, sole1, 0.030, 0.026)
        P.append(Prim("sole" + nm, pt, nt, C_SOLE, "leg" + nm))
        foot_pts.append(pt)

    # ---- pelvis (trousers)
    pt, nt = rings([(-0.08, 0.150, 0.100, -0.4, 0.0), (0.0, 0.165, 0.104, 0.0, 0.0), (0.09, 0.160, 0.100, 0.0, 0.0)], np.eye(3))
    P.append(Prim("pelvis", pt, nt, C_TROUSER, "pelvis"))

    # ---- jacket torso
    bs = 1.0 + 0.012 * breath
    jr = [(-0.13, 0.182, 0.118, -0.5, 0.0), (0.07, 0.166, 0.108, 0.0, 0.004), (0.27, 0.188, 0.122, 0.0, 0.010),
          (0.415 + shrug * 0.5, 0.208, 0.112, 0.35, 0.006), (0.485 + shrug, 0.150, 0.092, 0.8, 0.0)]
    pt, nt = rings(jr, C, bs)
    P.append(Prim("torso", pt, nt, C_JACKET, "torso"))
    # collar
    pt, nt = rings([(0.50 + shrug, 0.088, 0.082, 0.3, -0.004), (0.555 + shrug, 0.078, 0.074, 0.9, -0.008)], C)
    P.append(Prim("collar", pt, nt, C_JACKET_DK, "torso"))

    # ---- neck & head
    nb = C @ np.array([0, 0.50 + shrug, 0.0])
    ext = pose.get("neck_ext", 0.0)
    hc = nb + Hb @ np.array([0, 0.128 + ext, 0.022])
    pt, nt = cap(nb + C @ np.array([0, 0.0, 0.004]), hc - Hb @ np.array([0, 0.05, 0.0]), 0.047, 0.044)
    P.append(Prim("neck", pt, nt, C_SKIN, "head", k_shade=0.28))
    ax = np.array([0.074, 0.097, 0.088])
    P.append(Prim("skull", hc + (U * ax) @ Hb.T, (U / ax) @ Hb.T / 1.0, C_SKIN, "head"))
    jc = hc + Hb @ np.array([0, -0.058, 0.014])
    jax = np.array([0.058, 0.058, 0.070])
    P.append(Prim("jaw", jc + (U * jax) @ Hb.T, (U / jax) @ Hb.T, C_SKIN, "head"))
    nose = hc + Hb @ np.array([0, -0.014, 0.100])
    P.append(Prim("nose", nose + 0.013 * U, U, C_SKIN, "head"))
    for s in (1, -1):
        P.append(Prim("ear", hc + Hb @ np.array([s * 0.074, -0.012, -0.006]) + 0.017 * U, U, C_SKIN, "head"))
    # hair: cap built from the upper/back part of a slightly larger ellipsoid + messy tufts
    hax = ax * 1.075
    sel = (U[:, 1] > 0.42) | ((U[:, 2] < -0.25) & (U[:, 1] > -0.55)) | ((np.abs(U[:, 0]) > 0.8) & (U[:, 1] > 0.05) & (U[:, 2] < 0.35))
    hpts = hc + (U[sel] * hax) @ Hb.T
    tufts = np.array([[0.00, 1.20, 0.55], [0.35, 1.18, 0.30], [-0.35, 1.2, 0.35], [0.15, 1.22, -0.1],
                      [-0.25, 1.17, -0.35], [0.62, 1.02, 0.20], [-0.6, 1.05, 0.2], [0.0, 1.12, 0.92], [0.28, 1.1, 0.8],
                      [-0.3, 1.08, 0.78], [0.0, 0.5, -1.18]])
    tp = hc + (tufts * ax) @ Hb.T
    hpts = np.vstack([hpts, tp])
    P.append(Prim("hair", hpts, (hpts - hc) / np.linalg.norm(hpts - hc, axis=1, keepdims=True), C_HAIR, "head", k_shade=0.5))

    # ---- arms
    ref = unit(np.array([0, 0.35, 1.0]))
    wrist = {}
    for side, nm in ((1, "R"), (-1, "L")):
        al, be, ep = pose["a" + nm]
        fist = pose.get("fist" + nm, 0.0)
        S = C @ np.array([side * 0.197, 0.425 + shrug, 0.0])
        u = np.array([side * math.sin(be), -math.cos(be) * math.cos(al), math.cos(be) * math.sin(al)])
        u = unit(u)
        n = unit(ref - u * (u @ ref))
        Eb = S + C @ (u * 0.285)
        fv = unit(u * math.cos(ep) + n * math.sin(ep))
        Wr = Eb + C @ (fv * 0.255)
        hv = unit(fv * (1 - 0.55 * fist) + n * 0.55 * fist)
        pt, nt = cap(S, Eb, 0.056, 0.048)
        P.append(Prim("uarm" + nm, pt, nt, C_JACKET, "arm" + nm))
        pt, nt = cap(Eb, Wr - C @ (fv * 0.02), 0.047, 0.040)
        P.append(Prim("farm" + nm, pt, nt, C_JACKET, "arm" + nm))
        pt, nt = cap(Wr - C @ (fv * 0.035), Wr - C @ (fv * 0.005), 0.043, 0.043)
        P.append(Prim("cuff" + nm, pt, nt, C_JACKET_DK, "arm" + nm))
        hr_ = 0.037 + 0.006 * fist
        pt, nt = cap(Wr, Wr + C @ (hv * 0.085), hr_, hr_ * 0.85)
        P.append(Prim("hand" + nm, pt, nt, C_SKIN, "arm" + nm, k_shade=0.9))
        pt, nt = cap(Wr + C @ (fv * 0.01 + n * 0.012), Wr + C @ (hv * 0.06 + n * 0.03), 0.014, 0.011)
        P.append(Prim("thumb" + nm, pt, nt, C_SKIN, "arm" + nm, k_shade=0.9))
        wrist[nm] = Wr

    # ---- shoulder bag (right hip, crossbody) with pendulum swing
    sw = 0.10 * A * math.sin(ph + 1.2) + 0.02 * breath
    Rb = R_right(sw)
    top = np.array([0.255, 0.02, -0.03])
    bc = np.array([0, -0.125, 0])
    hx, hy_, hz = 0.047, 0.118, 0.145
    corners = np.array([[sx * hx, sy * hy_, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    mids = np.array([[0, 0, 1], [0, 0, -1], [1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0]]) * np.array([hx, hy_, hz])
    bp = np.vstack([corners, mids])
    bp = (bp * 0.92 + bc) @ Rb.T + top
    bn = np.vstack([corners, mids]) / np.array([hx, hy_, hz])
    bn = bn / np.linalg.norm(bn, axis=1, keepdims=True)
    P.append(Prim("bag", bp, bn @ Rb.T, C_BAG, "bag"))
    # strap (front and back runs)
    for zs, nm in ((1, "strapF"), (-1, "strapB")):
        a0 = C @ np.array([-0.155, 0.455 + shrug, 0.020 * zs])
        a1 = C @ np.array([0.0, 0.27, 0.139 * zs])
        a2 = C @ np.array([0.205, 0.04, 0.118 * zs])
        a3 = top + np.array([0.0, 0.0, 0.0])
        for (p0, p1) in ((a0, a1), (a1, a2), (a2, a3)):
            pt, nt = cap(p0, p1, 0.0135, 0.0135)
            P.append(Prim(nm, pt, nt, C_STRAP, "strap", k_shade=1.0))

    # ---- ground contact: lowest foot point rests on y=0
    ymin = min(p[:, 1].min() for p in foot_pts)
    off = np.array([0.0, -ymin, 0.0])
    root = np.array([pose["root"][0], 0.0, pose["root"][1]])
    rig = Rig()
    rig.B, rig.root, rig.off = B, root, off
    for pr in P:
        pr.pts = (pr.pts + off) @ B.T + root
        pr.nrm = pr.nrm @ B.T
    rig.prims = P
    rig.hc = (hc + off) @ B.T + root
    rig.Hb = B @ Hb
    rig.C = B @ C
    rig.pose = pose
    rig.ax = ax
    rig.local = lambda v, M=B @ Hb, o=rig.hc: o + M @ np.asarray(v, float)
    rig.chest = lambda v, M=B @ C, o=(off @ B.T + root): o + M @ np.asarray(v, float)
    rig.wrist = {k: (v + off) @ B.T + root for k, v in wrist.items()}
    return rig


# ------------------------------------------------------------------ rendering
def _hull(pts2d):
    h = cv2.convexHull(pts2d.astype(np.float32))
    return h.reshape(-1, 2)


def _fill(img, pts, col, aa=True):
    cv2.fillPoly(img, [np.round(pts * 16).astype(np.int32)], col, cv2.LINE_AA, 4)


def _line(img, pts, col, th):
    cv2.polylines(img, [np.round(np.asarray(pts) * 16).astype(np.int32)], False, col, max(1, int(round(th))), cv2.LINE_AA, 4)


def figure_bounds(cam, rig, margin=24):
    allp = np.vstack([p.pts for p in rig.prims])
    xy, z = cam.project(allp)
    if z.max() < 0.1:
        return None
    x0, y0 = np.floor(xy.min(0)) - margin
    x1, y1 = np.ceil(xy.max(0)) + margin
    x0, y0, x1, y1 = max(0, int(x0)), max(0, int(y0)), min(W, int(x1)), min(H, int(y1))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None
    return x0, y0, x1, y1


def draw_figure(canvas, cam, rig, flick=1.0, fog=0.030, expr=None, gain=1.0):
    """Painterly lit rendering of the rig into `canvas` (uint8 HxWx3, display space)."""
    bb = figure_bounds(cam, rig)
    if bb is None:
        return
    x0, y0, x1, y1 = bb
    w, h = x1 - x0, y1 - y0
    layer = np.zeros((h, w, 3), np.uint8)
    alpha = np.zeros((h, w), np.uint8)
    org = np.array([x0, y0], np.float32)
    eye = cam.eye

    items = []
    for pr in rig.prims:
        xy, z = cam.project(pr.pts)
        items.append((float(np.mean(z)), pr, xy - org))
    # depth order, with sensible grouping so straps sit on the torso
    items.sort(key=lambda it: -it[0])
    torso_depth = [d for d, pr, _ in items if pr.name == "torso"][0]

    skull_depth = [d for d, pr, _ in items if pr.name == "skull"][0]
    HEAD_OFF = {"neck": 0.05, "jaw": 0.004, "skull": 0.0, "ear": -0.001, "nose": -0.002, "hair": -0.004}

    def order_key(it):
        d, pr, _ = it
        if pr.grp == "head":
            return -(skull_depth - HEAD_OFF.get(pr.name, 0.0) * -1 if False else skull_depth + HEAD_OFF[pr.name])
        if pr.grp == "strap":
            return -(torso_depth - 0.02)
        if pr.name in ("collar",):
            return -(torso_depth - 0.01)
        return -d
    items.sort(key=order_key)

    detail_done = False
    for d, pr, xy in items:
        ctr = pr.ctr
        ppm = cam.px_per_m(d)
        hull = _hull(xy)
        if len(hull) < 3:
            continue
        dist = np.linalg.norm(ctr - eye)
        lv = LAMP - ctr
        ld = unit(lv)
        E0 = float(lamp_E(ctr, ld, flick)) * gain
        view = eye - pr.pts
        view /= np.linalg.norm(view, axis=1, keepdims=True) + 1e-9
        ndl = pr.nrm @ ld
        vis = (np.einsum("ij,ij->i", pr.nrm, view) > -0.10)
        base = pr.col
        amb = (AMBIENT * 1.8 + 0.004) * pr.k_shade
        c_dark = base * amb
        c_mid = base * (amb + 0.30 * E0 * AMBER * pr.k_shade)
        c_hi = base * (amb + 1.05 * E0 * AMBER * pr.k_shade)
        cols = [col8(fog_mix(c, dist, fog)) for c in (c_dark, c_mid, c_hi)]
        _fill(layer, hull, cols[0])
        _fill(alpha, hull, 255)
        m1 = vis & (ndl > -0.15)
        if m1.sum() >= 3:
            hh = _hull(xy[m1])
            if len(hh) >= 3:
                _fill(layer, hh, cols[1])
        m2 = vis & (ndl > 0.42)
        if m2.sum() >= 3:
            hh = _hull(xy[m2])
            if len(hh) >= 3:
                _fill(layer, hh, cols[2])
        if pr.name == "torso":
            _jacket_details(layer, cam, rig, org, flick, fog, gain)
        if pr.name == "skull" and expr is not None:
            pass
        if pr.name == "hair":
            _face(layer, cam, rig, org, flick, fog, expr or {}, gain)

    # soft edges (premultiplied blur) and composite
    s = 1.05
    layer_f = cv2.GaussianBlur(layer, (0, 0), s).astype(np.float32)
    a_f = cv2.GaussianBlur(alpha, (0, 0), s).astype(np.float32)[..., None] / 255.0
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    # layer is stored premultiplied against black inside the silhouette, so mix with coverage
    cov = a_f
    out = roi * (1 - cov) + layer_f
    canvas[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)


def _jacket_details(layer, cam, rig, org, flick, fog, gain):
    eye = cam.eye
    nF = rig.C @ np.array([0, 0, 1.0])
    Cc = rig.chest
    mid = Cc([0, 0.25, 0.12])
    vf = unit(eye - mid)
    ctr = Cc([0, 0.25, 0])
    dist = np.linalg.norm(ctr - eye)
    E = float(lamp_E(mid, unit(LAMP - mid), flick)) * gain
    ppm = cam.px_per_m(dist)
    if nF @ vf > 0.12:
        pts = []
        for y in np.linspace(0.52, -0.12, 9):
            hc_ = 0.098 + 0.024 * math.sin(max(0.0, (y + 0.13) / 0.65) * math.pi * 0.6)
            pts.append(Cc([0.0, y, hc_ + 0.004]))
        xy, _ = cam.project(np.array(pts))
        zc = col8(fog_mix(np.array(C_JACKET) * (0.5 + 1.8 * E * AMBER), dist, fog))
        _line(layer, xy - org, zc, 0.012 * ppm)
        # pocket flaps
        for s in (1, -1):
            p = np.array([Cc([s * 0.085, 0.02, 0.112]), Cc([s * 0.145, 0.01, 0.100])])
            xy, _ = cam.project(p)
            _line(layer, xy - org, col8(fog_mix(np.array(C_JACKET_DK) * 0.8, dist, fog)), 0.010 * ppm)
    # hem seam
    hem = []
    for t in np.linspace(-1.3, 1.3, 9):
        hem.append(Cc([0.178 * math.sin(t) * 1.0, -0.115, 0.115 * math.cos(t) + 0.004]))
    xy, _ = cam.project(np.array(hem))
    vis = [(rig.C @ np.array([math.sin(t), 0, math.cos(t)])) @ unit(eye - h) > -0.05 for t, h in zip(np.linspace(-1.3, 1.3, 9), hem)]
    xyv = xy[np.array(vis)]
    if len(xyv) >= 2:
        _line(layer, xyv - org, col8(fog_mix(np.array(C_JACKET_DK) * 0.7, dist, fog)), 0.012 * ppm)


def _surf(rig, a, b, off=0.0006):
    ax = rig.ax
    q = 1 - (a / ax[0]) ** 2 - (b / ax[1]) ** 2
    c = ax[2] * math.sqrt(max(q, 0.0)) + off
    p = rig.local([a, b, c])
    n = unit(rig.Hb @ np.array([a / ax[0] ** 2, b / ax[1] ** 2, c / ax[2] ** 2]))
    return p, n


def _face(layer, cam, rig, org, flick, fog, expr, gain):
    eye = cam.eye
    hc = rig.hc
    face_dir = rig.Hb @ np.array([0, 0, 1.0])
    vdir = unit(eye - hc)
    facing = float(face_dir @ vdir)
    if facing < 0.12:
        return
    dist = np.linalg.norm(hc - eye)
    ppm = cam.px_per_m(dist)
    L = unit(LAMP - hc)
    E = float(lamp_E(hc + np.array([0, 0.04, 0.0]), L, flick)) * gain
    skin = np.array(C_SKIN)
    dark = col8(fog_mix(skin * (AMBIENT * 1.5 + 0.0035) * 0.55, dist, fog))
    brow = expr.get("brow", 0.0)
    furrow = expr.get("furrow", 0.0)
    eo = expr.get("eyes", 0.85)
    mouth = expr.get("mouth", 0.0)
    gz = expr.get("gaze", (0.0, 0.0))
    fa = lambda a, b: cam.project(np.array([_surf(rig, a, b)[0]]))[0][0] - org

    def surf_poly(a0, b0, rx, ry, n=12, rot=0.0):
        pts = []
        for t in np.linspace(0, 2 * math.pi, n, endpoint=False):
            a = a0 + rx * math.cos(t) * math.cos(rot) - ry * math.sin(t) * math.sin(rot)
            b = b0 + rx * math.cos(t) * math.sin(rot) + ry * math.sin(t) * math.cos(rot)
            pts.append(_surf(rig, a, b)[0])
        return cam.project(np.array(pts))[0] - org

    # top-light eye sockets, under-brow shadow, under-nose and under-lip shadows
    fx = min(1.0, facing * 1.2)
    sock = col8(fog_mix(skin * (AMBIENT * 1.5 + 0.004 + 0.16 * E * AMBER), dist, fog))
    for s in (1, -1):
        _fill(layer, surf_poly(s * 0.034, 0.012, 0.026, 0.017), sock)
    # nose highlight (lit tip) and shadow beneath it
    ntip = rig.local([0, -0.014, 0.1])
    lit = col8(fog_mix(skin * (AMBIENT + 0.65 * E * AMBER) * 1.0, dist, fog))
    xy, _ = cam.project(np.array([ntip + rig.Hb @ np.array([0, 0.012, 0.0]) , ntip]))
    _fill(layer, surf_poly(0, 0.0, 0.010, 0.03, 8), lit)
    _fill(layer, surf_poly(0, -0.036, 0.016, 0.0075, 8), dark)
    # eyes
    for s in (1, -1):
        scl = col8(fog_mix(np.array([0.40, 0.36, 0.30]) * (AMBIENT * 1.2 + 0.05 + 0.25 * E * AMBER), dist, fog))
        _fill(layer, surf_poly(s * 0.034, 0.012, 0.0185, 0.0095 * eo + 0.002), scl)
        ia, ib = s * 0.034 + gz[0] * 0.008, 0.012 + gz[1] * 0.004
        iris = col8(fog_mix(np.array([0.018, 0.012, 0.009]), dist, fog))
        _fill(layer, surf_poly(ia, ib, 0.0082, min(0.0082, 0.0095 * eo + 0.001)), iris)
        if E > 0.12:
            cp = fa(ia - 0.003, ib + 0.003)
            cv2.circle(layer, (int(cp[0]), int(cp[1])), max(1, int(0.0014 * ppm)), col8(fog_mix(AMBER * 0.6, dist, fog)), -1, cv2.LINE_AA)
        # brows
        hair = col8(fog_mix(np.array(C_HAIR) * 1.5 + 0.004, dist, fog))
        inner_y = 0.047 + 0.014 * brow - 0.013 * furrow
        outer_y = 0.054 + 0.010 * brow + 0.006 * furrow
        bp = [_surf(rig, s * 0.012, inner_y)[0], _surf(rig, s * 0.030, 0.5 * (inner_y + outer_y) + 0.004 + 0.004 * brow)[0],
              _surf(rig, s * 0.058, outer_y - 0.003)[0]]
        xyb, _ = cam.project(np.array(bp))
        _line(layer, xyb - org, hair, 0.0085 * ppm)
    # mouth
    my = -0.060
    corner = -0.003 - 0.004 * furrow
    ml = []
    for a in np.linspace(-0.027, 0.027, 7):
        ml.append(_surf(rig, a, my + corner * (abs(a) / 0.027) ** 2 * -1.0 + 0.0)[0])
    xym, _ = cam.project(np.array(ml))
    if mouth > 0.05:
        up = [_surf(rig, a, my + 0.003)[0] for a in np.linspace(-0.022, 0.022, 7)]
        lo = [_surf(rig, a, my + 0.003 - 0.016 * mouth * (1 - (a / 0.026) ** 2))[0] for a in np.linspace(0.022, -0.022, 7)]
        poly, _ = cam.project(np.array(up + lo))
        _fill(layer, poly - org, col8(fog_mix(np.array([0.012, 0.006, 0.005]), dist, fog)))
    _line(layer, xym - org, col8(fog_mix(skin * 0.35 * (AMBIENT + 0.15 * E * AMBER) + 0.003, dist, fog)), 0.0045 * ppm)
