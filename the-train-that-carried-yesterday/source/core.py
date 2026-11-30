"""core.py - maths, noise, gradients, drawing primitives, glow/fog compositing.
Everything is procedural (NumPy + OpenCV). Frames are RGB uint8 arrays (H, W, 3)."""
import math
import numpy as np
import cv2

W, H, FPS, NF = 1920, 1080, 24, 1440
SH = 4
K = 1 << SH


# ----------------------------------------------------------------- maths
def clamp(x, a=0.0, b=1.0):
    return a if x < a else (b if x > b else x)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def smoother(t):
    t = clamp(t)
    return t * t * t * (t * (6 * t - 15) + 10)


def seg(t, a, b):
    """normalised progress of t inside [a,b]"""
    return clamp((t - a) / (b - a))


def mix(c1, c2, t):
    return tuple(c1[i] + (c2[i] - c1[i]) * t for i in range(3))


def scale_col(c, k):
    return tuple(clamp(v * k, 0, 255) for v in c)


def hash01(i, seed=0):
    x = (int(i) * 374761393 + int(seed) * 668265263) & 0xFFFFFFFF
    x = ((x ^ (x >> 13)) * 1274126177) & 0xFFFFFFFF
    x ^= x >> 16
    return (x & 0xFFFFFF) / float(0x1000000)


def vnoise1(x, seed=0):
    """smooth 1D value noise in [-1,1]"""
    i = math.floor(x)
    f = x - i
    f = f * f * (3 - 2 * f)
    return (hash01(i, seed) * (1 - f) + hash01(i + 1, seed) * f) * 2 - 1


def rng(seed):
    return np.random.default_rng(seed)


# ----------------------------------------------------------------- noise / textures
def fbm(h, w, scale, octaves=4, seed=0, persist=0.5, periodic_x=False):
    r = rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        gh = max(2, int(round(h / scale * (2 ** o))))
        gw = max(2, int(round(w / scale * (2 ** o))))
        g = r.random((gh, gw)).astype(np.float32)
        if periodic_x:
            g3 = np.tile(g, (1, 3))
            up = cv2.resize(g3, (w * 3, h), interpolation=cv2.INTER_CUBIC)[:, w:2 * w]
        else:
            up = cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)
        out += up * amp
        tot += amp
        amp *= persist
    out /= tot
    out -= out.min()
    out /= max(1e-6, out.max())
    return out


def vgrad(h, w, top, bottom, gamma=1.0):
    t = np.linspace(0, 1, h, dtype=np.float32) ** gamma
    top = np.array(top, np.float32)
    bot = np.array(bottom, np.float32)
    col = top[None, :] + (bot - top)[None, :] * t[:, None]
    return np.repeat(col[:, None, :], w, axis=1)


# ----------------------------------------------------------------- drawing primitives
def _p(pts):
    return (np.asarray(pts, np.float64) * K).round().astype(np.int32)


def fill(img, pts, col, a=1.0):
    p = _p(pts)
    col = tuple(int(c) for c in col)
    if a >= 0.999:
        cv2.fillPoly(img, [p], col, cv2.LINE_AA, SH)
        return
    if a <= 0.004:
        return
    h, w = img.shape[:2]
    x0 = max(0, int(p[:, 0].min() / K) - 2)
    y0 = max(0, int(p[:, 1].min() / K) - 2)
    x1 = min(w, int(p[:, 0].max() / K) + 3)
    y1 = min(h, int(p[:, 1].max() / K) + 3)
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    sub = roi.copy()
    cv2.fillPoly(sub, [p - np.array([x0 * K, y0 * K], np.int32)], col, cv2.LINE_AA, SH)
    cv2.addWeighted(sub, a, roi, 1 - a, 0, roi)


def circle(img, x, y, r, col, a=1.0):
    if a >= 0.999:
        cv2.circle(img, (int(round(x * K)), int(round(y * K))), max(1, int(round(r * K))),
                   tuple(int(c) for c in col), -1, cv2.LINE_AA, SH)
    else:
        ellipse(img, x, y, r, r, col, a)


def ring(img, x, y, r, col, th=1):
    cv2.circle(img, (int(round(x * K)), int(round(y * K))), max(1, int(round(r * K))),
               tuple(int(c) for c in col), max(1, int(round(th))), cv2.LINE_AA, SH)


def ellipse(img, x, y, rx, ry, col, a=1.0, ang=0.0):
    if rx < 0.3 or ry < 0.3:
        return
    h, w = img.shape[:2]
    m = max(rx, ry) + 3
    x0, y0 = max(0, int(x - m)), max(0, int(y - m))
    x1, y1 = min(w, int(x + m) + 1), min(h, int(y + m) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    c = (int(round((x - x0) * K)), int(round((y - y0) * K)))
    col = tuple(int(v) for v in col)
    if a >= 0.999:
        cv2.ellipse(roi, c, (max(1, int(rx * K)), max(1, int(ry * K))), ang, 0, 360, col, -1, cv2.LINE_AA, SH)
    else:
        sub = roi.copy()
        cv2.ellipse(sub, c, (max(1, int(rx * K)), max(1, int(ry * K))), ang, 0, 360, col, -1, cv2.LINE_AA, SH)
        cv2.addWeighted(sub, a, roi, 1 - a, 0, roi)


def line(img, p1, p2, col, th=1.0, a=1.0):
    if a < 0.999:
        # thick alpha line via polygon
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        d = math.hypot(dx, dy) + 1e-6
        nx, ny = -dy / d * th / 2, dx / d * th / 2
        fill(img, [(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col, a)
        return
    cv2.line(img, (int(round(p1[0] * K)), int(round(p1[1] * K))),
             (int(round(p2[0] * K)), int(round(p2[1] * K))),
             tuple(int(c) for c in col), max(1, int(round(th))), cv2.LINE_AA, SH)


def polyline(img, pts, col, th=1.0):
    cv2.polylines(img, [_p(pts)], False, tuple(int(c) for c in col), max(1, int(round(th))), cv2.LINE_AA, SH)


def capsule(img, p1, p2, r1, r2, col, a=1.0):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    d = math.hypot(dx, dy) + 1e-6
    nx, ny = -dy / d, dx / d
    fill(img, [(p1[0] + nx * r1, p1[1] + ny * r1), (p2[0] + nx * r2, p2[1] + ny * r2),
               (p2[0] - nx * r2, p2[1] - ny * r2), (p1[0] - nx * r1, p1[1] - ny * r1)], col, a)
    if a >= 0.999:
        circle(img, p1[0], p1[1], r1, col)
        circle(img, p2[0], p2[1], r2, col)


def rect(img, x0, y0, x1, y1, col, a=1.0):
    fill(img, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], col, a)


def bezier(p0, p1, p2, p3, n=14):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = [np.array(p, np.float64) for p in (p0, p1, p2, p3)]
    return (1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3


def vgrad_rect(img, x0, y0, x1, y1, top, bot, a=1.0):
    h, w = img.shape[:2]
    X0, Y0, X1, Y1 = max(0, int(x0)), max(0, int(y0)), min(w, int(x1)), min(h, int(y1))
    if X1 <= X0 or Y1 <= Y0:
        return
    g = vgrad(Y1 - Y0, 1, top, bot)
    g = np.repeat(g, X1 - X0, axis=1)
    roi = img[Y0:Y1, X0:X1]
    if a >= 0.999:
        roi[:] = g.astype(np.uint8)
    else:
        roi[:] = (roi * (1 - a) + g * a).astype(np.uint8)


# ----------------------------------------------------------------- glow buffer (quarter-res additive light)
_SPR = {}


def _sprite(n=64, power=2.2):
    key = (n, power)
    if key not in _SPR:
        y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
        d = np.sqrt(x * x + y * y)
        s = np.clip(1 - d, 0, 1) ** power
        _SPR[key] = s.astype(np.float32)
    return _SPR[key]


class Light:
    """accumulates soft lights at 1/4 resolution then adds to the frame"""
    DS = 4

    def __init__(self):
        self.buf = np.zeros((H // self.DS, W // self.DS, 3), np.float32)

    def glow(self, x, y, rx, ry, col, k=1.0, power=2.2):
        ds = self.DS
        cx, cy, rx, ry = x / ds, y / ds, max(1.0, rx / ds), max(1.0, ry / ds)
        h, w = self.buf.shape[:2]
        x0, x1 = int(max(0, cx - rx)), int(min(w, cx + rx + 1))
        y0, y1 = int(max(0, cy - ry)), int(min(h, cy + ry + 1))
        if x1 <= x0 or y1 <= y0:
            return
        sw, sh = int(2 * rx) + 1, int(2 * ry) + 1
        spr = cv2.resize(_sprite(64, power), (max(2, sw), max(2, sh)), interpolation=cv2.INTER_LINEAR)
        ox, oy = int(cx - rx), int(cy - ry)
        part = spr[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
        part = part[:y1 - y0, :x1 - x0]
        self.buf[y0:y0 + part.shape[0], x0:x0 + part.shape[1]] += part[..., None] * (np.array(col, np.float32) * k)

    def poly(self, pts, col, k=1.0, blur=7):
        """soft polygon light (light shafts / beams)"""
        ds = self.DS
        tmp = np.zeros(self.buf.shape[:2], np.float32)
        p = (np.asarray(pts, np.float64) / ds * K).round().astype(np.int32)
        cv2.fillPoly(tmp, [p], 1.0, cv2.LINE_AA, SH)
        tmp = cv2.GaussianBlur(tmp, (0, 0), blur)
        self.buf += tmp[..., None] * (np.array(col, np.float32) * k)

    def apply(self, img, screen=True):
        up = cv2.resize(self.buf, (W, H), interpolation=cv2.INTER_LINEAR)
        if screen:  # soft-screen so highlights roll off
            base = img.astype(np.float32)
            out = 255 - (255 - base) * (255 - np.clip(up, 0, 255)) / 255.0
            img[:] = np.clip(out, 0, 255).astype(np.uint8)
        else:
            img[:] = np.clip(img.astype(np.float32) + up, 0, 255).astype(np.uint8)


# ----------------------------------------------------------------- fog / finishing
class FogTex:
    """tileable low-res drifting noise"""

    def __init__(self, seed=3, w=480, h=270):
        self.a = fbm(h, w, 60, 4, seed, 0.55, periodic_x=True)
        self.b = fbm(h, w, 25, 3, seed + 9, 0.5, periodic_x=True)
        self.w, self.h = w, h
        self.a2 = np.concatenate([self.a, self.a], 1)
        self.b2 = np.concatenate([self.b, self.b], 1)

    def sample(self, t, sa=14.0, sb=-23.0):
        oa = int((t * sa) % self.w)
        ob = int((t * sb) % self.w)
        return self.a2[:, oa:oa + self.w], self.b2[:, ob:ob + self.w]


def apply_fog(img, alpha, col):
    """alpha: (h,w) float 0..1 at any res; col rgb"""
    a = cv2.resize(alpha.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)[..., None]
    c = np.array(col, np.float32)
    f = img.astype(np.float32)
    img[:] = np.clip(f + (c - f) * a, 0, 255).astype(np.uint8)


_VIG = {}


def vignette(strength=0.45):
    if strength not in _VIG:
        y, x = np.mgrid[-1:1:(H // 4) * 1j, -1:1:(W // 4) * 1j]
        d = np.sqrt((x * 0.85) ** 2 + (y * 1.0) ** 2)
        v = 1 - strength * np.clip(d - 0.35, 0, 1) ** 1.6 * 1.6
        _VIG[strength] = cv2.resize(np.clip(v, 0, 1).astype(np.float32), (W, H))[..., None]
    return _VIG[strength]


def finish(img, frame, vig=0.5, grain=5.0, gain=(1.0, 1.0, 1.0), lift=(0, 0, 0), fade=1.0):
    """colour grade, vignette, film grain, fade"""
    f = img.astype(np.float32)
    f *= np.array(gain, np.float32)
    f += np.array(lift, np.float32)
    f *= vignette(vig)
    if grain > 0:
        r = np.random.default_rng(1000 + frame)
        g = r.standard_normal((H // 2, W // 2)).astype(np.float32) * grain
        g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
        f += g[..., None]
    f *= fade
    return np.clip(f, 0, 255).astype(np.uint8)


def blur(img, s):
    return cv2.GaussianBlur(img, (0, 0), s)
