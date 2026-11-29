"""core.py - maths utilities, procedural noise, tone mapping & compositing helpers
for THE SECOND SHADOW.  Everything in the film is generated procedurally."""
import math
import numpy as np
import cv2

W, H, FPS, NFRAMES = 1920, 1080, 24, 480
DURATION = NFRAMES / FPS

cv2.setNumThreads(1)


# ----------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return np.minimum(np.maximum(x, a), b)


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def smoother(x):
    x = clamp(x)
    return x * x * x * (x * (x * 6 - 15) + 10)


def seg(t, a, b):
    """0..1 eased progress of t inside [a,b]"""
    return smoother((t - a) / max(b - a, 1e-6))


def kf(t, keys, ease=smoother):
    """Keyframe interpolation. keys = [(time, value), ...]; value may be a number or ndarray."""
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys[:-1], keys[1:]):
        if t <= t1:
            u = ease((t - t0) / (t1 - t0))
            return lerp(np.asarray(v0, float), np.asarray(v1, float), u) if isinstance(v0, (list, tuple, np.ndarray)) else v0 + (v1 - v0) * u
    return keys[-1][1]


def tn(t, seed=0.0):
    """Deterministic smooth temporal noise in roughly [-1, 1]."""
    s = seed * 12.9898
    return (0.55 * math.sin(1.31 * t + s) + 0.30 * math.sin(2.77 * t + 1.7 * s + 1.0)
            + 0.15 * math.sin(5.13 * t + 2.3 * s + 2.0))


# ----------------------------------------------------------------- noise
def _periodic_noise(n, cells, rng):
    g = rng.random((cells, cells)).astype(np.float32)
    p = np.pad(g, 2, mode="wrap")
    s = n // cells
    big = cv2.resize(p, ((cells + 4) * s, (cells + 4) * s), interpolation=cv2.INTER_CUBIC)
    return big[2 * s:2 * s + n, 2 * s:2 * s + n]


def fbm(n, base_cells=4, octaves=5, seed=0, pers=0.5):
    """Tileable fractal value noise, n must be a power of two. Returns float32 in 0..1."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        cells = base_cells * 2 ** o
        if cells > n:
            break
        out += amp * _periodic_noise(n, cells, rng)
        tot += amp
        amp *= pers
    out /= tot
    out -= out.min()
    out /= max(out.max(), 1e-6)
    return out


# ----------------------------------------------------------------- colour
_LUT = None


def srgb8(lin):
    """linear (float, any shape ending in 3) -> display 0..255 float"""
    lin = np.clip(np.asarray(lin, np.float32), 0, 1.5)
    return 255.0 * np.power(np.minimum(lin, 1.0), 1 / 2.2)


def col8(lin):
    c = srgb8(lin)
    return (int(c[0]), int(c[1]), int(c[2]))


AMBER = np.array([1.0, 0.66, 0.34], np.float32)      # streetlight colour (warm, slightly sodium)
FOG_COL = np.array([0.0200, 0.0170, 0.0128], np.float32)
AMBIENT = np.array([0.0165, 0.0175, 0.0160], np.float32)


def fog_mix(lin, dist, density=0.030):
    f = 1.0 - math.exp(-density * float(dist))
    return lin * (1 - f) + FOG_COL * f


# ----------------------------------------------------------------- post
_VIG = None


def vignette():
    global _VIG
    if _VIG is None:
        ys = (np.arange(H, dtype=np.float32) + 0.5) / H * 2 - 1
        xs = ((np.arange(W, dtype=np.float32) + 0.5) / W * 2 - 1) * (W / H) * 0.62
        r2 = ys[:, None] ** 2 * 0.85 + xs[None, :] ** 2
        _VIG = np.clip(1.0 - 0.55 * r2 ** 1.15, 0.0, 1.0).astype(np.float32)
    return _VIG


def film_grade(img, frame, fade=1.0):
    """img: float32 HxWx3 display-referred 0..255 -> uint8 with bloom, grade, vignette, grain."""
    x = img * (1.0 / 255.0)
    # bloom
    small = cv2.resize(x, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    bright = np.clip(small - 0.45, 0, None)
    bloom = cv2.GaussianBlur(bright, (0, 0), 9)
    bloom += cv2.GaussianBlur(bright, (0, 0), 3) * 0.5
    x += cv2.resize(bloom, (W, H), interpolation=cv2.INTER_LINEAR) * 0.55 * np.array([1.0, 0.82, 0.58], np.float32)
    # contrast curve, warm highlights / olive-grey shadows, no blue
    x = np.clip(x, 0, 1)
    x = x * x * (3 - 2 * x) * 0.35 + x * 0.65
    x[..., 0] = x[..., 0] * 1.03
    x[..., 2] = x[..., 2] * 0.90
    x += (np.array([0.006, 0.007, 0.004], np.float32)) * (1 - x)
    x = x * 1.18
    x *= vignette()[..., None]
    # grain (deterministic per frame)
    rng = np.random.default_rng(1000 + frame)
    g = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
    g = cv2.resize(g, (W, H), interpolation=cv2.INTER_LINEAR)
    x += g[..., None] * 0.016 * (0.4 + 0.6 * (1 - x))
    x *= fade
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


# ----------------------------------------------------------------- the one light source
LAMP = np.array([0.70, 4.15, 0.0])      # streetlight lens position (world metres)
LAMP_R0 = 3.4
LAMP_GAIN = 2.6


def lamp_E(P, n, flick=1.0):
    """irradiance of the streetlight at point(s) P with unit normal(s) n"""
    P = np.asarray(P, float)
    v = LAMP - P
    d2 = np.sum(v * v, axis=-1)
    d = np.sqrt(d2)
    ndl = np.maximum(0.0, np.sum(np.asarray(n, float) * v, axis=-1) / np.maximum(d, 1e-6))
    return LAMP_GAIN * flick * LAMP_R0 ** 2 / np.maximum(d2, 0.3) * ndl
