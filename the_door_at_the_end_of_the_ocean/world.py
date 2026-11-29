"""
world.py — Sky dome, procedural cloud formations, horizon haze, and 3-act color script
for THE DOOR AT THE END OF THE OCEAN.

Artistic progression:
  - Opening (00:00-00:14): Muted grey, warm pale orange, subtle pink tones, distant clouds.
  - Middle  (00:14-00:47): Richer golden light, stronger contrast, luminous warm cloud rims.
  - Final   (00:47-01:00): Muted pastel tones, quiet restrained lighting, emotional stillness.
"""
import math
from functools import lru_cache
import numpy as np
import cv2
from core import W, H, fbm, clamp, smooth, seg, lerp

# Panorama dimensions for fast equirectangular-style lookup (covers elevation -0.05..0.65, azimuth -pi..pi)
PANO_W, PANO_H = 2048, 512
SUN_AZ = 0.34     # artistically offset to the right of the door (+Z is azimuth 0)
SUN_EL = 0.092    # low golden sun above the distant horizon


def act_weights(t):
    """Returns (w_open, w_mid, w_final) summing to 1.0 for time t in [0..60]."""
    to_mid = seg(t, 12.0, 20.5)
    to_fin = seg(t, 47.0, 54.5)
    w_open = 1.0 - to_mid
    w_mid = to_mid * (1.0 - to_fin)
    w_fin = to_fin
    return float(w_open), float(w_mid), float(w_fin)


def sky_key_colors(t):
    """Returns dict of current atmospheric colors (RGB float 0..1) for lighting characters/ocean/door."""
    w0, w1, w2 = act_weights(t)

    # Horizon glow color
    hz_open = np.array([0.91, 0.72, 0.58], dtype=np.float32)  # warm pale orange-pink
    hz_mid = np.array([0.98, 0.78, 0.49], dtype=np.float32)   # rich golden amber
    hz_fin = np.array([0.80, 0.73, 0.74], dtype=np.float32)   # muted pastel rose-peach

    # Mid-sky atmospheric tone
    mid_open = np.array([0.64, 0.55, 0.59], dtype=np.float32) # subtle pink-grey
    mid_mid = np.array([0.68, 0.54, 0.52], dtype=np.float32)  # warm amber-violet transition
    mid_fin = np.array([0.58, 0.55, 0.64], dtype=np.float32)  # quiet pastel lilac-grey

    # Zenith sky tone
    zen_open = np.array([0.31, 0.35, 0.42], dtype=np.float32) # muted slate grey
    zen_mid = np.array([0.23, 0.28, 0.40], dtype=np.float32)  # deeper twilight blue
    zen_fin = np.array([0.27, 0.31, 0.40], dtype=np.float32)  # tranquil muted slate

    # Direct sun / key light tint
    sun_open = np.array([0.96, 0.80, 0.66], dtype=np.float32)
    sun_mid = np.array([1.00, 0.84, 0.56], dtype=np.float32)
    sun_fin = np.array([0.86, 0.79, 0.78], dtype=np.float32)

    # Ambient sky fill
    amb_open = np.array([0.46, 0.47, 0.52], dtype=np.float32)
    amb_mid = np.array([0.49, 0.45, 0.46], dtype=np.float32)
    amb_fin = np.array([0.44, 0.44, 0.50], dtype=np.float32)

    return {
        "horizon": w0 * hz_open + w1 * hz_mid + w2 * hz_fin,
        "mid": w0 * mid_open + w1 * mid_mid + w2 * mid_fin,
        "zenith": w0 * zen_open + w1 * zen_mid + w2 * zen_fin,
        "sun": w0 * sun_open + w1 * sun_mid + w2 * sun_fin,
        "ambient": w0 * amb_open + w1 * amb_mid + w2 * amb_fin,
    }


@lru_cache(maxsize=1)
def build_sky_panoramas():
    """
    Precomputes the three hand-painted procedural sky domes (Opening, Middle, Final)
    with domain-warped cumulus banks, high cirrus wisps, crepuscular rays, and horizon mist.
    Shape: each is (PANO_H, PANO_W, 3) float32 in [0..255].
    """
    # Coordinate grid: v=0 at top (el=0.62 rad), v=1 at bottom (el=-0.02 rad)
    v = np.linspace(0.0, 1.0, PANO_H, dtype=np.float32)[:, None]
    u = np.linspace(0.0, 1.0, PANO_W, dtype=np.float32)[None, :]

    el = 0.62 * (1.0 - v) - 0.02           # elevation in radians
    az = (u - 0.5) * (2.0 * math.pi)       # azimuth in radians, 0 = +Z

    # Distance from sun
    d_az = np.arctan2(np.sin(az - SUN_AZ), np.cos(az - SUN_AZ))
    d_el = el - SUN_EL
    sun_dist = np.sqrt(d_az * d_az * 0.85 + d_el * d_el * 1.35)

    # Domain-warped procedural noise for organic non-repetitive cloud formations
    n_base = cv2.resize(fbm(512, 4, 6, seed=11), (PANO_W, PANO_H), interpolation=cv2.INTER_LINEAR)
    n_warp_x = cv2.resize(fbm(512, 4, 4, seed=17), (PANO_W, PANO_H), interpolation=cv2.INTER_LINEAR)
    n_warp_y = cv2.resize(fbm(512, 4, 4, seed=23), (PANO_W, PANO_H), interpolation=cv2.INTER_LINEAR)
    n_fine = cv2.resize(fbm(512, 16, 4, seed=31), (PANO_W, PANO_H), interpolation=cv2.INTER_LINEAR)

    # Apply domain warp
    yy, xx = np.mgrid[0:PANO_H, 0:PANO_W].astype(np.float32)
    wx = np.mod(xx + (n_warp_x - 0.5) * 140.0, PANO_W)
    wy = np.clip(yy + (n_warp_y - 0.5) * 48.0, 0, PANO_H - 1)
    warped = cv2.remap(n_base, wx, wy, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    cloud_field = 0.72 * warped + 0.28 * n_fine

    # Sculpt cloud bands by elevation:
    # 1. Distant low horizon cumulus bank (el in 0.01 .. 0.22)
    band_low = np.exp(-((el - 0.075) / 0.085) ** 2)
    c_low = smooth((cloud_field * (0.68 + 0.52 * band_low) - 0.46) / 0.26) * smooth((el + 0.01) / 0.04)

    # 2. Mid-sky sculpted cloud billows (el in 0.12 .. 0.38)
    band_mid = np.exp(-((el - 0.21) / 0.13) ** 2)
    c_mid = smooth((warped * (0.60 + 0.55 * band_mid) - 0.50) / 0.24)

    # 3. High altitude delicate cirrus streaks (el in 0.28 .. 0.55)
    cirrus_tex = cv2.resize(fbm(512, 8, 4, seed=47), (PANO_W, PANO_H // 2), interpolation=cv2.INTER_LINEAR)
    cirrus_tex = cv2.resize(cirrus_tex, (PANO_W, PANO_H), interpolation=cv2.INTER_LINEAR)
    band_hi = np.exp(-((el - 0.38) / 0.14) ** 2)
    c_hi = smooth((cirrus_tex - 0.54) / 0.25) * band_hi * 0.65

    cloud_density = clamp(c_low * 0.85 + c_mid * 0.65 + c_hi * 0.45, 0.0, 1.0)

    # Cloud vertical gradient (lit top/sun-facing edge vs shaded cloud base)
    cloud_grad_y = np.gradient(cloud_density, axis=0)
    cloud_grad_x = np.gradient(cloud_density, axis=1)
    sun_side = np.sign(SUN_AZ - az)
    rim_factor = clamp(
        0.55 + 8.0 * (-cloud_grad_y) + 5.0 * cloud_grad_x * sun_side
        + 0.45 * np.exp(-sun_dist * 3.2),
        0.0, 1.0
    ) * cloud_density

    # Subtle crepuscular light rays radiating from the sun position
    ray_angle = np.arctan2(d_el, d_az * 0.65)
    ray_noise = np.sin(ray_angle * 18.0 + 1.2) * 0.5 + 0.5
    ray_noise2 = np.sin(ray_angle * 31.0 - 0.7) * 0.5 + 0.5
    rays = (0.6 * ray_noise + 0.4 * ray_noise2) * np.exp(-sun_dist * 2.8) * smooth((el + 0.01) / 0.06) * (1.0 - 0.55 * cloud_density)

    def make_dome(zen_col, mid_col, hz_col, sun_col, cloud_shadow_col, cloud_lit_col, ray_gain):
        t_el = clamp(el / 0.56, 0.0, 1.0)
        t_mid = smooth(clamp(el / 0.22, 0.0, 1.0))
        t_zen = smooth(clamp((el - 0.16) / 0.42, 0.0, 1.0))

        # Base atmospheric vertical gradient
        sky = (
            hz_col[None, None, :] * (1.0 - t_mid[..., None])
            + mid_col[None, None, :] * (t_mid[..., None] * (1.0 - t_zen[..., None]))
            + zen_col[None, None, :] * t_zen[..., None]
        )

        # Broad warm atmospheric glow around sun azimuth near horizon (soft, non-clipping)
        sun_halo = np.exp(-sun_dist * 2.1)[..., None] * (1.0 - 0.55 * t_el[..., None])
        sun_core = np.exp(-(sun_dist / 0.14) ** 2)[..., None] * (1.0 - 0.5 * cloud_density[..., None])
        sky = sky + sun_halo * sun_col[None, None, :] * 0.22 + sun_core * sun_col[None, None, :] * 0.20

        # Layer painted clouds (shaded body + luminous rim)
        c_body = (
            cloud_shadow_col[None, None, :] * (1.0 - rim_factor[..., None] * 0.78)
            + cloud_lit_col[None, None, :] * (rim_factor[..., None] * 0.92)
        )
        # Clouds fade smoothly into distant horizon haze
        hz_fade = smooth(clamp((el - 0.004) / 0.065, 0.0, 1.0))[..., None]
        c_alpha = (cloud_density[..., None] * 0.86) * hz_fade
        sky = sky * (1.0 - c_alpha) + c_body * c_alpha

        # Crepuscular sun rays & horizon atmospheric mist
        sky = sky + rays[..., None] * sun_col[None, None, :] * ray_gain
        mist = np.exp(-np.maximum(el, 0.0) / 0.032)[..., None]
        sky = sky * (1.0 - 0.62 * mist) + hz_col[None, None, :] * (0.62 * mist)

        return np.clip(sky * 255.0, 0.0, 255.0).astype(np.float32)

    # 1. Opening dome: Muted grey zenith, subtle pink mid-sky, warm pale orange horizon
    dome_open = make_dome(
        zen_col=np.array([0.28, 0.32, 0.39], np.float32),
        mid_col=np.array([0.65, 0.54, 0.58], np.float32),
        hz_col=np.array([0.90, 0.72, 0.57], np.float32),
        sun_col=np.array([0.98, 0.80, 0.62], np.float32),
        cloud_shadow_col=np.array([0.42, 0.41, 0.47], np.float32),
        cloud_lit_col=np.array([0.95, 0.78, 0.64], np.float32),
        ray_gain=0.14,
    )

    # 2. Middle dome: Richer golden light, stronger contrast, warm amber reflections
    dome_mid = make_dome(
        zen_col=np.array([0.20, 0.25, 0.38], np.float32),
        mid_col=np.array([0.68, 0.51, 0.49], np.float32),
        hz_col=np.array([0.97, 0.76, 0.46], np.float32),
        sun_col=np.array([1.00, 0.85, 0.52], np.float32),
        cloud_shadow_col=np.array([0.35, 0.33, 0.42], np.float32),
        cloud_lit_col=np.array([1.00, 0.83, 0.55], np.float32),
        ray_gain=0.22,
    )

    # 3. Final dome: Muted pastel dusk, quiet restrained lighting, emotional stillness
    dome_fin = make_dome(
        zen_col=np.array([0.24, 0.28, 0.37], np.float32),
        mid_col=np.array([0.57, 0.53, 0.62], np.float32),
        hz_col=np.array([0.79, 0.72, 0.73], np.float32),
        sun_col=np.array([0.88, 0.79, 0.76], np.float32),
        cloud_shadow_col=np.array([0.38, 0.39, 0.47], np.float32),
        cloud_lit_col=np.array([0.85, 0.77, 0.77], np.float32),
        ray_gain=0.08,
    )

    return dome_open, dome_mid, dome_fin


def sample_sky_rays(dx, dy, dz, t):
    """
    Given ray directions (dx, dy, dz) as 2D arrays, samples the blended 3-act sky panorama
    with subtle wind-driven cloud drift. Returns float32 RGB in [0..255].
    """
    dome_open, dome_mid, dome_fin = build_sky_panoramas()
    w0, w1, w2 = act_weights(t)

    horiz_len = np.sqrt(dx * dx + dz * dz + 1e-8)
    el = np.arctan2(np.abs(dy), horiz_len)  # use abs(dy) so reflected rays sample sky dome cleanly
    az = np.arctan2(dx, dz)

    # Subtle horizontal cloud drift over the 60 seconds
    u = (az / (2.0 * math.pi) + 0.5 + t * 0.00045) % 1.0
    v = np.clip((0.62 - el) / 0.64, 0.0, 1.0)

    orig_shape = dx.shape
    flat_n = dx.size
    if orig_shape[-1] >= 16384 or len(orig_shape) == 1:
        cols = 1024
        rows = (flat_n + cols - 1) // cols
        pad = rows * cols - flat_n
        mx = np.pad((u.ravel() * (PANO_W - 1)).astype(np.float32), (0, pad)).reshape(rows, cols)
        my = np.pad((v.ravel() * (PANO_H - 1)).astype(np.float32), (0, pad)).reshape(rows, cols)
        reshaped = True
    else:
        mx = (u * (PANO_W - 1)).astype(np.float32)
        my = (v * (PANO_H - 1)).astype(np.float32)
        reshaped = False

    s_open = cv2.remap(dome_open, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    if w1 > 1e-3:
        s_mid = cv2.remap(dome_mid, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    else:
        s_mid = 0.0
    if w2 > 1e-3:
        s_fin = cv2.remap(dome_fin, mx, my, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    else:
        s_fin = 0.0

    res = w0 * s_open + w1 * s_mid + w2 * s_fin
    if reshaped:
        return res.reshape(-1, 3)[:flat_n].reshape(*orig_shape, 3)
    return res
