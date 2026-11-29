"""
core.py — Mathematical utilities, procedural noise, vector drawing helpers,
and cinematic post-processing for THE DOOR AT THE END OF THE OCEAN.

100% procedural Python (NumPy + OpenCV). Deterministic timeline.
"""
import math
from functools import lru_cache
import numpy as np
import cv2

W, H = 1920, 1080
FPS = 24
DURATION = 60.0
NFRAMES = int(FPS * DURATION)  # 1440 frames
BLACK_AT = 59.58               # Cut to black at the end of Shot 08

cv2.setNumThreads(1)


# ------------------------------------------------------------------ Math & Easing
def clamp(x, a=0.0, b=1.0):
    return np.minimum(np.maximum(x, a), b)


def clampf(x, a=0.0, b=1.0):
    return max(a, min(b, float(x)))


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def smoother(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ease_in(x):
    x = clampf(x)
    return x * x * x


def ease_out(x):
    x = clampf(x)
    return 1.0 - (1.0 - x) ** 3


def seg(t, t0, t1, ease_fn=smoother):
    """Normalized eased progress of t within [t0, t1]."""
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    return float(ease_fn((t - t0) / max(t1 - t0, 1e-6)))


def pulse(t, t0, t1, fade_in=0.3, fade_out=0.3):
    """Smooth window [t0, t1] with eased attack and release."""
    return seg(t, t0, t0 + fade_in) * (1.0 - seg(t, t1 - fade_out, t1))


def kf(t, keys, ease_fn=smoother):
    """Deterministic keyframe interpolation: keys = [(time, value), ...]."""
    if t <= keys[0][0]:
        v = keys[0][1]
        return np.asarray(v, float).copy() if isinstance(v, (list, tuple, np.ndarray)) else float(v)
    for (t0, v0), (t1, v1) in zip(keys[:-1], keys[1:]):
        if t <= t1:
            u = float(ease_fn((t - t0) / max(t1 - t0, 1e-6)))
            if isinstance(v0, (list, tuple, np.ndarray)):
                return lerp(np.asarray(v0, float), np.asarray(v1, float), u)
            return float(v0 + (v1 - v0) * u)
    v = keys[-1][1]
    return np.asarray(v, float).copy() if isinstance(v, (list, tuple, np.ndarray)) else float(v)


def tn(t, seed=0.0):
    """Deterministic smooth temporal oscillation in [-1, 1]."""
    s = seed * 12.9898
    return (
        0.52 * math.sin(1.17 * t + s)
        + 0.31 * math.sin(2.43 * t + 1.7 * s + 1.1)
        + 0.17 * math.sin(4.61 * t + 2.3 * s + 2.4)
    )


def wind_gust(t):
    """Global ocean breeze intensity in [0.18, 0.95] shared by coat, hair, curtains, and audio."""
    base = 0.42 + 0.22 * math.sin(0.55 * t + 0.4) + 0.15 * math.sin(1.37 * t + 1.9)
    ripple = 0.10 * math.sin(3.1 * t + 0.7) + 0.06 * math.cos(5.3 * t)
    return clampf(base + ripple, 0.15, 0.98)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-9)


# ------------------------------------------------------------------ Procedural Noise (fBm)
def _periodic_layer(n, cells, rng):
    g = rng.random((cells, cells), dtype=np.float32)
    p = np.pad(g, 2, mode="wrap")
    s = max(1, n // cells)
    big = cv2.resize(p, ((cells + 4) * s, (cells + 4) * s), interpolation=cv2.INTER_CUBIC)
    out = big[2 * s : 2 * s + n, 2 * s : 2 * s + n]
    if out.shape != (n, n):
        out = cv2.resize(out, (n, n), interpolation=cv2.INTER_LINEAR)
    return out


@lru_cache(maxsize=32)
def fbm(n=512, base_cells=4, octaves=5, seed=1, pers=0.52):
    """Tileable 2D fractal Brownian motion in [0, 1]. Cached for reuse across frames."""
    rng = np.random.default_rng(seed)
    out = np.zeros((n, n), dtype=np.float32)
    amp = 1.0
    tot = 0.0
    for o in range(octaves):
        cells = base_cells * (2 ** o)
        if cells > n // 2:
            break
        out += amp * _periodic_layer(n, cells, rng)
        tot += amp
        amp *= pers
    out /= max(tot, 1e-6)
    mn, mx = float(out.min()), float(out.max())
    return (out - mn) / max(mx - mn, 1e-6)


# ------------------------------------------------------------------ Color & Drawing Utilities
def col8(rgb_float):
    """Convert RGB float in [0..1] to tuple of ints (0..255) for OpenCV drawing."""
    c = np.clip(np.asarray(rgb_float, dtype=np.float64) * 255.0, 0, 255)
    return (int(round(c[0])), int(round(c[1])), int(round(c[2])))


def fill_poly(img, pts, color_rgb255, shift=4):
    """Sub-pixel anti-aliased polygon fill (16x supersampled coordinates via shift=4)."""
    pts_arr = np.asarray(pts, dtype=np.float32)
    if len(pts_arr) < 3:
        return
    scale = 1 << shift
    p_int = np.round(pts_arr * scale).astype(np.int32)
    cv2.fillPoly(img, [p_int], color_rgb255, cv2.LINE_AA, shift)


def draw_line(img, pts, color_rgb255, thickness=1.5, closed=False, shift=4):
    """Sub-pixel anti-aliased polyline."""
    pts_arr = np.asarray(pts, dtype=np.float32)
    if len(pts_arr) < 2:
        return
    scale = 1 << shift
    p_int = np.round(pts_arr * scale).astype(np.int32)
    th = max(1, int(round(thickness)))
    cv2.polylines(img, [p_int], closed, color_rgb255, th, cv2.LINE_AA, shift)


def bezier_curve(p0, p1, p2, p3, num=16):
    """Cubic Bezier curve points from control points p0..p3."""
    t = np.linspace(0.0, 1.0, num, dtype=np.float32)[:, None]
    u = 1.0 - t
    p0, p1, p2, p3 = [np.asarray(p, dtype=np.float32) for p in (p0, p1, p2, p3)]
    return (u ** 3) * p0 + 3 * (u ** 2) * t * p1 + 3 * u * (t ** 2) * p2 + (t ** 3) * p3


def alpha_blend(dst, src_rgb, alpha_01):
    """In-place or slice alpha blend of uint8/float32 RGB."""
    a = np.asarray(alpha_01, dtype=np.float32)
    if a.ndim == 2:
        a = a[..., None]
    return dst * (1.0 - a) + src_rgb * a


# ------------------------------------------------------------------ Post-Processing & Film Grade
@lru_cache(maxsize=2)
def _vignette_mask(w=W, h=H):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (x - w * 0.5) / (w * 0.5)
    ny = (y - h * 0.5) / (h * 0.5)
    r2 = nx * nx * 0.78 + ny * ny * 1.12
    vig = 1.0 - 0.24 * np.clip((r2 - 0.35) / 1.15, 0.0, 1.0)
    return vig[..., None].astype(np.float32)


@lru_cache(maxsize=2)
def _paper_grain_pool(w=W, h=H):
    """Precomputed subtle hand-painted canvas texture + 6 rotating film grain layers."""
    tex = fbm(512, 8, 4, seed=91)
    canvas_tex = cv2.resize(tex, (w, h), interpolation=cv2.INTER_LINEAR)
    canvas_tex = (canvas_tex - 0.5) * 3.2  # subtle +/- 1.6 intensity

    rng = np.random.default_rng(42)
    grains = []
    for _ in range(6):
        g = rng.standard_normal((h // 2, w // 2)).astype(np.float32)
        g_up = cv2.resize(g, (w, h), interpolation=cv2.INTER_LINEAR)
        grains.append(g_up * 1.65)
    return canvas_tex, grains


def cinematic_grade(canvas_u8, frame_idx, t, bloom_strength=0.28, warmth=0.0):
    """
    Applies soft highlight bloom, subtle painterly paper grain, atmospheric warmth,
    and gentle cinematic vignette to an RGB uint8 frame.
    """
    img = canvas_u8.astype(np.float32)

    # 1. Soft highlight bloom (computed at 1/4 resolution for speed and smooth radius)
    small = cv2.resize(img, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    lum_s = 0.299 * small[..., 0] + 0.587 * small[..., 1] + 0.114 * small[..., 2]
    mask_hi = np.clip((lum_s - 215.0) / 45.0, 0.0, 1.0)[..., None]
    bright = small * mask_hi
    b1 = cv2.GaussianBlur(bright, (0, 0), 4.5)
    b2 = cv2.GaussianBlur(bright, (0, 0), 14.0)
    bloom = cv2.resize(b1 * 0.55 + b2 * 0.65, (W, H), interpolation=cv2.INTER_LINEAR)

    # Warm tint on bloom
    tint = np.array([1.06, 0.98, 0.86], dtype=np.float32)
    img = img + bloom * (bloom_strength * tint)

    # 2. Subtle warmth / act color shift
    if abs(warmth) > 1e-3:
        img[..., 0] *= (1.0 + 0.06 * warmth)
        img[..., 1] *= (1.0 + 0.02 * warmth)
        img[..., 2] *= (1.0 - 0.05 * warmth)

    # 3. Vignette
    img *= _vignette_mask(W, H)

    # 4. Painterly paper weave & deterministic organic film grain
    canvas_tex, grains = _paper_grain_pool(W, H)
    g = grains[frame_idx % len(grains)]
    img += (canvas_tex + g)[..., None]

    # 5. Soft fade-in from black (first 0.8s) and fade/cut at end
    if t < 0.75:
        img *= smooth(t / 0.75)

    return np.clip(img, 0, 255).astype(np.uint8)
