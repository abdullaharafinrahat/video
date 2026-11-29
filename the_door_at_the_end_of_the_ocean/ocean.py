"""
ocean.py — Procedural multi-frequency ocean surface, Fresnel shallow-water optics,
sky/door/character reflections, specular sun glints, and interactive footstep ripples.
"""
import math
import numpy as np
import cv2
from core import W, H, fbm, clamp, smooth, col8, draw_line
from world import sample_sky_rays, sky_key_colors, SUN_AZ, SUN_EL


def render_sky_and_ocean(
    cam,
    t,
    man_pos=(0.0, -5.0),
    door_open_amt=0.0,
    room_glow_amt=0.0,
    footsteps=(),
    boat_pos=None,
    scale=2,
):
    """
    Renders the complete 3D sky dome and procedural ocean surface for camera `cam` at time `t`.
    Base surface optics are computed on a (W//scale, H//scale) grid for vectorized speed,
    upsampled smoothly to (W, H), and then crisp full-resolution vector wave crests and
    expanding footstep/boat ripple rings are drawn at 1920x1080.
    """
    xs, ys = cam.pixel_axes(scale=scale)
    dx, dy, dz = cam.ray_dirs(xs, ys)
    rlen = np.sqrt(dx * dx + dy * dy + dz * dz + 1e-8)
    dx_n, dy_n, dz_n = dx / rlen, dy / rlen, dz / rlen

    # 1. Sample sky for all rays (used directly where dy >= 0, and as base reflection where dy < 0)
    sky_img = sample_sky_rays(dx_n, dy_n, dz_n, t)
    out = sky_img.copy()

    # Mask for rays intersecting the ocean plane Y = 0
    water_mask = dy_n < -0.0008
    if not np.any(water_mask):
        return cv2.resize(np.clip(out, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)

    # 2. Compute 3D world intersection (wx, 0, wz) for water pixels
    eye_x, eye_y, eye_z = float(cam.eye[0]), max(float(cam.eye[1]), 0.05), float(cam.eye[2])
    wy_dir = np.minimum(dy_n[water_mask], -0.0008)
    dist = np.minimum(-eye_y / wy_dir, 450.0)

    wx = eye_x + dx_n[water_mask] * dist
    wz = eye_z + dz_n[water_mask] * dist

    # Distance attenuation for high-frequency waves (prevents distant aliasing, creates depth)
    atten_near = 1.0 / (1.0 + 0.035 * dist)
    atten_mid = 1.0 / (1.0 + 0.012 * dist)
    atten_far = 1.0 / (1.0 + 0.003 * dist)

    # 3. Multi-frequency overlapping procedural wave field
    # Swell 1: Long open-ocean swell moving toward -Z / slight +X
    p1 = wz * 1.35 + wx * 0.22 + t * 1.45
    w1_z = np.cos(p1) * 0.038 * atten_far
    w1_x = np.cos(p1) * 0.007 * atten_far

    # Swell 2: Diagonal cross-swell
    p2 = wz * 2.85 - wx * 0.95 + t * 2.15 + 1.3 * np.sin(wx * 0.45 - t * 0.4)
    w2_z = np.cos(p2) * 0.030 * atten_mid
    w2_x = -np.cos(p2) * 0.011 * atten_mid

    # Chop 3: Medium wind-driven wavelets with phase modulation
    p3 = wz * 6.40 + wx * 2.15 - t * 3.30 + 0.9 * np.cos(wz * 1.2 + t * 0.8)
    w3_z = np.cos(p3) * 0.024 * atten_mid
    w3_x = np.sin(p3) * 0.014 * atten_mid

    # Capillary 4: Fine close-range shimmer
    p4 = wz * 15.5 - wx * 5.2 + t * 5.10
    w4_z = np.cos(p4) * 0.016 * atten_near
    w4_x = -np.sin(p4) * 0.012 * atten_near

    nx = w1_x + w2_x + w3_x + w4_x
    nz = w1_z + w2_z + w3_z + w4_z

    # 4. Interactive circular ripples from footsteps, door base, and paper boat
    for t_step, fx, fz, amp in footsteps:
        dt = t - t_step
        if 0.0 < dt < 5.2:
            rx_d = wx - fx
            rz_d = wz - fz
            r_step = np.sqrt(rx_d * rx_d + rz_d * rz_d + 1e-6)
            ring_r = 0.62 * dt
            env = np.exp(-((r_step - ring_r) / (0.22 + 0.08 * dt)) ** 2) * math.exp(-0.48 * dt) * amp
            wave_r = np.sin((r_step - ring_r) * 28.0) * env * atten_near
            nx += wave_r * (rx_d / r_step) * 0.065
            nz += wave_r * (rz_d / r_step) * 0.065

    # Subtle standing ripple around the wooden door base at (0, 0)
    r_door = np.sqrt(wx * wx + wz * wz + 1e-6)
    door_env = np.exp(-r_door * 0.65) * atten_near
    door_rip = np.sin(r_door * 18.0 - t * 3.2) * door_env * 0.022
    nx += door_rip * (wx / r_door)
    nz += door_rip * (wz / r_door)

    # Ripple around the floating paper boat if present
    if boat_pos is not None:
        bx, bz = boat_pos
        rbx, rbz = wx - bx, wz - bz
        r_b = np.sqrt(rbx * rbx + rbz * rbz + 1e-6)
        b_env = np.exp(-r_b * 1.8) * atten_near
        b_rip = np.sin(r_b * 32.0 - t * 5.0) * b_env * 0.032
        nx += b_rip * (rbx / r_b)
        nz += b_rip * (rbz / r_b)

    # 5. Perturbed reflected sky lookup
    ref_dx = dx_n[water_mask] + nx * 0.85
    ref_dy = np.abs(dy_n[water_mask]) + nz * 0.38
    ref_dz = dz_n[water_mask] + nz * 0.55

    # Sample sky along reflected ray (reshape to 2D strip for cv2.remap)
    n_pts = ref_dx.shape[0]
    refl_sky = sample_sky_rays(ref_dx[None, :], ref_dy[None, :], ref_dz[None, :], t)[0]

    # 6. Fresnel-inspired brightness & shallow water bed translucency
    cos_theta = clamp(-dy_n[water_mask], 0.0, 1.0)
    # Near the viewer (high cos_theta, small dist): shallow translucent ocean floor visible
    # Far toward the horizon (low cos_theta, large dist): pure mirror sky reflection
    fresnel = clamp(0.14 + 0.86 * ((1.0 - cos_theta) ** 3.2), 0.0, 1.0)
    horizon_merge = 1.0 - np.exp(-dist * 0.028)
    refl_weight = clamp(fresnel * (0.72 + 0.28 * horizon_merge) + 0.22 * horizon_merge, 0.0, 1.0)

    # Shallow seabed / underwater color with subtle caustic wave modulation
    pal = sky_key_colors(t)
    shallow_base = (0.22 * pal["zenith"] + 0.14 * pal["horizon"] + np.array([0.05, 0.14, 0.18], np.float32)) * 255.0
    caustic = 0.88 + 0.24 * clamp(0.5 + 8.0 * (w3_z + w4_x), 0.0, 1.0)
    seabed_col = shallow_base[None, :] * caustic[:, None]

    water_col = seabed_col * (1.0 - refl_weight[:, None]) + refl_sky * refl_weight[:, None]

    # 7. Directional reflections: Door reflection, Interior Warm Light Spill, and Character Reflection
    # 7a. Wooden Door reflection on water in front of (0, 0) for wz < 0.15
    in_front_door = (wz < 0.15) & (wz > -16.0)
    if np.any(in_front_door):
        # Horizontal wave distortion of the reflected door column
        wx_disp = wx + nx * 2.2 + 0.04 * np.sin(wz * 9.0 + t * 4.0)
        door_half_w = 0.52
        door_len = np.clip((0.15 - wz) / 7.5, 0.0, 1.0)
        in_door_col = np.exp(-((wx_disp / door_half_w) ** 4)) * np.exp(-np.maximum(-wz, 0.0) * 0.24) * (wz < 0.15)

        # Dark aged wood reflection
        wood_refl_col = np.array([48.0, 36.0, 28.0], dtype=np.float32)
        water_col = water_col * (1.0 - 0.58 * in_door_col[:, None]) + wood_refl_col[None, :] * (0.58 * in_door_col[:, None])

        # Warm golden interior light spill across the ocean when the door opens!
        if room_glow_amt > 0.01:
            spill_w = 0.48 + 0.35 * np.clip(-wz / 5.0, 0.0, 1.5)
            spill_mask = (
                np.exp(-((wx_disp / spill_w) ** 2))
                * np.exp(-np.maximum(-wz, 0.0) * 0.20)
                * (wz < 0.12)
                * room_glow_amt
            )
            # Modulate golden light with water wave crests
            crest_mod = 0.72 + 0.55 * np.sin(wz * 11.0 - t * 4.2 + wx * 3.0) ** 2
            warm_gold = np.array([255.0, 198.0, 108.0], dtype=np.float32)
            water_col = water_col + warm_gold[None, :] * (spill_mask * crest_mod * 0.78)[:, None]

    # 7b. Protagonist reflection in the shallow water beneath him
    mx, mz = float(man_pos[0]), float(man_pos[1])
    dz_man = mz - wz
    dx_man = (wx + nx * 1.4) - mx
    man_refl_mask = (
        (dz_man > -0.15)
        & (dz_man < 3.2)
        & (np.abs(dx_man) < 0.42)
    )
    if np.any(man_refl_mask):
        m_env = (
            np.exp(-((dx_man / 0.21) ** 2))
            * np.exp(-np.maximum(dz_man, 0.0) * 0.85)
            * (dz_man > -0.10)
        )
        # Ripple break-up on character reflection
        rip_break = 0.65 + 0.35 * np.sin(wz * 18.0 - t * 5.0)
        char_refl_col = np.array([34.0, 36.0, 44.0], dtype=np.float32)
        alpha_m = np.clip(m_env * rip_break * 0.62, 0.0, 0.68)[:, None]
        water_col = water_col * (1.0 - alpha_m) + char_refl_col[None, :] * alpha_m

    # 7c. Paper boat reflection on water
    if boat_pos is not None:
        bx, bz = float(boat_pos[0]), float(boat_pos[1])
        dbx = (wx + nx * 0.6) - bx
        dbz = bz - wz
        b_refl = np.exp(-((dbx / 0.11) ** 2) - ((dbz - 0.06) / 0.16) ** 2)
        white_refl = np.array([235.0, 228.0, 215.0], dtype=np.float32)
        water_col = water_col * (1.0 - 0.55 * b_refl[:, None]) + white_refl[None, :] * (0.55 * b_refl[:, None])

    # 8. Controlled sun specular highlights along the sun path
    az_ray = np.arctan2(dx_n[water_mask], dz_n[water_mask])
    d_az_sun = np.arctan2(np.sin(az_ray - SUN_AZ + nx * 1.8), np.cos(az_ray - SUN_AZ + nx * 1.8))
    sun_col = pal["sun"] * 255.0
    glint_band = np.exp(-((d_az_sun / 0.16) ** 2))
    wave_peak = smooth(clamp((nz + 0.015) / 0.048, 0.0, 1.0)) ** 2
    glint = glint_band * wave_peak * (0.35 + 0.65 * horizon_merge)
    water_col = water_col + sun_col[None, :] * (glint * 0.58)[:, None]

    # 9. Seamless atmospheric horizon blend
    hz_col = pal["horizon"] * 255.0
    hz_fog = np.exp(-np.maximum(-dy_n[water_mask], 0.0) / 0.014)[:, None]
    water_col = water_col * (1.0 - hz_fog) + hz_col[None, :] * hz_fog

    out[water_mask] = np.clip(water_col, 0.0, 255.0)
    canvas = cv2.resize(out.astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR)

    # 10. Crisp 1920x1080 vector ripple rings & delicate surface wave-crest filaments
    _draw_vector_ripples(canvas, cam, t, footsteps, man_pos, boat_pos, pal)
    return canvas


def _draw_vector_ripples(canvas, cam, t, footsteps, man_pos, boat_pos, pal):
    """Draws anti-aliased expanding concentric ripple rings and subtle wave highlights in 3D perspective."""
    hi_col = col8(pal["horizon"] * 0.82 + pal["sun"] * 0.25)
    sub_col = col8(pal["ambient"] * 0.72 + pal["horizon"] * 0.22)

    def draw_ring_3d(cx, cz, radius, color, thickness=1.2, n_seg=36, arc_phase=0.0):
        if radius < 0.03:
            return
        angs = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=True)
        pts3d = np.stack([
            cx + radius * np.cos(angs),
            np.zeros_like(angs),
            cz + radius * np.sin(angs),
        ], axis=1)
        xy, z = cam.project(pts3d)
        if z.min() <= 0.12:
            return
        # Draw two broken elliptical arcs so the ring looks organic and liquid
        a0 = int((arc_phase % 1.0) * (n_seg // 2))
        seg1 = xy[a0 : a0 + n_seg // 2 - 2]
        seg2 = xy[(a0 + n_seg // 2) % n_seg :]
        if len(seg1) >= 3:
            draw_line(canvas, seg1, color, thickness=thickness, closed=False)
        if len(seg2) >= 3:
            draw_line(canvas, seg2, color, thickness=thickness, closed=False)

    # Expanding footstep rings
    for idx, (t_step, fx, fz, amp) in enumerate(footsteps):
        dt = t - t_step
        if 0.02 < dt < 4.5:
            fade = math.exp(-0.55 * dt) * amp
            if fade < 0.12:
                continue
            r1 = 0.08 + 0.62 * dt
            r2 = max(0.04, r1 - 0.16)
            c_ring = col8(pal["horizon"] * (0.55 + 0.35 * fade) + np.array([0.08, 0.10, 0.12]) * (1.0 - fade))
            draw_ring_3d(fx, fz, r1, c_ring, thickness=1.0 + 0.7 * fade, arc_phase=idx * 0.37)
            if dt > 0.25 and fade > 0.22:
                draw_ring_3d(fx, fz, r2, sub_col, thickness=1.0, arc_phase=idx * 0.37 + 0.5)

    # Subtle ankle contact ripple around the protagonist
    mx, mz = float(man_pos[0]), float(man_pos[1])
    r_ankle = 0.14 + 0.08 * ((t * 0.9) % 1.0)
    draw_ring_3d(mx, mz, r_ankle, hi_col, thickness=1.1, arc_phase=t * 0.3)

    # Subtle contact ripple around the wooden door base
    for side_x in (-0.44, 0.0, 0.44):
        r_d = 0.16 + 0.12 * (((t * 0.65) + side_x) % 1.0)
        draw_ring_3d(side_x, 0.0, r_d, sub_col, thickness=1.0, arc_phase=side_x * 2.1)

    # Paper boat floating ripples & wake
    if boat_pos is not None:
        bx, bz = float(boat_pos[0]), float(boat_pos[1])
        for k in range(3):
            prog = ((t * 0.85 + k * 0.33) % 1.0)
            r_b = 0.07 + 0.38 * prog
            c_b = col8(pal["horizon"] * (0.85 - 0.35 * prog))
            draw_ring_3d(bx, bz - 0.08 * prog, r_b, c_b, thickness=1.3 * (1.0 - 0.5 * prog), arc_phase=k * 0.4)
