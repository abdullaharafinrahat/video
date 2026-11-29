"""world.py - the roadside night environment, generated entirely from procedural noise and vector paths."""
import os
import math
import numpy as np
import cv2
from core import (W, H, fbm, srgb8, col8, fog_mix, FOG_COL, AMBIENT, AMBER, LAMP, LAMP_R0, LAMP_GAIN, lamp_E,
                  smooth, clamp)
import figures as F
from shadow import ground_proj

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
X0, X1, Z0, Z1, RES = -14.0, 7.0, -36.0, 40.0, 0.025
SKY_H = srgb8(FOG_COL)          # horizon haze colour (display space)
FOG_D = 0.030
_LUT = (255.0 * (np.arange(4096) / 4095.0) ** (1 / 2.2)).astype(np.uint8)


def _tile(a, nz, nx):
    r = int(math.ceil(nz / a.shape[0])); c = int(math.ceil(nx / a.shape[1]))
    return np.tile(a, (r, c))[:nz, :nx]


def _hash(a, b):
    v = np.sin(a * 12.9898 + b * 78.233) * 43758.5453
    return v - np.floor(v)


# ====================================================================== ground atlas
def make_atlas():
    rng = np.random.default_rng(7)
    nx, nz = int((X1 - X0) / RES), int((Z1 - Z0) / RES)
    xs = X0 + (np.arange(nx) + 0.5) * RES
    zs = Z0 + (np.arange(nz) + 0.5) * RES
    ci = lambda x: int((x - X0) / RES)
    n1 = _tile(fbm(1024, 8, 6, 1), nz, nx)
    n2 = _tile(fbm(1024, 64, 4, 2), nz, nx)
    sp = rng.random((nz, nx)).astype(np.float32)
    alb = np.zeros((nz, nx, 3), np.float32)
    Z = zs[:, None]

    def put(c0, c1, gray, tint):
        alb[:, c0:c1] = gray[:, c0:c1, None] * np.array(tint, np.float32)

    # asphalt
    wear = 1 + 0.20 * np.exp(-((xs + 4.2) / 0.55) ** 2) + 0.20 * np.exp(-((xs + 9.0) / 0.55) ** 2)
    stain = 1 - 0.45 * smooth((n2 - 0.70) / 0.10)
    asph = 0.095 * (0.6 + 0.8 * n1) * (0.80 + 0.40 * sp) * wear[None, :] * stain
    put(0, ci(-1.75), asph, (1.0, 0.95, 0.88))
    # repair patches
    for _ in range(9):
        px, pz = rng.uniform(-10.5, -2.5), rng.uniform(Z0 + 2, Z1 - 2)
        w, l = rng.uniform(0.6, 1.6), rng.uniform(1.5, 4.0)
        a0, a1, b0, b1 = ci(px), ci(px + w), int((pz - Z0) / RES), int((pz + l - Z0) / RES)
        alb[b0:b1, a0:a1] *= 0.62
        alb[b0:b0 + 2, a0:a1] *= 1.6
    # gutter, curb
    put(ci(-1.75), ci(-1.45), 0.030 * (0.5 + n2) * (0.8 + 0.4 * sp), (1.0, 0.94, 0.84))
    put(ci(-1.45), ci(-1.25), 0.150 * (0.7 + 0.5 * n2), (1.0, 0.97, 0.90))
    # sidewalk slabs (uneven, stained, jointed)
    c0, c1 = ci(-1.25), ci(1.35)
    Xs = xs[None, c0:c1]
    kz = np.floor(Z / 1.1)
    fz = Z / 1.1 - kz
    kx = (Xs > 0.05).astype(np.float32)
    ht = _hash(kz, kx)
    tone = 0.78 + 0.45 * ht
    ramp = 1 + 0.16 * (fz - 0.5) * (ht - 0.5) * 2 + 0.10 * ((Xs - 0.05) / 1.3) * (_hash(kz, kx + 3) - 0.5)
    side = 0.19 * (0.70 + 0.55 * n1[:, c0:c1]) * (0.88 + 0.24 * sp[:, c0:c1]) * tone * ramp
    jz = np.minimum(fz, 1 - fz) * 1.1
    jx = np.abs(Xs - 0.05)
    joint = (jz < 0.011) | (jx < 0.011)
    side = np.where(joint, side * 0.28, side)
    alb[:, c0:c1] = side[..., None] * np.array((1.0, 0.97, 0.90), np.float32)
    # dirt / grass beyond the pavement
    c2 = ci(1.35)
    t = smooth((n1[:, c2:] - 0.5) / 0.3)
    col_o = np.array((0.021, 0.029, 0.011), np.float32)
    col_b = np.array((0.052, 0.040, 0.024), np.float32)
    dirt = (col_o[None, None] * (1 - t[..., None]) + col_b[None, None] * t[..., None]) * (0.45 + 1.1 * n2[:, c2:, None])
    alb[:, c2:] = dirt
    # shelter concrete pad
    a0, a1, b0, b1 = ci(1.35), ci(3.35), int((-6.4 - Z0) / RES), int((-1.4 - Z0) / RES)
    pad = 0.130 * (0.8 + 0.4 * n2[b0:b1, a0:a1]) * (0.9 + 0.2 * sp[b0:b1, a0:a1])
    alb[b0:b1, a0:a1] = pad[..., None] * np.array((1.0, 0.97, 0.91), np.float32)
    # road markings (faded)
    chip = (sp > 0.22) * (0.55 + 0.9 * n2)
    el = (xs > -1.98) & (xs < -1.84)
    mk = np.array((0.26, 0.23, 0.15), np.float32)
    alb[:, el] = alb[:, el] * (1 - chip[:, el, None]) + mk * chip[:, el, None]
    cl = (xs > -6.78) & (xs < -6.64)
    dash = (((zs - Z0) % 9.0) < 3.4)[:, None] * chip
    alb[:, cl] = alb[:, cl] * (1 - dash[:, cl, None]) + mk * dash[:, cl, None]
    # cracks (random walks with branching)
    cr = np.zeros((nz, nx), np.uint8)

    def crack(x, z, ang, steps, depth=0):
        pts = [(x, z)]
        for _ in range(steps):
            ang += rng.normal(0, 0.35)
            x += math.cos(ang) * rng.uniform(0.04, 0.10)
            z += math.sin(ang) * rng.uniform(0.04, 0.10)
            pts.append((x, z))
            if depth < 2 and rng.random() < 0.025:
                crack(x, z, ang + rng.choice([-1, 1]) * rng.uniform(0.5, 1.2), int(steps * 0.35), depth + 1)
        p = np.array([[(a - X0) / RES, (b - Z0) / RES] for a, b in pts])
        cv2.polylines(cr, [np.round(p).astype(np.int32)], False, 255, 1, cv2.LINE_AA)

    for _ in range(70):
        crack(rng.uniform(-11, -2.2), rng.uniform(Z0 + 1, Z1 - 1), rng.uniform(0, 6.28), int(rng.integers(40, 220)))
    for _ in range(26):
        crack(rng.uniform(-1.2, 1.3), rng.uniform(Z0 + 1, Z1 - 1), rng.uniform(0, 6.28), int(rng.integers(15, 70)))
    for _ in range(14):   # alligator cracking by the curb
        zc = rng.uniform(-14, 6)
        for _ in range(6):
            crack(rng.uniform(-2.8, -1.9), zc + rng.uniform(-1, 1), rng.uniform(0, 6.28), 25)
    crf = cv2.GaussianBlur(cr.astype(np.float32) / 255.0, (0, 0), 0.7)
    alb *= (1 - 0.72 * np.clip(crf * 1.6, 0, 1))[..., None]
    # stones, grit, leaves
    for _ in range(2600):
        x = rng.choice([rng.uniform(-3.0, -1.3), rng.uniform(-1.3, 1.4), rng.uniform(1.4, 3.5)])
        z = rng.uniform(Z0 + 1, Z1 - 1)
        px, pz = int((x - X0) / RES), int((z - Z0) / RES)
        r = int(rng.choice([1, 1, 1, 2, 2, 3]))
        g = rng.uniform(0.07, 0.24)
        cv2.circle(alb, (px + 1, pz + 1), r, (g * 0.25,) * 3, -1)
        cv2.circle(alb, (px, pz), r, (g * 1.02, g * 0.97, g * 0.88), -1)
    for _ in range(900):
        x = rng.choice([rng.uniform(-1.8, -1.2), rng.uniform(-1.2, 1.3)])
        z = rng.uniform(Z0 + 1, Z1 - 1)
        px, pz = int((x - X0) / RES), int((z - Z0) / RES)
        cv2.ellipse(alb, (px, pz), (int(rng.integers(2, 6)), int(rng.integers(1, 3))), float(rng.uniform(0, 180)), 0, 360,
                    (0.050, 0.030, 0.012), -1, cv2.LINE_AA)
    # manhole
    mx, mz = int((-4.1 - X0) / RES), int((-1.3 - Z0) / RES)
    cv2.circle(alb, (mx, mz), 13, (0.022, 0.021, 0.020), -1, cv2.LINE_AA)
    cv2.circle(alb, (mx, mz), 13, (0.075, 0.07, 0.062), 1, cv2.LINE_AA)
    for k in range(-9, 10, 3):
        cv2.line(alb, (mx - 9, mz + k), (mx + 9, mz + k), (0.045, 0.043, 0.04), 1)
    return alb.astype(np.float32)


def get_atlas():
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, "atlas.npy")
    if not os.path.exists(p):
        np.save(p, make_atlas())
    return np.load(p)


# ====================================================================== panorama skyline
WP, HP, ROW0, DEG = 8192, 480, 440, 0.05


def make_pano():
    rng = np.random.default_rng(11)
    far = np.zeros((HP, WP, 4), np.uint8)
    trees = np.zeros((HP, WP, 4), np.uint8)
    cols = np.arange(WP)
    az = (cols / WP) * 360 - 180

    def paint(layer, hprof, color, alpha=255):
        rows = np.arange(HP)[:, None]
        m = (rows >= (ROW0 - hprof)[None, :]) & (rows <= ROW0 + 2)
        layer[m] = (*color, alpha)

    # distant hills
    hl = fbm(1024, 8, 5, 21)[0]
    hl = np.interp(np.arange(WP), np.linspace(0, WP, 1024), hl)
    paint(far, 10 + 34 * hl, (31, 30, 26))
    # faint buildings with a few warm windows
    prof = np.zeros(WP)
    x = 0
    while x < WP:
        w = int(rng.integers(35, 170))
        cl = 0.55 + 0.65 * max(0.0, math.cos(math.radians(az[min(x, WP - 1)] - 82)))
        hh = float(rng.uniform(25, 150)) * cl
        prof[x:x + w] = np.maximum(prof[x:x + w], hh)
        if rng.random() < 0.25:
            ww = int(w * 0.35)
            prof[x + 5:x + 5 + ww] = np.maximum(prof[x + 5:x + 5 + ww], hh + rng.uniform(10, 30))
        x += w + int(rng.integers(0, 40))
    paint(far, prof, (26, 25, 22))
    for _ in range(430):
        x = int(rng.integers(0, WP))
        if prof[x] > 40:
            y = int(ROW0 - rng.uniform(8, prof[x] - 6))
            if far[y, x, 3] and tuple(far[y, x, :3]) == (26, 25, 22):
                cv2.rectangle(far, (x, y), (x + 2, y + 3), (118, 82, 44, 255), -1)
    # antenna / tower
    for x in (2700, 3300, 6100, 6320):
        h = int(prof[x]) + 60
        cv2.line(far, (x, ROW0 - int(prof[x])), (x, ROW0 - h), (26, 25, 22, 255), 2)
    far[..., :3] = cv2.GaussianBlur(far[..., :3], (0, 0), 1.2)
    far[..., 3] = cv2.GaussianBlur(far[..., 3], (0, 0), 1.0)
    # mid tree line (leafy crowns)
    tl = np.zeros((HP, WP), np.uint8)
    x = 0
    base = fbm(1024, 16, 4, 31)[0]
    base = np.interp(np.arange(WP), np.linspace(0, WP, 1024), base)
    while x < WP:
        r = int(rng.uniform(22, 70))
        h = 38 + 70 * base[x % WP] + rng.uniform(0, 30)
        cv2.circle(tl, (x, int(ROW0 - h)), r, 255, -1, cv2.LINE_AA)
        x += int(r * rng.uniform(0.7, 1.4))
    tl[ROW0 - 90:ROW0 + 3] = np.maximum(tl[ROW0 - 90:ROW0 + 3], 255 * (np.arange(ROW0 - 90, ROW0 + 3)[:, None] > 0) * (tl[ROW0 - 91:ROW0 + 2] > 0))
    tl[ROW0 + 1:] = 0
    tl = cv2.GaussianBlur(tl, (0, 0), 1.4)
    trees[..., :3] = (15, 16, 13)
    trees[..., 3] = tl
    return far, trees


def get_pano():
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, "pano.npz")
    if not os.path.exists(p):
        f, t = make_pano()
        np.savez(p, far=f, trees=t)
    d = np.load(p)
    return d["far"], d["trees"]


# ====================================================================== static scene description
def box_pts(c, h):
    c, h = np.asarray(c, float), np.asarray(h, float)
    return np.array([c + h * np.array([sx, sy, sz]) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])


FACES = [((0, 1, 3, 2), (-1, 0, 0)), ((4, 5, 7, 6), (1, 0, 0)), ((0, 1, 5, 4), (0, -1, 0)),
         ((2, 3, 7, 6), (0, 1, 0)), ((0, 2, 6, 4), (0, 0, -1)), ((1, 3, 7, 5), (0, 0, 1))]

METAL = (0.050, 0.052, 0.050)
METAL_DK = (0.026, 0.027, 0.027)
WOODC = (0.075, 0.052, 0.030)
GLASS = (0.012, 0.015, 0.015)
POSTER = (0.11, 0.085, 0.055)
SIGN_C = (0.095, 0.030, 0.018)

# (name, centre, half-size, colour)
BOXES = [
    ("pole", (1.25, 2.25, 0.0), (0.045, 2.25, 0.045), METAL_DK),
    ("poleb", (1.25, 0.45, 0.0), (0.075, 0.45, 0.075), METAL_DK),
    ("arm", (1.00, 4.43, 0.0), (0.27, 0.025, 0.025), METAL_DK),
    ("arm2", (0.80, 4.36, 0.0), (0.09, 0.03, 0.03), METAL_DK),
    ("head", (0.70, 4.27, 0.0), (0.31, 0.05, 0.135), METAL),
    ("roof", (2.25, 2.52, -3.9), (0.95, 0.055, 2.25), METAL),
    ("p1", (1.62, 1.25, -1.95), (0.035, 1.25, 0.035), METAL),
    ("p2", (1.62, 1.25, -5.85), (0.035, 1.25, 0.035), METAL),
    ("p3", (2.92, 1.25, -1.95), (0.035, 1.25, 0.035), METAL),
    ("p4", (2.92, 1.25, -5.85), (0.035, 1.25, 0.035), METAL),
    ("back", (2.95, 1.30, -3.9), (0.012, 1.0, 1.95), GLASS),
    ("end", (2.25, 1.30, -5.88), (0.68, 1.0, 0.012), GLASS),
    ("poster", (2.93, 1.45, -3.3), (0.006, 0.55, 0.42), POSTER),
    ("poster2", (2.93, 1.0, -4.6), (0.006, 0.35, 0.28), (0.12, 0.10, 0.075)),
    ("bench_a", (2.40, 0.46, -3.9), (0.065, 0.014, 1.30), WOODC),
    ("bench_b", (2.54, 0.46, -3.9), (0.065, 0.014, 1.30), WOODC),
    ("bench_c", (2.68, 0.46, -3.9), (0.065, 0.014, 1.30), WOODC),
    ("bback_a", (2.84, 0.64, -3.9), (0.012, 0.04, 1.30), WOODC),
    ("bback_b", (2.85, 0.76, -3.9), (0.012, 0.04, 1.30), WOODC),
    ("bback_c", (2.86, 0.88, -3.9), (0.012, 0.04, 1.30), WOODC),
    ("leg1", (2.45, 0.22, -2.7), (0.022, 0.22, 0.03), METAL_DK),
    ("leg2", (2.45, 0.22, -3.9), (0.022, 0.22, 0.03), METAL_DK),
    ("leg3", (2.45, 0.22, -5.1), (0.022, 0.22, 0.03), METAL_DK),
    ("leg4", (2.80, 0.22, -2.7), (0.022, 0.22, 0.03), METAL_DK),
    ("leg5", (2.80, 0.22, -3.9), (0.022, 0.22, 0.03), METAL_DK),
    ("leg6", (2.80, 0.22, -5.1), (0.022, 0.22, 0.03), METAL_DK),
    ("sign_pole", (0.95, 1.3, 3.6), (0.03, 1.3, 0.03), METAL_DK),
    ("sign", (0.95, 2.45, 3.6), (0.014, 0.30, 0.25), SIGN_C),
    ("sign_i", (0.934, 2.45, 3.6), (0.003, 0.20, 0.17), (0.34, 0.31, 0.24)),
    ("sign_i2", (0.931, 2.40, 3.6), (0.002, 0.10, 0.12), SIGN_C),
    ("bin", (1.75, 0.45, 0.9), (0.18, 0.45, 0.18), (0.035, 0.045, 0.03)),
]
BOX_DATA = {n: (np.array(c, float), np.array(h, float), col) for n, c, h, col in BOXES}

# shadow casters (convex point sets)
CASTERS = [box_pts(*BOX_DATA[n][:2]) for n in ("roof", "p1", "p2", "p3", "p4", "sign_pole", "sign",
                                               "bin", "end", "back", "bench_a", "bback_b", "leg2", "leg5")]
_u = F.U
CASTERS.append(np.vstack([np.array([1.25, 0.0, 0.0]) + 0.075 * _u, np.array([1.25, 3.3, 0.0]) + 0.05 * _u]))

BUSHES = [(1.9, -0.85, 0.85), (1.7, 0.2, 0.6), (3.6, -7.2, 1.1), (2.4, 2.4, 0.9), (4.5, 5.0, 1.2), (3.0, -9.0, 1.0),
          (-1.6, 9.0, 0.5), (1.8, 8.5, 0.8)]


def make_trees():
    rng = np.random.default_rng(5)
    trees = []
    zs = np.arange(-46, 44, 4.6)
    for z in zs:
        for x0 in (rng.uniform(5.5, 8.5), rng.uniform(10.5, 15.5)):
            trees.append((x0, z + rng.uniform(-1.8, 1.8), rng.uniform(6.5, 11.0)))
    for z in np.arange(-46, 44, 6.5):
        trees.append((rng.uniform(-24, -17), z + rng.uniform(-2, 2), rng.uniform(7, 11)))
    out = []
    for (x, z, h) in trees:
        n = 15
        ang = rng.uniform(0, 2 * math.pi, n)
        rr = np.sqrt(rng.uniform(0.05, 1.0, n))
        off = np.stack([np.cos(ang) * rr, np.sin(ang) * rr], 1)
        brad = rng.uniform(0.38, 0.62, n)
        rad = rng.uniform(0.75, 1.15, (n, 11))
        out.append(dict(x=x, z=z, h=h, ch=h * 0.72, rx=rng.uniform(2.0, 3.3), ry=rng.uniform(2.3, 3.6), off=off, brad=brad,
                        rad=rad, tr=rng.uniform(0.16, 0.30), ph=rng.uniform(0, 6.28)))
    for (x, z, r) in BUSHES:
        n = 9
        ang = rng.uniform(0, 2 * math.pi, n)
        rr = np.sqrt(rng.uniform(0.05, 1.0, n))
        off = np.stack([np.cos(ang) * rr, np.abs(np.sin(ang)) * rr], 1)
        out.append(dict(x=x, z=z, h=0.0, ch=r * 0.55, rx=r, ry=r * 0.65, off=off, brad=rng.uniform(0.4, 0.6, n),
                        rad=rng.uniform(0.75, 1.15, (n, 11)), tr=0.0, ph=rng.uniform(0, 6.28), bush=True))
    return out


def make_grass():
    rng = np.random.default_rng(3)
    P = []
    def add(n, xr, zr, hr, lean):
        x = rng.uniform(*xr, n); z = rng.uniform(*zr, n)
        h = rng.uniform(*hr, n)
        P.append(np.stack([x, z, h, rng.uniform(0, 6.28, n), rng.uniform(*lean, n), rng.uniform(0, 6.28, n), rng.uniform(0.6, 1.4, n)], 1))
    add(2800, (1.40, 6.0), (-18, 16), (0.22, 0.65), (0.1, 0.35))
    add(900, (-1.80, -1.30), (-26, 22), (0.07, 0.26), (0.1, 0.5))
    add(70, (-1.80, -1.30), (-26, 22), (0.4, 0.65), (0.2, 0.6))
    add(180, (-1.25, 1.35), (-26, 22), (0.05, 0.16), (0.1, 0.4))     # weeds in pavement joints
    g = np.vstack(P)
    keep = ~((g[:, 0] > 1.3) & (g[:, 0] < 3.4) & (g[:, 1] > -6.5) & (g[:, 1] < -1.3))
    return g[keep]


# ====================================================================== the renderer
class World:
    def __init__(self):
        self.atlas0 = get_atlas()
        self.atlas1 = cv2.resize(self.atlas0, (self.atlas0.shape[1] // 4, self.atlas0.shape[0] // 4), interpolation=cv2.INTER_AREA)
        self.fine = fbm(512, 64, 3, 9)
        self.fogtex = fbm(512, 4, 5, 13)
        self.cloud = fbm(512, 4, 5, 17)
        self.pano_far, self.pano_trees = get_pano()
        self.trees = make_trees()
        self.grass = make_grass()
        self.rng = np.random.default_rng(0)

    # ------------------------------------------------------------- sky + skyline (half res)
    def sky(self, cam, t, flick):
        xs, ys = cam.pixel_axes(2)
        dx, dy, dz = cam.dir_xyz(xs, ys)
        hz = np.hypot(dx, dz)
        az = np.arctan2(dx, dz)
        el = np.degrees(np.arctan2(dy, hz))
        e = np.clip(el / 24.0, 0, 1)
        k = (1 - np.power(1 - e, 2.2))[..., None]
        top = np.array([12, 12, 13], np.float32)
        sky = SKY_H[None, None] * (1 - k) + top[None, None] * k
        azd = np.degrees(az)
        glow = np.exp(-np.maximum(el, 0) / 5.0) * (0.35 + 0.65 * np.cos(np.radians(azd - 8)) ** 2)
        sky = sky + glow[..., None] * np.array([14, 7, 1.5], np.float32) * (0.6 + 0.4 * flick)
        # slow clouds
        cm = np.stack([(azd * 3.2 + t * 2.0) % 512, (np.clip(el, -2, 40) * 7.0) % 512], -1).astype(np.float32)
        cl = cv2.remap(self.cloud, cm[..., 0], cm[..., 1], cv2.INTER_LINEAR)
        sky = sky + ((cl - 0.5) * 16 * np.clip(el / 6.0, 0, 1))[..., None] * np.array([1.0, 0.95, 0.85], np.float32)
        # skyline layers
        mx = ((az + math.pi) / (2 * math.pi) * WP).astype(np.float32)
        my = ((24.0 - el) / DEG - (HP - ROW0) * 0 ).astype(np.float32)
        my = (ROW0 - el / DEG).astype(np.float32)
        valid = (my > 0) & (my < HP - 1)
        for layer, sway in ((self.pano_far, 0.0), (self.pano_trees, 1.0)):
            mxx = mx + (sway * 2.4 * np.sin(0.8 * t + my * 0.035) * np.clip((ROW0 - my) / 160.0, 0, 1)).astype(np.float32)
            rgba = cv2.remap(layer, mxx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
            a = rgba[..., 3:4] / 255.0 * valid[..., None]
            c = rgba[..., :3]
            # lamp-lit haze on the silhouettes right in front of the pool
            sky = sky * (1 - a) + c * a
        return sky

    # ------------------------------------------------------------- ground
    def ground(self, cam, t, flick, mask, lift, feet, static_mask):
        xs, ys = cam.pixel_axes(1)
        dy_row = cam.f[1] + cam.u[1] * ys
        rows = np.where(dy_row < -1e-4)[0]
        if len(rows) == 0:
            return None, H
        r_h = int(rows[0])
        ysr = ys[r_h:]
        dyr = dy_row[r_h:]
        tr = (-cam.eye[1] / dyr).astype(np.float32)
        tr = np.minimum(tr, 2000.0)
        ex = (cam.f[0] + cam.u[0] * ysr) * tr
        ez = (cam.f[2] + cam.u[2] * ysr) * tr
        X = (cam.eye[0] + ex)[:, None] + (cam.r[0] * xs)[None, :] * tr[:, None]
        Z = (cam.eye[2] + ez)[:, None] + (cam.r[2] * xs)[None, :] * tr[:, None]
        X = X.astype(np.float32); Z = Z.astype(np.float32)
        dist = (tr[:, None] * np.sqrt(1 + xs[None, :] ** 2 + ysr[:, None] ** 2)).astype(np.float32)
        # albedo (two mip levels + fine grain close to the camera)
        foot = dist / cam.fpx
        mapx = ((X - X0) / RES).astype(np.float32)
        mapy = ((Z - Z0) / RES).astype(np.float32)
        a0 = cv2.remap(self.atlas0, mapx, mapy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        a1 = cv2.remap(self.atlas1, mapx * 0.25, mapy * 0.25, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        wm = smooth((foot - 0.03) / 0.07)[..., None]
        alb = a0 * (1 - wm) + a1 * wm
        fx = np.mod(X / 0.006, 512).astype(np.float32); fy = np.mod(Z / 0.006, 512).astype(np.float32)
        fine = cv2.remap(self.fine, fx, fy, cv2.INTER_LINEAR)
        amp = (0.55 * (1 - smooth((foot - 0.004) / 0.02)))[..., None]
        alb = alb * (1 + amp * (fine[..., None] - 0.5) * 2.0)
        # lighting from the streetlight, with the shadow mask
        rx = X - LAMP[0]; rz = Z - LAMP[2]
        d2 = rx * rx + rz * rz + LAMP[1] ** 2
        E = (LAMP_GAIN * flick * LAMP_R0 ** 2 / d2) * (LAMP[1] / np.sqrt(d2))
        S = None
        if mask is not None:
            m = mask[r_h:].astype(np.float32) * (1 / 255.0)
            half = cv2.resize(mask, (W // 2, H // 2), interpolation=cv2.INTER_AREA)
            soft = cv2.resize(cv2.GaussianBlur(half, (0, 0), 5.5), (W, H), interpolation=cv2.INTER_LINEAR)[r_h:].astype(np.float32) * (1 / 255.0)
            df = np.sqrt((X - feet[0]) ** 2 + (Z - feet[1]) ** 2)
            w = np.clip(df / 2.6, 0, 1) * 0.85 * (1 - smooth(lift))
            S = (m * (1 - w) + soft * w) * (1 - smooth(lift))
        if static_mask is not None:
            sm = cv2.resize(cv2.GaussianBlur(cv2.resize(static_mask, (W // 2, H // 2), interpolation=cv2.INTER_AREA), (0, 0), 3.0),
                            (W, H), interpolation=cv2.INTER_LINEAR)[r_h:].astype(np.float32) * (1 / 255.0)
            S = sm if S is None else 1 - (1 - S) * (1 - sm)
        lit = E * (1 - 0.96 * S) if S is not None else E
        # slow wind-borne branch shadows across the pavement
        lin = alb * (AMBIENT[None, None] * 1.1 + lit[..., None] * AMBER[None, None])
        # fog (with drifting density)
        fm = np.mod(np.stack([X * 18.0 + t * 9.0, Z * 18.0 - t * 5.0], -1), 512).astype(np.float32)
        ft = cv2.remap(self.fogtex, fm[..., 0], fm[..., 1], cv2.INTER_LINEAR)
        f = 1 - np.exp(-(FOG_D * 1.05) * dist * (0.82 + 0.36 * ft))
        lin = lin * (1 - f[..., None]) + FOG_COL[None, None] * f[..., None]
        idx = (np.clip(lin, 0, 1) * 4095).astype(np.int32)
        return _LUT[idx], r_h

    # ------------------------------------------------------------- objects
    def _shade(self, base, P, n, flick, dist, k=1.0):
        E = float(lamp_E(P, n, flick))
        lin = np.asarray(base, float) * (AMBIENT * 1.35 + 0.0025 + AMBER * E * k)
        return col8(fog_mix(lin, dist, FOG_D))

    def draw_box(self, img, cam, name, flick, shade_k=1.0):
        c, h, base = BOX_DATA[name]
        pts = box_pts(c, h)
        xy, z = cam.project(pts)
        if z.max() < 0.2:
            return
        ex = []
        for idx, n in FACES:
            fc = c + np.array(n) * h
            if np.dot(n, cam.eye - fc) <= 0:
                continue
            ex.append((np.linalg.norm(fc - cam.eye), idx, n, fc))
        ex.sort(key=lambda a: -a[0])
        for dist, idx, n, fc in ex:
            col = self._shade(base, fc, np.array(n, float), flick, dist, shade_k)
            cv2.fillPoly(img, [np.round(xy[list(idx)] * 16).astype(np.int32)], col, cv2.LINE_AA, 4)

    def draw_cap(self, img, cam, p0, p1, r0, r1, base, flick):
        pts, nrm = F.cap(p0, p1, r0, r1)
        xy, z = cam.project(pts)
        if z.max() < 0.2:
            return
        ctr = (np.asarray(p0) + np.asarray(p1)) / 2
        dist = np.linalg.norm(ctr - cam.eye)
        ld = F.unit(LAMP - ctr)
        E0 = float(lamp_E(ctr, ld, flick))
        view = cam.eye - pts
        view /= np.linalg.norm(view, axis=1, keepdims=True)
        vis = np.einsum("ij,ij->i", nrm, view) > -0.1
        ndl = nrm @ ld
        amb = AMBIENT * 1.35 + 0.0025
        cs = [col8(fog_mix(np.asarray(base) * (amb + AMBER * E0 * k), dist, FOG_D)) for k in (0.0, 0.3, 1.0)]
        hull = F._hull(xy)
        F._fill(img, hull, cs[0])
        for thr, c in ((-0.15, cs[1]), (0.45, cs[2])):
            m = vis & (ndl > thr)
            if m.sum() >= 3:
                F._fill(img, F._hull(xy[m]), c)

    def draw_tree(self, img, cam, tr, t, flick):
        base = np.array([tr["x"], 0.0, tr["z"]])
        cen = np.array([tr["x"], tr["ch"], tr["z"]])
        xy0, z0 = cam.project(np.array([cen]))
        d = float(z0[0])
        if d < 0.8 or d > 95:
            return
        ppm = cam.fpx / d
        margin = (tr["rx"] + 1.0) * ppm
        if xy0[0, 0] < -margin or xy0[0, 0] > W + margin or xy0[0, 1] < -margin * 2 or xy0[0, 1] - tr["ry"] * ppm > H:
            return
        dist = float(np.linalg.norm(cen - cam.eye))
        E = float(lamp_E(cen, F.unit(LAMP - cen), flick))
        amb = AMBIENT * 1.2 + 0.002
        leaf = np.array([0.030, 0.040, 0.016])
        c_dark = col8(fog_mix(leaf * amb * 1.0, dist, FOG_D))
        c_lit = col8(fog_mix(leaf * (amb + AMBER * E * 0.9), dist, FOG_D))
        c_mid = col8(fog_mix(leaf * (amb + AMBER * E * 0.3), dist, FOG_D))
        if not tr.get("bush") and tr["h"] > 0:
            tcol = col8(fog_mix(np.array([0.025, 0.020, 0.015]) * (amb + AMBER * E * 0.6), dist, FOG_D))
            top = np.array([tr["x"], tr["ch"] * 1.05, tr["z"]])
            xyt, _ = cam.project(np.array([base, top]))
            r0, r1 = tr["tr"] * ppm, tr["tr"] * 0.55 * ppm
            nrm = np.array([-(xyt[1, 1] - xyt[0, 1]), xyt[1, 0] - xyt[0, 0]]); nrm /= np.linalg.norm(nrm) + 1e-6
            poly = np.array([xyt[0] + nrm * r0, xyt[0] - nrm * r0, xyt[1] - nrm * r1, xyt[1] + nrm * r1])
            F._fill(img, poly, tcol)
        lamp2d, _ = cam.project(np.array([LAMP]))
        toward = lamp2d[0] - xy0[0]
        toward /= np.linalg.norm(toward) + 1e-6
        ang = np.linspace(0, 2 * math.pi, 11, endpoint=False)
        cs, sn = np.cos(ang), np.sin(ang)
        for i, (o, br) in enumerate(zip(tr["off"], tr["brad"])):
            sw = 0.10 * math.sin(0.9 * t + tr["ph"] + i * 0.7) * (o[1] + 1.2) * (0.5 if tr.get("bush") else 1.0)
            c = xy0[0] + np.array([(o[0] * tr["rx"] + sw) * ppm, -o[1] * tr["ry"] * ppm])
            r = br * tr["rx"] * ppm * (0.55 if not tr.get("bush") else 0.9)
            rr = tr["rad"][i] * r
            poly = np.stack([c[0] + cs * rr, c[1] + sn * rr], 1)
            F._fill(img, poly, c_dark)
            if E > 0.07:
                c2 = c + toward * r * 0.28
                poly2 = np.stack([c2[0] + cs * rr * 0.72, c2[1] + sn * rr * 0.72], 1)
                F._fill(img, poly2, c_mid)
                if E > 0.2:
                    c3 = c + toward * r * 0.42
                    poly3 = np.stack([c3[0] + cs * rr * 0.42, c3[1] + sn * rr * 0.42], 1)
                    F._fill(img, poly3, c_lit)

    def draw_grass(self, img, cam, t, flick, zlo=0.0, zhi=1e9):
        g = self.grass
        wind = np.sin(0.9 * t + 0.35 * g[:, 1] + 0.2 * g[:, 0]) + 0.45 * np.sin(2.3 * t + g[:, 3])
        off = g[:, 2] * (g[:, 4] + 0.20 * wind)
        th = g[:, 5]
        tipx = g[:, 0] + off * (np.cos(th) * 0.5 + 0.35)
        tipz = g[:, 1] + off * (np.sin(th) * 0.5 + 0.55)
        base = np.stack([g[:, 0], np.zeros(len(g)), g[:, 1]], 1)
        tip = np.stack([tipx, g[:, 2] * 0.97, tipz], 1)
        mid = np.stack([(g[:, 0] + tipx) / 2 - off * 0.05, g[:, 2] * 0.55, (g[:, 1] + tipz) / 2], 1)
        xyb, zb = cam.project(base)
        ok = (zb > max(0.6, zlo)) & (zb <= min(38, zhi)) & (xyb[:, 0] > -40) & (xyb[:, 0] < W + 40) & (xyb[:, 1] > -10) & (xyb[:, 1] < H + 150)
        idx = np.where(ok)[0]
        if len(idx) == 0:
            return
        xyt, _ = cam.project(tip[idx]); xym, _ = cam.project(mid[idx])
        xyb = xyb[idx]; zz = zb[idx]
        E = lamp_E(tip[idx], np.tile([0, 1.0, 0], (len(idx), 1)) * 0.5 + F.unit(LAMP - np.array([0.0, 0.2, 0.0])) * 0.5, flick)
        jit = g[idx, 6]
        order = np.argsort(-zz)
        for k in order:
            lin = np.array([0.020, 0.030, 0.011]) * jit[k] * (AMBIENT * 1.4 + 0.003 + AMBER * float(E[k]) * 1.1)
            c1 = col8(fog_mix(lin, zz[k], FOG_D))
            c2 = col8(fog_mix(lin * 2.2 + np.array([0.004, 0.003, 0.0]), zz[k], FOG_D))
            ppm = cam.fpx / zz[k]
            th1 = max(1, int(round(0.011 * ppm))); th2 = max(1, int(round(0.006 * ppm)))
            p = np.round(np.stack([xyb[k], xym[k], xyt[k]]) * 16).astype(np.int32)
            cv2.polylines(img, [p[:2]], False, c1, th1, cv2.LINE_AA, 4)
            cv2.polylines(img, [p[1:]], False, c2, th2, cv2.LINE_AA, 4)

    def static_shadow_mask(self, cam):
        m = np.zeros((H, W), np.uint8)
        for P in CASTERS:
            G = ground_proj(P)
            xy, z = cam.project(G)
            if z.min() < 0.4:
                continue
            cv2.fillPoly(m, [np.round(cv2.convexHull(xy).reshape(-1, 2) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        return m

    def draw_lamp_emitter(self, img, cam, flick):
        P = np.array([[0.70 + sx * 0.26, 4.215, sz * 0.10] for sx in (-1, 1) for sz in (-1, 1)])
        P[[2, 3]] = P[[3, 2]]
        xy, z = cam.project(P)
        if z.min() > 0.3:
            v = np.array([0.70, 4.215, 0.0]) - cam.eye
            if v[1] < 0:      # lens is visible from below only
                c = col8(np.array([1.0, 0.80, 0.50]) * min(1.0, 0.25 + flick))
                cv2.fillPoly(img, [np.round(xy * 16).astype(np.int32)], c, cv2.LINE_AA, 4)

    # ------------------------------------------------------------- volumetric glow around the lamp
    def glow(self, cam, t, flick):
        xs, ys = cam.pixel_axes(4)
        dx, dy, dz = cam.dir_xyz(xs, ys)
        n = np.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / n, dy / n, dz / n
        ve = LAMP - cam.eye
        de = float(np.linalg.norm(ve))
        tc = dx * ve[0] + dy * ve[1] + dz * ve[2]
        dm = np.sqrt(np.maximum(de * de - tc * tc, 0.0))
        dm = np.maximum(dm, 0.12)
        tmax = np.where(dy < -1e-3, np.minimum(-cam.eye[1] / np.minimum(dy, -1e-3), 60.0), 60.0)
        I = (np.arctan((tmax - tc) / dm) + np.arctan(tc / dm)) / dm
        fm = np.mod(np.stack([dx * 160 + t * 6, dy * 160 - t * 3], -1) * 1.0, 512).astype(np.float32)
        ft = cv2.remap(self.fogtex, fm[..., 0], fm[..., 1], cv2.INTER_LINEAR)
        g = 1 - np.exp(-0.092 * I * flick * (0.78 + 0.44 * ft))
        # lens core
        L2, zL = cam.project(np.array([LAMP + np.array([0, 0.1, 0])]))
        if zL[0] > 0.3:
            ppm = cam.fpx / zL[0] / 4.0
            X, Y = np.meshgrid(np.arange(len(xs)) + 0.5, np.arange(len(ys)) + 0.5)
            r2 = (X - L2[0, 0] / 4) ** 2 + (Y - L2[0, 1] / 4) ** 2
            core = np.exp(-r2 / (2 * (0.20 * ppm + 0.6) ** 2)) + 0.28 / (1 + r2 / ((0.9 * ppm + 1) ** 2)) ** 1.4
            g = g + core * flick * 0.85
        g = np.clip(g, 0, 1.2)
        return cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
