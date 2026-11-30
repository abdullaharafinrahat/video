"""
LAST STOP AT VERMILION — 3D desert canyon, railway corridor, telegraph line & platform world.

Uses pre-baked shot horizon plates + true 3D pinhole ray-plane and perspective projection
for non-flat, multi-plane theatrical 2D animation at 1920x1080.
"""
import math
import cairo
import cv2
import numpy as np
import core
from core import (
    W, H, S, TAU, SUN_AZ,
    clamp01, sstep, mix, rgb, pixel_grid, fbm_tex, sample,
    View, desert_sky, render_canyon_mesas, HighCirrus, render_crepuscular_shafts,
    dusk_progress, sun_elevation, sun_colors,
    new_surface, surface_to_np, lgrad, rgrad, cr_path, fill_poly, fill_shape, ribbon,
    over, over_pm, light_and_blur_layer, render_actor_layer, render_point_glow,
)

# Shared world layout constants (meters)
PLATFORM_Y = 0.78
RAIL_Y = 0.34
BALLAST_Y = 0.22
RAIL_GAUGE_HALF = 0.717
PLATFORM_X_INNER = -1.34
PLATFORM_X_OUTER = -4.65
DEPOT_POS = (-3.15, -1.20)       # (X, Z) on platform
SEMAPHORE_POS = (-1.82, 8.80)    # (X, Z) ahead of platform
LEVER_POS = (-1.75, 2.35)        # (X, Z) on platform edge
TELEGRAPH_X = 3.15               # East side of tracks (+X)


# ========================================== 1. PRE-BAKED CANYON BACKDROP
class CanyonBackdrop:
    """
    Pre-renders high-res desert sky + 4-tier sandstone mesas once per shot at t_ref,
    then composites dynamic cirrus clouds, crepuscular sun rays, and subtle time-drift per frame.
    """
    def __init__(self, yaw=0.0, pitch=0.02, fl=1500.0, cam_pos=(0.0, 1.8, -6.0), t_ref=10.0, overscan=1.20, stars=True):
        self.cw = int(round(W * overscan))
        self.ch = int(round(H * overscan))
        self.t_ref = float(t_ref)
        self.view = View(pos=cam_pos, yaw=yaw, pitch=pitch, fl=fl, w=self.cw, h=self.ch)
        sky = desert_sky(self.view, t_ref, stars=stars)
        self.base_plate = render_canyon_mesas(sky, self.view, t_ref)
        self.cirrus = HighCirrus(seed=88)

    def canvas(self, t, gust, shaft_strength=1.0):
        img = self.base_plate.copy()
        # Subtle intra-shot dusk cooling over the 3.5..5.0s shot duration
        dt = t - self.t_ref
        if abs(dt) > 0.02:
            cool_shift = 1.0 - 0.010 * dt
            img *= np.array([cool_shift, 1.0 - 0.006 * dt, 1.0 + 0.004 * dt], dtype=np.float32)
        img = self.cirrus.render(img, self.view, t)
        if shaft_strength > 0.02:
            img = render_crepuscular_shafts(img, self.view, t, strength=shaft_strength)
        return img

    def crop(self, canvas, ox=0.0, oy=0.0):
        """Sub-pixel bilinear crop of (H, W) viewport from overscan canvas."""
        x0 = (self.cw - W) * 0.5 + float(ox)
        y0 = (self.ch - H) * 0.5 + float(oy)
        x0 = float(np.clip(x0, 0.0, self.cw - W - 1.0))
        y0 = float(np.clip(y0, 0.0, self.ch - H - 1.0))
        ix, iy = int(x0), int(y0)
        fx, fy = x0 - ix, y0 - iy
        if fx < 1e-3 and fy < 1e-3:
            return canvas[iy:iy + H, ix:ix + W].copy()
        c00 = canvas[iy:iy + H, ix:ix + W]
        c10 = canvas[iy:iy + H, ix + 1:ix + 1 + W]
        c01 = canvas[iy + 1:iy + 1 + H, ix:ix + W]
        c11 = canvas[iy + 1:iy + 1 + H, ix + 1:ix + 1 + W]
        return (
            (1.0 - fx) * (1.0 - fy) * c00
            + fx * (1.0 - fy) * c10
            + (1.0 - fx) * fy * c01
            + fx * fy * c11
        )


# ========================================== 2. 3D RAY-CAST DESERT HARDPAN FLOOR
def render_desert_floor(img, view, t):
    """
    True 3D ray-plane intersection with desert floor Y = 0.00 m!
    Renders sun-baked terracotta hardpan, pale alkali streaks, scrub mottled shadows,
    and aerial dust perspective blending smoothly into the canyon horizon.
    """
    hgt, wid = img.shape[:2]
    hy = view.horizon_y()
    y_start = max(0, int(math.floor(hy)) - 1)
    if y_start >= hgt - 2 or view.pos[1] <= 0.05:
        return img

    yy, xx = pixel_grid(hgt - y_start, wid)
    yy = yy + y_start

    # Camera-space ray directions -> world-space ray directions (dx, dy, dz)
    rx_c = (xx - view.cx) / view.fl
    ry_c = (view.cy - yy) / view.fl
    rz_c = np.ones_like(rx_c)
    R_inv = view.R_inv.astype(np.float32)

    dx_w = R_inv[0, 0] * rx_c + R_inv[0, 1] * ry_c + R_inv[0, 2] * rz_c
    dy_w = R_inv[1, 0] * rx_c + R_inv[1, 1] * ry_c + R_inv[1, 2] * rz_c
    dz_w = R_inv[2, 0] * rx_c + R_inv[2, 1] * ry_c + R_inv[2, 2] * rz_c

    valid = dy_w < -1e-4
    dist = np.where(valid, -float(view.pos[1]) / np.minimum(dy_w, -1e-4), 400.0)
    dist = np.clip(dist, 0.2, 450.0)

    wx = float(view.pos[0]) + dx_w * dist
    wz = float(view.pos[2]) + dz_w * dist

    soil_tex = fbm_tex(512, 1.65, 301, ax=1.0, ay=1.5)
    alkali_tex = fbm_tex(512, 1.95, 302, ax=0.6, ay=2.2)
    scrub_tex = fbm_tex(256, 1.25, 303)

    n_soil = sample(soil_tex, wx * 7.5, wz * 4.2)
    n_alk = sample(alkali_tex, wx * 2.2 + 40.0, wz * 1.4)
    n_scr = sample(scrub_tex, wx * 14.0, wz * 11.0)

    dp = dusk_progress(t)
    sun_key, shd_tint, sun_str = sun_colors(t)

    # Terracotta desert floor shifting from warm burnt ochre to deep twilight umber-violet
    base_warm = rgb(0.46, 0.21, 0.12)
    base_dusk = rgb(0.14, 0.09, 0.13)
    ground = mix(base_warm, base_dusk, dp) * (0.74 + 0.50 * n_soil)[..., None]

    # Pale alkali-salt patches & dark desert sagebrush tufts
    alk_mask = sstep(0.66, 0.88, n_alk) * 0.34
    alk_col = mix(rgb(0.72, 0.52, 0.38), rgb(0.24, 0.20, 0.26), dp)
    ground = mix(ground, alk_col, alk_mask[..., None])

    scrub_mask = sstep(0.74, 0.90, n_scr) * (1.0 - sstep(28.0, 95.0, dist))
    scrub_col = mix(rgb(0.20, 0.16, 0.10), rgb(0.07, 0.07, 0.10), dp)
    ground = mix(ground, scrub_col, (scrub_mask * 0.65)[..., None])

    # Warm low-angle grazing sunlight sweep down the central corridor
    sun_lane = np.exp(-((wx - wz * math.tan(SUN_AZ)) / 18.0) ** 2)
    ground += sun_key * (0.14 * sun_str * sun_lane * (0.5 + 0.5 * n_soil))[..., None]

    # Aerial dust haze blending seamlessly into horizon sky/mesa foot!
    haze_col = mix(rgb(0.76, 0.44, 0.28), rgb(0.25, 0.15, 0.22), dp)
    haze_f = 1.0 - np.exp(-dist / 85.0)
    ground = mix(ground, haze_col, clamp01(haze_f)[..., None])

    horizon_feather = clamp01((yy - hy) / (2.5 * S)) * valid
    out = img.copy()
    out[y_start:] = mix(out[y_start:], ground.astype(np.float32), horizon_feather[..., None])
    return out


# ========================================== 3. 3D PERSPECTIVE RAILWAY CORRIDOR
def render_railway_corridor(img, view, t, z_min=-14.0, z_max=120.0, ruby_glow_z=None):
    """
    Renders true 3D perspective crushed-stone ballast berm, creosote wooden sleepers,
    iron tie plates, and gleaming twin standard-gauge steel rails!
    If `ruby_glow_z` is provided (Act III departing caboose), casts twin ruby-red
    tail-lantern reflections along the polished steel railheads!
    """
    hgt, wid = img.shape[:2]
    dp = dusk_progress(t)
    sun_key, _, sun_str = sun_colors(t)

    surf, ctx = new_surface(wid, hgt)

    # 1. Raised gravel ballast berm polygon (z_min .. z_max)
    zs_berm = np.linspace(max(z_min, view.pos[2] + 0.4), z_max, 28)
    if len(zs_berm) >= 2 and zs_berm[-1] > zs_berm[0]:
        left_top, right_top, left_bot, right_bot = [], [], [], []
        for zv in zs_berm:
            pts_w = [
                (-1.62, 0.0, zv), (-1.18, BALLAST_Y, zv),
                (1.18, BALLAST_Y, zv), (1.62, 0.0, zv),
            ]
            sx, sy, _ = view.project(pts_w)
            left_bot.append((sx[0], sy[0]))
            left_top.append((sx[1], sy[1]))
            right_top.append((sx[2], sy[2]))
            right_bot.append((sx[3], sy[3]))

        bal_dk = mix(np.array([0.24, 0.15, 0.13]), np.array([0.09, 0.07, 0.11]), dp)
        bal_mid = mix(np.array([0.34, 0.22, 0.18]), np.array([0.13, 0.11, 0.16]), dp)
        # Side slopes & crown
        fill_poly(ctx, left_bot + left_top[::-1], tuple(bal_dk))
        fill_poly(ctx, right_top + right_bot[::-1], tuple(bal_dk * 0.85))
        fill_poly(ctx, left_top + right_top[::-1], tuple(bal_mid))

    # 2. Perspective creosote timber sleepers spaced every 0.68m!
    z_first = math.ceil(max(z_min, view.pos[2] + 0.45) / 0.68) * 0.68
    tie_col_near = mix(np.array([0.19, 0.11, 0.08]), np.array([0.07, 0.06, 0.09]), dp)
    tie_hi_near = mix(np.array([0.34, 0.19, 0.12]), np.array([0.11, 0.09, 0.13]), dp)
    haze_c = mix(np.array([0.68, 0.40, 0.26]), np.array([0.22, 0.14, 0.20]), dp)

    zv = z_max
    while zv >= z_first:
        d_cam = zv - view.pos[2]
        if d_cam > 0.42:
            # Skip sub-pixel ties far in distance (> 65m) to avoid aliasing & save time
            step_k = 3 if d_cam > 52.0 else (2 if d_cam > 28.0 else 1)
            if int(round(zv / 0.68)) % step_k == 0:
                hw_t = 1.24
                hl_t = 0.115
                corners = [
                    (-hw_t, BALLAST_Y + 0.02, zv - hl_t),
                    (hw_t, BALLAST_Y + 0.02, zv - hl_t),
                    (hw_t, BALLAST_Y + 0.02, zv + hl_t),
                    (-hw_t, BALLAST_Y + 0.02, zv + hl_t),
                ]
                sx, sy, _ = view.project(corners)
                fade = 1.0 - math.exp(-d_cam / 75.0)
                tc = tuple(mix(tie_col_near, haze_c, fade * 0.78))
                fill_poly(ctx, list(zip(sx, sy)), tc)

                # Sunlit front-top bevel & iron tie-plates on closer sleepers
                if d_cam < 26.0:
                    thc = tuple(mix(tie_hi_near, haze_c, fade * 0.7))
                    ctx.set_source_rgb(*thc)
                    ctx.set_line_width(max(0.8, 2.2 * S * (6.0 / d_cam)))
                    ctx.move_to(sx[0], sy[0])
                    ctx.line_to(sx[1], sy[1])
                    ctx.stroke()
        zv -= 0.68

    # 3. Twin Standard-Gauge Steel Rails (dark iron web + gleaming sunlit steel crown!)
    zs_rail = np.geomspace(0.42, max(1.0, z_max - view.pos[2]), 44) + view.pos[2]
    zs_rail = zs_rail[(zs_rail >= z_min) & (zs_rail <= z_max)]
    if len(zs_rail) >= 3:
        web_col = tuple(mix(np.array([0.16, 0.11, 0.10]), np.array([0.06, 0.06, 0.09]), dp))
        crown_gold = mix(np.array([1.00, 0.78, 0.46]), np.array([0.52, 0.46, 0.66]), sstep(0.35, 0.90, dp))

        for rx_sign in (-1.0, 1.0):
            rx = rx_sign * RAIL_GAUGE_HALF
            # Project rail base & rail crown
            w_base = [(rx, BALLAST_Y + 0.03, z_) for z_ in zs_rail]
            w_top = [(rx, RAIL_Y, z_) for z_ in zs_rail]
            w_in = [(rx - rx_sign * 0.038, RAIL_Y, z_) for z_ in zs_rail]
            w_out = [(rx + rx_sign * 0.038, RAIL_Y, z_) for z_ in zs_rail]

            bx, by, _ = view.project(w_base)
            tx, ty, _ = view.project(w_top)
            ix, iy, _ = view.project(w_in)
            ox, oy, _ = view.project(w_out)

            # Dark rusted rail web polygon
            web_poly = list(zip(bx, by)) + list(zip(tx[::-1], ty[::-1]))
            fill_poly(ctx, web_poly, web_col)

            # Gleaming specular steel railhead crown polygon!
            crown_poly = list(zip(ix, iy)) + list(zip(ox[::-1], oy[::-1]))
            # Gradient from near steel to molten horizon glint!
            g_rail = cairo.LinearGradient(float(tx[0]), float(ty[0]), float(tx[-1]), float(ty[-1]))
            g_rail.add_color_stop_rgba(0.0, float(crown_gold[0] * 0.78), float(crown_gold[1] * 0.78), float(crown_gold[2] * 0.84), 0.95)
            g_rail.add_color_stop_rgba(0.65, float(min(1.0, crown_gold[0] * 1.15)), float(min(1.0, crown_gold[1] * 1.05)), float(min(1.0, crown_gold[2] * 0.95)), 0.98)
            g_rail.add_color_stop_rgba(1.0, float(haze_c[0]), float(haze_c[1]), float(haze_c[2]), 0.35)
            fill_poly(ctx, crown_poly, tuple(crown_gold), grad=g_rail)

            # Optional ruby-red tail-lantern streak reflected along the polished steel railhead!
            if ruby_glow_z is not None:
                rz0 = max(zs_rail[0], ruby_glow_z - 26.0)
                rz1 = min(zs_rail[-1], ruby_glow_z - 0.5)
                if rz1 > rz0 + 0.5:
                    p_r0 = view.project([(rx, RAIL_Y + 0.004, rz0)])
                    p_r1 = view.project([(rx, RAIL_Y + 0.004, rz1)])
                    rg = cairo.LinearGradient(float(p_r0[0][0]), float(p_r0[1][0]), float(p_r1[0][0]), float(p_r1[1][0]))
                    rg.add_color_stop_rgba(0.0, 1.0, 0.14, 0.12, 0.0)
                    rg.add_color_stop_rgba(0.72, 1.0, 0.18, 0.14, 0.55)
                    rg.add_color_stop_rgba(1.0, 1.0, 0.35, 0.22, 0.90)
                    ctx.set_source(rg)
                    ctx.set_line_width(2.6 * S)
                    ctx.move_to(float(p_r0[0][0]), float(p_r0[1][0]))
                    ctx.line_to(float(p_r1[0][0]), float(p_r1[1][0]))
                    ctx.stroke()

    pm, a = surface_to_np(surf)
    # Subtle gravel texture modulation on ballast/ties
    bbox = core.alpha_bbox(a, pad=2)
    if bbox is not None:
        y0, y1, x0, x1 = bbox
        yy_s, xx_s = pixel_grid(y1 - y0, x1 - x0)
        gravel = sample(fbm_tex(256, 1.15, 310), (xx_s + x0) * 0.9, (yy_s + y0) * 0.9)
        pm[y0:y1, x0:x1] *= (0.88 + 0.24 * gravel)[..., None]
        img = over_pm(img, pm, a, bbox=bbox)
    return img


# ========================================== 4. 3D TELEGRAPH POLES & CATENARY WIRES
def render_telegraph_line(img, view, t, gust, z_poles=None):
    """
    Renders receding weathered cedar telegraph poles, cross-arms, glinting glass insulators,
    and wind-swaying catenary copper wires along X = TELEGRAPH_X (+3.15m).
    """
    if z_poles is None:
        z_poles = [-8.0, 6.0, 20.0, 34.0, 48.0, 62.0, 76.0, 90.0]

    hgt, wid = img.shape[:2]
    dp = dusk_progress(t)
    surf, ctx = new_surface(wid, hgt)

    pole_dk = mix(np.array([0.22, 0.13, 0.09]), np.array([0.08, 0.07, 0.11]), dp)
    pole_hi = mix(np.array([0.46, 0.27, 0.16]), np.array([0.14, 0.12, 0.18]), dp)
    haze_c = mix(np.array([0.72, 0.42, 0.28]), np.array([0.22, 0.14, 0.21]), dp)
    wire_c = mix(np.array([0.30, 0.20, 0.16]), np.array([0.12, 0.11, 0.17]), dp)

    pole_H = 5.40
    arm_Y = 5.05
    ins_offsets = (-0.58, 0.0, 0.58)

    # Draw poles back-to-front
    vis_poles = [zp for zp in sorted(z_poles, reverse=True) if zp - view.pos[2] > 1.2]
    for zp in vis_poles:
        dc = zp - view.pos[2]
        fade = 1.0 - math.exp(-dc / 80.0)
        pc = tuple(mix(pole_dk, haze_c, fade * 0.80))
        ph = tuple(mix(pole_hi, haze_c, fade * 0.75))

        sx, sy, _ = view.project([
            (TELEGRAPH_X - 0.09, 0.0, zp),
            (TELEGRAPH_X + 0.09, 0.0, zp),
            (TELEGRAPH_X + 0.065, pole_H, zp),
            (TELEGRAPH_X - 0.065, pole_H, zp),
        ])
        fill_poly(ctx, list(zip(sx, sy)), pc)
        # Sunlit left edge of cedar pole (facing SUN_AZ)
        ctx.set_source_rgb(*ph)
        ctx.set_line_width(max(0.8, 2.0 * S * (8.0 / dc)))
        ctx.move_to(sx[0], sy[0])
        ctx.line_to(sx[3], sy[3])
        ctx.stroke()

        # Cross-arm & diagonal iron braces + turquoise glass insulators
        ax, ay, _ = view.project([
            (TELEGRAPH_X - 0.72, arm_Y, zp),
            (TELEGRAPH_X + 0.72, arm_Y, zp),
        ])
        ctx.set_source_rgb(*pc)
        ctx.set_line_width(max(1.0, 3.8 * S * (8.0 / dc)))
        ctx.move_to(ax[0], ay[0])
        ctx.line_to(ax[1], ay[1])
        ctx.stroke()

        if dc < 45.0:
            for ioff in ins_offsets:
                ix, iy, _ = view.project([(TELEGRAPH_X + ioff, arm_Y + 0.09, zp)])
                r_ins = max(1.1, 2.8 * S * (8.0 / dc))
                ctx.arc(float(ix[0]), float(iy[0]), r_ins, 0.0, TAU)
                ctx.set_source_rgba(0.42, 0.82, 0.78, 0.85 * (1.0 - fade))
                ctx.fill()

    # Draw 3 continuous wind-swaying catenary copper wires across consecutive poles!
    all_sorted = sorted(z_poles)
    for k_w, ioff in enumerate(ins_offsets):
        for i in range(len(all_sorted) - 1):
            z0, z1 = all_sorted[i], all_sorted[i + 1]
            if z1 - view.pos[2] <= 1.2:
                continue
            z0_cl = max(z0, view.pos[2] + 0.8)
            us = np.linspace(0.0, 1.0, 12)
            zs_s = mix(z0_cl, z1, us)
            # True parabolic catenary sag + wind harmonic sway!
            u_true = (zs_s - z0) / (z1 - z0 + 1e-6)
            sag = 4.0 * u_true * (1.0 - u_true) * 0.34
            sway_x = sag * (0.28 * gust + 0.08 * math.sin(t * 2.9 + k_w * 1.1 + i * 0.7) * gust)

            pts_3d = [
                (TELEGRAPH_X + ioff + float(sway_x[j]), arm_Y + 0.09 - float(sag[j]), float(zs_s[j]))
                for j in range(len(us))
            ]
            wx_s, wy_s, cz_s = view.project(pts_3d)
            dc_mid = float(np.mean(cz_s))
            fade = 1.0 - math.exp(-dc_mid / 75.0)
            wc = tuple(mix(wire_c, haze_c, fade * 0.75))
            ctx.set_source_rgba(wc[0], wc[1], wc[2], max(0.18, 0.82 * (1.0 - fade * 0.7)))
            ctx.set_line_width(max(0.75, 1.45 * S * min(1.3, 10.0 / dc_mid)))
            cr_path(ctx, list(zip(wx_s, wy_s)), closed=False, smooth=False)
            ctx.stroke()

    pm, a = surface_to_np(surf)
    bbox = core.alpha_bbox(a, pad=2)
    return over_pm(img, pm, a, bbox=bbox) if bbox is not None else img


# ========================================== 5. 3D WHISTLE-STOP WOODEN PLATFORM
def render_platform(img, view, t, z0=-8.5, z1=8.5, lamp_world_pos=None, lamp_strength=0.0):
    """
    Renders the raised 3D timber whistle-stop platform (X in [-4.65, -1.34], Y = 0.78m)
    with weathered plank lines, timber fascia, trackside pilings, golden sunset edge highlight,
    and warm amber porch-lamp pool on the deck!
    """
    hgt, wid = img.shape[:2]
    dp = dusk_progress(t)
    za = max(z0, view.pos[2] + 0.45)
    if z1 <= za + 0.2:
        return img

    surf, ctx = new_surface(wid, hgt)

    deck_warm = np.array([0.38, 0.22, 0.14])
    deck_dusk = np.array([0.13, 0.10, 0.15])
    deck_c = mix(deck_warm, deck_dusk, dp)
    fascia_c = tuple(deck_c * 0.44)
    edge_hi = tuple(mix(np.array([0.74, 0.46, 0.26]), np.array([0.22, 0.18, 0.26]), dp))

    # 1. Supporting timber pilings along trackside edge X = PLATFORM_X_INNER (-1.34m)
    for zp in np.linspace(z0 + 0.6, z1 - 0.6, 8):
        if zp <= view.pos[2] + 0.45:
            continue
        px, py, _ = view.project([
            (PLATFORM_X_INNER - 0.18, 0.0, zp),
            (PLATFORM_X_INNER - 0.04, 0.0, zp),
            (PLATFORM_X_INNER - 0.04, PLATFORM_Y, zp),
            (PLATFORM_X_INNER - 0.18, PLATFORM_Y, zp),
        ])
        fill_poly(ctx, list(zip(px, py)), tuple(deck_c * 0.34))

    # 2. Vertical trackside fascia & front end-wall (if camera is behind z0)
    fx, fy, _ = view.project([
        (PLATFORM_X_INNER, PLATFORM_Y - 0.18, za),
        (PLATFORM_X_INNER, PLATFORM_Y - 0.18, z1),
        (PLATFORM_X_INNER, PLATFORM_Y, z1),
        (PLATFORM_X_INNER, PLATFORM_Y, za),
    ])
    fill_poly(ctx, list(zip(fx, fy)), fascia_c)

    if view.pos[2] < z0 - 0.2:
        ex, ey, _ = view.project([
            (PLATFORM_X_OUTER, 0.0, z0),
            (PLATFORM_X_INNER, 0.0, z0),
            (PLATFORM_X_INNER, PLATFORM_Y, z0),
            (PLATFORM_X_OUTER, PLATFORM_Y, z0),
        ])
        fill_poly(ctx, list(zip(ex, ey)), tuple(deck_c * 0.38))

    # 3. Top planked wooden deck surface
    dx, dy, _ = view.project([
        (PLATFORM_X_OUTER, PLATFORM_Y, za),
        (PLATFORM_X_INNER, PLATFORM_Y, za),
        (PLATFORM_X_INNER, PLATFORM_Y, z1),
        (PLATFORM_X_OUTER, PLATFORM_Y, z1),
    ])
    g_deck = lgrad(dx[0], dy[0], dx[1], dy[1], tuple(deck_c * 0.78), tuple(deck_c * 1.18))
    fill_poly(ctx, list(zip(dx, dy)), tuple(deck_c), grad=g_deck)

    # Transverse wooden plank seams every 0.34m
    ctx.set_source_rgba(0.05, 0.03, 0.04, 0.44)
    zp = math.ceil(za / 0.34) * 0.34
    while zp <= z1:
        dc = zp - view.pos[2]
        if 0.5 < dc < 36.0:
            lx, ly, _ = view.project([
                (PLATFORM_X_OUTER, PLATFORM_Y, zp),
                (PLATFORM_X_INNER, PLATFORM_Y, zp),
            ])
            ctx.set_line_width(max(0.6, 1.5 * S * (5.0 / dc)))
            ctx.move_to(lx[0], ly[0])
            ctx.line_to(lx[1], ly[1])
            ctx.stroke()
        zp += 0.34

    # Sunlit bullnose safety strip along inner platform edge!
    ctx.set_source_rgb(*edge_hi)
    ctx.set_line_width(2.2 * S)
    ctx.move_to(dx[1], dy[1])
    ctx.line_to(dx[2], dy[2])
    ctx.stroke()

    pm, a = surface_to_np(surf)
    bbox = core.alpha_bbox(a, pad=2)
    if bbox is not None:
        y0_b, y1_b, x0_b, x1_b = bbox
        yy_s, xx_s = pixel_grid(y1_b - y0_b, x1_b - x0_b)
        grain = sample(fbm_tex(256, 1.55, 320, ax=2.4, ay=0.7), (xx_s + x0_b) * 0.65, (yy_s + y0_b) * 1.2)
        pm[y0_b:y1_b, x0_b:x1_b] *= (0.86 + 0.28 * grain)[..., None]

        # Warm amber pool on planks beneath depot porch lamp!
        if lamp_world_pos is not None and lamp_strength > 0.02:
            lx_p, ly_p, lz_p = view.project([(lamp_world_pos[0], PLATFORM_Y, lamp_world_pos[2])])
            if lz_p[0] > 0.4:
                rad_pool = view.fl * 1.65 / float(lz_p[0])
                d2 = (xx_s + x0_b - float(lx_p[0])) ** 2 + ((yy_s + y0_b - float(ly_p[0])) * 2.2) ** 2
                pool = np.exp(-d2 / (2.0 * (rad_pool ** 2))) * lamp_strength
                pm[y0_b:y1_b, x0_b:x1_b] += (rgb(1.15, 0.68, 0.26) * (pool * 0.48)[..., None]) * a[y0_b:y1_b, x0_b:x1_b, None]

        img = over_pm(img, pm, a, bbox=bbox)
    return img


# ========================================== 6. DRIFTING DESERT DUST & MOTES
def render_desert_dust(img, t, gust, top_frac=0.38, bot_frac=0.92, strength=0.18, motes=True):
    """Translucent wind-blown red-gold canyon dust veil + sunlit floating dust motes."""
    if strength <= 0.005:
        return img
    hgt, wid = img.shape[:2]
    dp = dusk_progress(t)
    yy, xx = pixel_grid(hgt, wid)

    tex = fbm_tex(512, 1.55, 350, ax=0.65, ay=2.4)
    drift = t * (24.0 + 18.0 * gust) * S
    d_val = sample(tex, (xx + drift) * 0.18, yy * 0.34)

    y_top, y_bot = top_frac * hgt, bot_frac * hgt
    band = sstep(y_top, mix(y_top, y_bot, 0.35), yy) * (1.0 - sstep(mix(y_top, y_bot, 0.72), y_bot, yy))
    alpha = band * sstep(0.32, 0.85, d_val) * strength * (0.7 + 0.5 * gust)

    dust_col = mix(rgb(0.92, 0.58, 0.34), rgb(0.28, 0.19, 0.28), dp)
    out = over(img, dust_col, alpha.astype(np.float32))

    # Delicate floating sunlit dust motes in Acts I & II
    mote_vis = (1.0 - sstep(0.45, 0.85, dp)) * strength * 4.0
    if motes and mote_vis > 0.04:
        rng = np.random.RandomState(512)
        surf, ctx = new_surface(wid, hgt)
        for i in range(34):
            mx = (rng.rand() * wid + t * (28.0 + 36.0 * rng.rand()) * (0.6 + 0.6 * gust)) % wid
            my = hgt * (0.34 + 0.58 * rng.rand()) + math.sin(t * 1.7 + i) * 14.0 * S
            mr = (1.2 + 2.2 * rng.rand()) * S
            ma = (0.14 + 0.28 * rng.rand()) * min(1.0, mote_vis)
            ctx.arc(mx, my, mr, 0.0, TAU)
            ctx.set_source_rgba(1.0, 0.84, 0.52, ma)
            ctx.fill()
        m_pm, m_a = surface_to_np(surf)
        bb = core.alpha_bbox(m_a, pad=1)
        if bb is not None:
            out = over_pm(out, m_pm, m_a, bbox=bb)
    return out


# ========================================== 7. MULTI-PLANE WORLD SCENE COMPOSITOR
def compose_world_scene(
    backdrop,
    cam_pos,
    yaw,
    pitch,
    fl,
    t,
    gust,
    actors=(),
    focus_depth=8.0,
    dof_k=0.18,
    pan_ox=0.0,
    pan_oy=0.0,
    draw_platform=True,
    draw_telegraph=True,
    ruby_glow_z=None,
    dust_strength=0.16,
    shaft_strength=1.0,
):
    """
    Full multi-plane 3D camera compositor:
      1. Cropped pre-baked canyon sky/mesas + dynamic cirrus & sun shafts
      2. 3D ray-cast desert hardpan floor
      3. 3D perspective railway ballast, sleepers & twin gleaming steel rails
      4. 3D telegraph poles & wind-swaying catenary copper wires
      5. 3D wooden whistle-stop platform & warm lamp pool
      6. Depth-sorted actors & props with contact shadows, directional sun rim,
         optional warm point light, and optical depth-of-field blur!
      7. Foreground drifting canyon dust & sunlit motes
    """
    canvas = backdrop.canvas(t, gust, shaft_strength=shaft_strength)
    img = backdrop.crop(canvas, ox=pan_ox, oy=pan_oy)

    view = View(pos=cam_pos, yaw=yaw, pitch=pitch, fl=fl, w=W, h=H)
    sun_xy = view.angle_to_screen(SUN_AZ, sun_elevation(t))
    dp = dusk_progress(t)

    img = render_desert_floor(img, view, t)
    img = render_railway_corridor(img, view, t, ruby_glow_z=ruby_glow_z)
    if draw_telegraph:
        img = render_telegraph_line(img, view, t, gust)

    lamp_wpos = (DEPOT_POS[0] + 1.50, PLATFORM_Y + 1.90, DEPOT_POS[1])
    lamp_str = 0.25 + 0.75 * dp
    if draw_platform:
        img = render_platform(img, view, t, lamp_world_pos=lamp_wpos, lamp_strength=lamp_str)

    # Project lamp screen xy for actor warm fill
    lx_s, ly_s, lz_s = view.project([lamp_wpos])
    lamp_xy = (float(lx_s[0]), float(ly_s[0])) if lz_s[0] > 0.3 else None

    # Sort actors back-to-front by camera Z depth
    projected = []
    for ac in actors:
        wx = float(ac["X"])
        wy = float(ac.get("Y", PLATFORM_Y))
        wz = float(ac["Z"])
        sx, sy, cz = view.project([(wx, wy, wz)])
        if cz[0] <= 0.35:
            continue
        projected.append((float(cz[0]), float(sx[0]), float(sy[0]), ac))
    projected.sort(key=lambda item: item[0], reverse=True)

    # Soft contact shadows on platform/ground before actor bodies
    shd_surf, shd_ctx = new_surface()
    has_shd = False
    for cz, sx, sy, ac in projected:
        sw = ac.get("shadow_w", 0.34)
        if sw <= 0.0:
            continue
        px_per_m = view.fl / cz
        rx_sh = sw * px_per_m
        ry_sh = rx_sh * 0.22
        shd_ctx.save()
        shd_ctx.translate(sx - rx_sh * 0.28, sy)
        shd_ctx.scale(rx_sh, max(1.5, ry_sh))
        g_sh = cairo.RadialGradient(0.0, 0.0, 0.05, 0.0, 0.0, 1.0)
        g_sh.add_color_stop_rgba(0.0, 0.03, 0.02, 0.04, 0.52)
        g_sh.add_color_stop_rgba(1.0, 0.03, 0.02, 0.04, 0.0)
        shd_ctx.arc(0.0, 0.0, 1.0, 0.0, TAU)
        shd_ctx.set_source(g_sh)
        shd_ctx.fill()
        shd_ctx.restore()
        has_shd = True
    if has_shd:
        spm, sa = surface_to_np(shd_surf)
        sbb = core.alpha_bbox(sa, pad=2)
        if sbb is not None:
            img = over_pm(img, spm, sa, bbox=sbb)

    # Render each depth-sorted actor/prop with true scale, ROI lighting & lens DOF blur
    for cz, sx, sy, ac in projected:
        h_m = float(ac.get("height", 1.75))
        scale_px = h_m * view.fl / cz
        pm, a, anchor = render_actor_layer(ac["draw"], sx, sy, scale_px)

        blur_sig = float(ac.get("blur", abs(cz - focus_depth) * dof_k * S))
        rim_w = float(ac.get("rim_w", 3.0 * S))
        p_xy = ac.get("point_xy", lamp_xy)
        p_str = float(ac.get("point_strength", lamp_str * 0.55 if lamp_xy is not None else 0.0))
        p_rad = float(ac.get("point_radius", 260.0 * S))

        pm, a, bbox = light_and_blur_layer(
            pm, a, t,
            at_xy=(sx, sy - 0.5 * scale_px),
            sun_xy=sun_xy,
            rim_w=rim_w,
            sun_boost=float(ac.get("sun_boost", 1.0)),
            point_xy=p_xy,
            point_color=ac.get("point_color", None),
            point_strength=p_str,
            point_radius=p_rad,
            blur_sigma=blur_sig,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)

        # Optional emissive halo (depot lamp, signal lens, or caboose ruby tail-lamps!)
        glow_cb = ac.get("glow_cb", None)
        if glow_cb is not None:
            img = glow_cb(img, sx, sy, scale_px, anchor)

    if dust_strength > 0.005:
        img = render_desert_dust(img, t, gust, strength=dust_strength)

    return img
