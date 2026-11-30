"""
LAST STOP AT VERMILION — all 14 cinematic shots (00.000s – 60.000s, 1440 frames @ 24 fps).

Three-Act Structure:
  Act I   (00.0 – 21.5s, Shots 1–5)  : Golden-hour whistle-stop ritual, watch, Clara, semaphore pull
  Act II  (21.5 – 43.5s, Shots 6–10) : Rail tremor, steam locomotive arrival, boarding, window, departure
  Act III (43.5 – 60.0s, Shots 11–14): Window-strobe on Elias, ruby tail-lamps, signal reset, cut to black
"""
import math
import cairo
import cv2
import numpy as np
import core
from core import (
    W, H, S, TAU, SUN_AZ,
    LEVER_PULL_T, SEMAPHORE_UP_T, PEBBLE_TREMOR_T,
    STEAM_RELEASE_T, WHISTLE_T, WHEEL_START_T, SEMAPHORE_RESET_T, CUT_TO_BLACK_T,
    clamp01, sstep, ease_io, ease_out, ease_in, mix, rgb, pixel_grid, fbm_tex, sample,
    wind_gust, dusk_progress, sun_elevation, sun_colors, semaphore_state, train_kinematics,
    View, new_surface, surface_to_np, lgrad, rgrad, cr_path, fill_poly, fill_shape, ribbon,
    over, over_pm, light_and_blur_layer, render_actor_layer, render_point_glow,
)
from props import (
    draw_semaphore_tower, draw_signal_lever, draw_depot_structure,
    draw_driving_gear, draw_locomotive_side, draw_pullman_coach_side,
    draw_caboose_rear, draw_steam_plume,
)
from figures import (
    draw_E_back, draw_E_side, draw_E_watch_macro_hand, draw_E_portrait_strobe,
    draw_M_back, draw_M_side, draw_M_profile_closeup, draw_coach_window_closeup,
)
from world import (
    PLATFORM_Y, RAIL_Y, BALLAST_Y, DEPOT_POS, SEMAPHORE_POS, LEVER_POS,
    CanyonBackdrop, render_desert_floor, render_railway_corridor,
    render_telegraph_line, render_platform, render_desert_dust, compose_world_scene,
)

E_HEIGHT = 1.77
M_HEIGHT = 1.65

# ========================================================= PER-SHOT HDR GRADES
GRADES = {
    # Act I — Rich Chiaroscuro Late Golden Hour
    1:  dict(exp=1.02, tint=(1.05, 0.98, 0.92), lift=(-0.012, -0.014, -0.008), contrast=1.13, bloom=0.28, bloom_thresh=0.74, vig=0.25),
    2:  dict(exp=1.01, tint=(1.04, 0.98, 0.93), lift=(-0.012, -0.013, -0.007), contrast=1.13, bloom=0.25, bloom_thresh=0.76, vig=0.26),
    3:  dict(exp=1.03, tint=(1.05, 0.99, 0.92), lift=(-0.010, -0.012, -0.008), contrast=1.14, bloom=0.26, bloom_thresh=0.75, vig=0.30),
    4:  dict(exp=1.02, tint=(1.04, 0.97, 0.94), lift=(-0.010, -0.012, -0.006), contrast=1.12, bloom=0.27, bloom_thresh=0.74, vig=0.28),
    5:  dict(exp=1.02, tint=(1.05, 0.96, 0.91), lift=(-0.012, -0.014, -0.006), contrast=1.14, bloom=0.27, bloom_thresh=0.74, vig=0.27),
    # Act II — Burning Crimson-Amber Sunset & Steam
    6:  dict(exp=1.03, tint=(1.05, 0.95, 0.90), lift=(-0.012, -0.014, -0.006), contrast=1.15, bloom=0.30, bloom_thresh=0.70, vig=0.30),
    7:  dict(exp=1.02, tint=(1.05, 0.95, 0.90), lift=(-0.012, -0.014, -0.006), contrast=1.14, bloom=0.30, bloom_thresh=0.72, vig=0.26),
    8:  dict(exp=1.02, tint=(1.03, 0.97, 0.94), lift=(-0.009, -0.010, -0.004), contrast=1.11, bloom=0.28, bloom_thresh=0.73, vig=0.26),
    9:  dict(exp=1.04, tint=(1.04, 0.98, 0.93), lift=(-0.010, -0.012, -0.006), contrast=1.13, bloom=0.28, bloom_thresh=0.72, vig=0.32),
    10: dict(exp=1.02, tint=(1.05, 0.95, 0.91), lift=(-0.012, -0.013, -0.006), contrast=1.15, bloom=0.28, bloom_thresh=0.72, vig=0.29),
    # Act III — Deepening Crimson-Indigo Twilight
    11: dict(exp=1.04, tint=(1.00, 0.97, 1.03), lift=(-0.010, -0.010, -0.002), contrast=1.14, bloom=0.27, bloom_thresh=0.72, vig=0.32),
    12: dict(exp=1.04, tint=(0.96, 0.97, 1.06), lift=(-0.012, -0.010,  0.000), contrast=1.14, bloom=0.30, bloom_thresh=0.68, vig=0.30),
    13: dict(exp=1.06, tint=(0.94, 0.97, 1.08), lift=(-0.010, -0.008,  0.004), contrast=1.14, bloom=0.26, bloom_thresh=0.70, vig=0.32),
    14: dict(exp=1.04, tint=(0.93, 0.96, 1.09), lift=(-0.012, -0.010,  0.002), contrast=1.14, bloom=0.26, bloom_thresh=0.70, vig=0.34),
}


def _semaphore_glow_cb(arm_u):
    def _cb(img, sx, sy, sc, anchor):
        if anchor is None:
            return img
        (lx_loc, ly_loc), lcol = anchor
        gx = sx + lx_loc * sc
        gy = sy + ly_loc * sc
        c_arr = np.asarray(lcol, dtype=np.float32) * 1.25
        return render_point_glow(img, gx, gy, c_arr, 0.65, max(12.0 * S, 0.09 * sc))
    return _cb


def _depot_glow_cb(dusk_u):
    def _cb(img, sx, sy, sc, anchor):
        if anchor is None:
            return img
        lx_loc, ly_loc = anchor
        gx = sx + lx_loc * sc
        gy = sy + ly_loc * sc
        strength = 0.25 + 0.72 * dusk_u
        return render_point_glow(img, gx, gy, rgb(1.25, 0.78, 0.32), strength, max(18.0 * S, 0.16 * sc))
    return _cb


# ==================================================================== SHOT 1
class Shot1:
    """
    00:00.0 – 00:05.0  ~32mm Wide Establishing Crane Push into Vermilion Whistle-Stop.
    """
    T0, T1 = 0.0, 5.0

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=0.02, pitch=0.055, fl=1320.0 * S, cam_pos=(-0.55, 3.6, -12.5), t_ref=2.5, stars=False)

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, lev_u = semaphore_state(tg)

        cam_pos = (mix(-0.52, -0.68, u), mix(3.75, 2.65, u), mix(-13.8, -9.4, u))
        pitch = mix(0.062, 0.036, u)
        yaw = mix(0.018, 0.026, u)

        actors = [
            dict(
                draw=lambda c: draw_depot_structure(c, tg, g, dusk_u=dp, detail=0.9),
                X=DEPOT_POS[0], Y=PLATFORM_Y, Z=DEPOT_POS[1], height=3.45,
                shadow_w=1.35, rim_w=2.2 * S, glow_cb=_depot_glow_cb(dp),
            ),
            dict(
                draw=lambda c: draw_semaphore_tower(c, tg, arm_u=arm_u, dusk_u=dp, detail=0.9),
                X=SEMAPHORE_POS[0], Y=0.0, Z=SEMAPHORE_POS[1], height=6.60,
                shadow_w=0.45, rim_w=2.0 * S, glow_cb=_semaphore_glow_cb(arm_u),
            ),
            dict(
                draw=lambda c: draw_signal_lever(c, tg, lever_u=lev_u, detail=0.7),
                X=LEVER_POS[0], Y=PLATFORM_Y, Z=LEVER_POS[1], height=0.95,
                shadow_w=0.22, rim_w=1.6 * S,
            ),
            dict(
                draw=lambda c: draw_E_back(c, tg, g, detail=0.85),
                X=-2.05, Y=PLATFORM_Y, Z=-2.40, height=E_HEIGHT,
                shadow_w=0.34, rim_w=2.6 * S,
            ),
            dict(
                draw=lambda c: draw_M_back(c, tg, g, with_suitcase=True, detail=0.9),
                X=-1.68, Y=PLATFORM_Y, Z=0.45, height=M_HEIGHT,
                shadow_w=0.32, rim_w=2.8 * S,
            ),
        ]
        img = compose_world_scene(
            self.bd, cam_pos, yaw, pitch, 1320.0 * S, tg, g,
            actors=actors, focus_depth=11.5, dof_k=0.08,
            pan_ox=u * 14.0 * S, pan_oy=-u * 22.0 * S,
            dust_strength=0.17, shaft_strength=1.0,
        )
        return img, GRADES[1]


# ==================================================================== SHOT 2
class Shot2:
    """
    00:05.0 – 00:09.5  ~52mm Over-the-Shoulder Past Elias onto Clara on the Platform.
    """
    T0, T1 = 5.0, 9.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=0.04, pitch=0.022, fl=1980.0 * S, cam_pos=(-2.18, 2.28, -3.55), t_ref=7.2, stars=False)

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, lev_u = semaphore_state(tg)

        cam_pos = (
            mix(-2.22, -2.14, u) + 0.008 * math.sin(tg * 1.1),
            2.30 + 0.006 * math.sin(tg * 1.5),
            mix(-3.68, -3.38, u),
        )
        actors = [
            dict(
                draw=lambda c: draw_semaphore_tower(c, tg, arm_u=arm_u, dusk_u=dp, detail=0.95),
                X=SEMAPHORE_POS[0], Y=0.0, Z=SEMAPHORE_POS[1], height=6.60,
                shadow_w=0.42, rim_w=2.2 * S, blur=3.6 * S, glow_cb=_semaphore_glow_cb(arm_u),
            ),
            dict(
                draw=lambda c: draw_signal_lever(c, tg, lever_u=lev_u, detail=0.85),
                X=LEVER_POS[0], Y=PLATFORM_Y, Z=LEVER_POS[1], height=0.95,
                shadow_w=0.22, rim_w=1.8 * S, blur=1.4 * S,
            ),
            dict(
                draw=lambda c: draw_M_back(c, tg, g, with_suitcase=True, detail=1.0),
                X=-1.66, Y=PLATFORM_Y, Z=0.55, height=M_HEIGHT,
                shadow_w=0.32, rim_w=3.4 * S, blur=0.0,  # Sharp focal plane!
            ),
            # Foreground OTS: Elias's shoulder, cap & waistcoat softly blurred on left!
            dict(
                draw=lambda c: draw_E_back(c, tg, g, detail=0.8),
                X=-2.46, Y=PLATFORM_Y - 0.08, Z=-2.35, height=E_HEIGHT,
                shadow_w=0.0, rim_w=5.5 * S, blur=6.8 * S, sun_boost=1.15,
            ),
        ]
        img = compose_world_scene(
            self.bd, cam_pos, 0.045, 0.020, 1980.0 * S, tg, g,
            actors=actors, focus_depth=4.0, dof_k=0.22,
            pan_ox=u * 10.0 * S, dust_strength=0.15, shaft_strength=0.95,
        )
        return img, GRADES[2]


# ==================================================================== SHOT 3
class Shot3:
    """
    00:09.5 – 00:13.5  ~85mm Macro Insert on Elias's Open Brass Railroad Pocket Watch.
    """
    T0, T1 = 9.5, 13.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=0.06, pitch=0.02, fl=2200.0 * S, cam_pos=(-1.8, 2.1, -2.0), t_ref=11.5, overscan=1.08, stars=False)
        # Pre-blur creamy golden-canyon background bokeh once for high speed!
        base = self.bd.canvas(11.5, 0.35, shaft_strength=0.6)
        base = render_desert_floor(base, self.bd.view, 11.5)
        q = cv2.resize(base, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), 5.2 * S)
        self.bokeh_bg = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)

    def frame(self, tl, tg, fi):
        g = wind_gust(tg)
        img = self.bokeh_bg.copy()

        # Subtle organic breathing drift of Elias's cradling hand
        bx = 0.50 * W + 4.5 * S * math.sin(tg * 1.35)
        by = 0.54 * H + 5.5 * S * math.sin(tg * 1.85 + 0.6)
        sc = 0.78 * H

        surf, ctx = new_surface()
        ctx.save()
        ctx.translate(bx, by)
        ctx.scale(sc, sc)
        draw_E_watch_macro_hand(ctx, tg, g)
        ctx.restore()
        pm, a = surface_to_np(surf)

        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(bx, by),
            sun_xy=(0.86 * W, 0.14 * H),
            rim_w=4.2 * S,
            sun_boost=1.18,
            blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)

        # Warm golden specular sun-glint flare on upper-right brass watch bow
        img = render_point_glow(img, bx + 0.24 * sc, by - 0.28 * sc, rgb(1.35, 0.95, 0.48), 0.34, 48.0 * S)
        img = render_desert_dust(img, tg, g, top_frac=0.05, bot_frac=0.98, strength=0.10, motes=True)
        return img, GRADES[3]


# ==================================================================== SHOT 4
class Shot4:
    """
    00:13.5 – 00:17.5  ~80mm Golden-Hour Profile Close-Up of Clara.
    """
    T0, T1 = 13.5, 17.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=-0.16, pitch=0.015, fl=2400.0 * S, cam_pos=(-1.8, 2.3, 0.0), t_ref=15.5, overscan=1.12, stars=False)
        base = self.bd.canvas(15.5, 0.45, shaft_strength=0.8)
        base = render_desert_floor(base, self.bd.view, 15.5)
        q = cv2.resize(base, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), 4.6 * S)
        self.bokeh_plate = cv2.resize(q, (self.bd.cw, self.bd.ch), interpolation=cv2.INTER_LINEAR)

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        img = self.bd.crop(self.bokeh_plate, ox=u * 16.0 * S)

        # Expressive micro-acting: glances down at ticket (14.0..15.1s), slow blink (15.2..16.0s), gentle nod (16.3..17.2s)
        glance_down = sstep(13.85, 14.45, tg) * (1.0 - sstep(14.95, 15.55, tg))
        blink = math.exp(-((tg - 15.55) / 0.24) ** 2)
        nod = math.sin(clamp01((tg - 16.25) / 0.85) * math.pi)

        mx = 0.45 * W - u * 8.0 * S
        my = 0.47 * H + 3.5 * S * math.sin(tg * 1.95)
        sc = 0.56 * H

        surf, ctx = new_surface()
        ctx.save()
        ctx.translate(mx, my)
        ctx.scale(sc, sc)
        draw_M_profile_closeup(ctx, tg, g, blink=blink, glance_down=glance_down, nod=nod)
        ctx.restore()
        pm, a = surface_to_np(surf)

        # Molten golden sunset rim from right (+X) + soft canyon lavender fill on left!
        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(mx, my),
            sun_xy=(W * 1.12, H * 0.36),
            rim_w=5.2 * S,
            sun_boost=1.30,
            point_xy=(-0.15 * W, 0.35 * H),
            point_color=rgb(0.48, 0.52, 0.82),
            point_strength=0.45,
            point_radius=900.0 * S,
            blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)

        img = render_desert_dust(img, tg, g, top_frac=0.10, bot_frac=0.95, strength=0.11, motes=True)
        return img, GRADES[4]


# ==================================================================== SHOT 5
class Shot5:
    """
    00:17.5 – 00:21.5  ~38mm Low-Angle Mechanical Action: Elias Hauls Signal Lever & Semaphore Rises!
    Frames BOTH Elias bracing on the platform left-of-center AND the towering semaphore mast
    swinging its vermilion blade into the burning sunset sky right-of-center!
    """
    T0, T1 = 17.5, 21.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=-0.03, pitch=-0.145, fl=1320.0 * S, cam_pos=(-1.50, 1.34, -3.45), t_ref=19.5, overscan=1.14, stars=False)

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, lev_u = semaphore_state(tg)

        pitch = mix(-0.130, -0.165, ease_io((tg - 18.2) / 1.4))
        cam_pos = (-1.50, 1.34, mix(-3.60, -3.30, u))

        # Compute lever grip point in Elias's local height coordinates so his hands stay locked on the bar!
        ang_lev = mix(0.44, -0.44, lev_u)
        elias_x = -2.36
        lev_x = -1.78
        lev_hand_dx = (lev_x - elias_x) + math.sin(ang_lev) * 0.82 * 0.95
        lev_hand_dy = (-0.08 - math.cos(ang_lev) * 0.82) * 0.95
        grip_local = (lev_hand_dx / E_HEIGHT, lev_hand_dy / E_HEIGHT)

        actors = [
            dict(
                draw=lambda c: draw_semaphore_tower(c, tg, arm_u=arm_u, dusk_u=dp, detail=1.0),
                X=-0.35, Y=0.0, Z=8.40, height=6.50,
                shadow_w=0.40, rim_w=3.2 * S, blur=0.4 * S, glow_cb=_semaphore_glow_cb(arm_u),
            ),
            dict(
                draw=lambda c: draw_signal_lever(c, tg, lever_u=lev_u, detail=1.0),
                X=lev_x, Y=PLATFORM_Y, Z=LEVER_POS[1], height=0.95,
                shadow_w=0.24, rim_w=2.8 * S, blur=0.0,
            ),
            dict(
                draw=lambda c: draw_E_side(c, tg, g, pull_lever=lev_u, lever_grip_xy=grip_local, facing=1.0, detail=1.0),
                X=elias_x, Y=PLATFORM_Y, Z=LEVER_POS[1], height=E_HEIGHT,
                shadow_w=0.35, rim_w=3.6 * S, blur=0.0,
            ),
        ]
        img = compose_world_scene(
            self.bd, cam_pos, -0.03, pitch, 1320.0 * S, tg, g,
            actors=actors, focus_depth=5.8, dof_k=0.05,
            pan_oy=-ease_io((tg - 18.2) / 1.4) * 24.0 * S,
            dust_strength=0.13, shaft_strength=0.9,
        )
        return img, GRADES[5]


# ==================================================================== SHOT 6
class Shot6:
    """
    00:21.5 – 00:25.5  ~85mm Extreme Low Macro on the Steel Rail & Chattering Pebbles!
    Camera sits inches above the tie-plate looking straight down the track toward the approaching
    locomotive headlamp; at 22.40s, desert quartz pebbles begin dancing on the vibrating iron!
    """
    T0, T1 = 21.5, 25.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=SUN_AZ, pitch=0.015, fl=2200.0 * S, cam_pos=(0.55, 0.58, -1.0), t_ref=23.5, overscan=1.08, stars=False)
        base = self.bd.canvas(23.5, 0.35, shaft_strength=0.5)
        base = render_desert_floor(base, self.bd.view, 23.5)
        base = render_railway_corridor(base, self.bd.view, 23.5)
        q = cv2.resize(base, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), 3.6 * S)
        self.bg_blur = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)

    def frame(self, tl, tg, fi):
        u = tl / (self.T1 - self.T0)
        g = wind_gust(tg)

        # High-frequency mechanical rail micro-vibration on camera after 22.4s!
        trem = sstep(PEBBLE_TREMOR_T - 0.15, 25.2, tg)
        vib_y = trem * 1.5 * S * math.sin(tg * 58.0)

        img = self.bg_blur.copy()

        # Distant approaching locomotive parabolic headlamp blooming at the rail vanishing point!
        hl_x, hl_y = 0.52 * W, 0.43 * H + vib_y
        hl_str = 0.28 + 1.35 * (u ** 1.65)
        img = render_point_glow(img, hl_x, hl_y, rgb(1.65, 1.25, 0.68), hl_str, (44.0 + 76.0 * u) * S)
        img = render_point_glow(img, hl_x, hl_y, rgb(2.10, 1.85, 1.35), hl_str * 0.85, (12.0 + 18.0 * u) * S)

        # --- Sharp Foreground Macro: Receding Sleepers, Iron Tie-Plate, Spikes & Continuous T-Rail ---
        surf, ctx = new_surface()
        base_y = 0.81 * H + vib_y
        vp_y = hl_y + 22.0 * S

        # 1. Perspective series of receding creosote sleepers leading to vanishing point
        for k_tie in range(7, 0, -1):
            tu = (k_tie / 8.0) ** 1.85
            ty = mix(vp_y + 8 * S, base_y - 26 * S, tu)
            th = max(2.5 * S, 24.0 * S * tu)
            tw_l = mix(40 * S, 0.85 * W, tu)
            tw_r = mix(55 * S, 0.95 * W, tu)
            alpha_tie = float(clamp01(0.28 + 0.68 * tu))
            fill_poly(ctx, [(hl_x - tw_l, ty), (hl_x + tw_r, ty), (hl_x + tw_r * 1.04, ty + th), (hl_x - tw_l * 1.04, ty + th)],
                      (0.13, 0.07, 0.06), alpha=alpha_tie)

        # Companion right-hand rail receding in soft mid-distance perspective
        fill_poly(
            ctx,
            [(1.08 * W, base_y - 12 * S), (1.13 * W, base_y - 12 * S),
             (hl_x + 20 * S, vp_y + 2 * S), (hl_x + 15 * S, vp_y + 2 * S)],
            (0.68, 0.50, 0.34), alpha=0.55,
        )

        # 2. Hero foreground creosote timber sleeper across bottom of frame
        fill_poly(
            ctx,
            [(-20, base_y - 8 * S), (W + 20, base_y - 16 * S), (W + 20, H + 20), (-20, H + 20)],
            (0.14, 0.08, 0.06),
            grad=lgrad(0, base_y - 12 * S, 0, H, (0.24, 0.13, 0.08), (0.06, 0.03, 0.03)),
        )
        ctx.set_source_rgba(0.04, 0.02, 0.02, 0.60)
        ctx.set_line_width(2.2 * S)
        for gy_off in (24, 58, 102, 148):
            ctx.move_to(0, base_y + gy_off * S)
            ctx.line_to(W, base_y + (gy_off - 10) * S)
        ctx.stroke()

        # 3. Heavy ribbed cast-iron tie-plate bolted onto foreground sleeper
        px0, px1 = 0.16 * W, 0.78 * W
        fill_poly(
            ctx,
            [(px0 + 38 * S, base_y - 14 * S), (px1 - 24 * S, base_y - 18 * S),
             (px1 + 18 * S, base_y + 22 * S), (px0 - 18 * S, base_y + 26 * S)],
            (0.20, 0.10, 0.07),
            grad=lgrad(px0, base_y - 16 * S, px1, base_y + 24 * S, (0.34, 0.17, 0.11), (0.10, 0.05, 0.04)),
        )
        fill_poly(
            ctx,
            [(px0 - 18 * S, base_y + 26 * S), (px1 + 18 * S, base_y + 22 * S),
             (px1 + 18 * S, base_y + 34 * S), (px0 - 18 * S, base_y + 38 * S)],
            (0.07, 0.03, 0.03),
        )

        # 4. Continuous Heavy Steel T-Rail running unbroken from PAST bottom edge (y_exit = H+60) into (hl_x, vp_y)!
        rx_exit = 0.23 * W
        y_exit = H + 60 * S
        # (a) Wide flat rail foot / flange resting on tie-plate
        fill_poly(
            ctx,
            [(rx_exit - 185 * S, y_exit), (rx_exit + 215 * S, y_exit),
             (hl_x + 8 * S, vp_y + 3 * S), (hl_x - 8 * S, vp_y + 3 * S)],
            (0.14, 0.08, 0.07),
            grad=lgrad(rx_exit - 170 * S, base_y, rx_exit + 200 * S, base_y, (0.28, 0.15, 0.11), (0.08, 0.04, 0.04)),
        )
        # (b) Deeply shadowed concave steel rail web on right side under railhead overhang
        fill_poly(
            ctx,
            [(rx_exit + 62 * S, y_exit), (rx_exit + 135 * S, y_exit),
             (hl_x + 5.5 * S, vp_y + 2.5 * S), (hl_x + 3.5 * S, vp_y + 1.5 * S)],
            (0.06, 0.03, 0.04),
        )
        # (c) Vertical right cheek of steel railhead
        fill_poly(
            ctx,
            [(rx_exit + 72 * S, y_exit), (rx_exit + 88 * S, y_exit),
             (hl_x + 4.8 * S, vp_y + 1.5 * S), (hl_x + 4.2 * S, vp_y)],
            (0.24, 0.17, 0.17),
        )
        # (d) Sunlit left vertical cheek of steel railhead
        fill_poly(
            ctx,
            [(rx_exit - 88 * S, y_exit), (rx_exit - 72 * S, y_exit),
             (hl_x - 4.2 * S, vp_y), (hl_x - 4.8 * S, vp_y + 1.5 * S)],
            (0.56, 0.34, 0.22),
        )
        # (e) Mirror-burnished running top of steel railhead (runs 100% continuously past bottom of screen!)
        rg_head = cairo.LinearGradient(rx_exit, H, hl_x, vp_y)
        rg_head.add_color_stop_rgba(0.0, 0.56, 0.50, 0.50, 1.0)
        rg_head.add_color_stop_rgba(0.42, 0.96, 0.74, 0.44, 1.0)
        rg_head.add_color_stop_rgba(1.0, 1.00, 0.94, 0.76, 1.0)
        fill_poly(
            ctx,
            [(rx_exit - 72 * S, y_exit), (rx_exit + 72 * S, y_exit),
             (hl_x + 4.2 * S, vp_y), (hl_x - 4.2 * S, vp_y)],
            (0.95, 0.80, 0.55), grad=rg_head,
        )
        ribbon(
            ctx,
            [(rx_exit + 4 * S, y_exit), (hl_x, vp_y)],
            28.0 * S, 2.2 * S, (1.0, 0.95, 0.80), alpha=0.72 + 0.25 * u,
        )

        # (f) Forged iron railroad spikes clamping left & right rail flanges onto tie-plate
        for sx_sp, s_dir in ((0.435 * W, 1.0), (0.185 * W, -1.0)):
            fill_poly(
                ctx,
                [(sx_sp - 14 * S, base_y + 6 * S), (sx_sp + 16 * S, base_y + 6 * S),
                 (sx_sp + 18 * S, base_y - 34 * S), (sx_sp - 22 * S * s_dir, base_y - 44 * S),
                 (sx_sp - 16 * S, base_y - 24 * S)],
                (0.16, 0.09, 0.07),
            )

        # --- 5. Chattering Desert Quartz & Sandstone Pebbles on the Right Tie-Plate! ---
        pebbles = [
            (0.585 * W, base_y + 2 * S, 14.0 * S, 9.8 * S, (0.78, 0.48, 0.32), 41.0, 0.0),
            (0.650 * W, base_y + 8 * S, 10.5 * S, 7.5 * S, (0.86, 0.70, 0.52), 49.0, 1.3),
            (0.540 * W, base_y + 12 * S, 8.2 * S, 6.0 * S, (0.66, 0.35, 0.22), 57.0, 2.4),
            (0.705 * W, base_y + 1 * S,  6.6 * S, 4.8 * S, (0.82, 0.58, 0.40), 63.0, 0.7),
            (0.618 * W, base_y + 15 * S, 5.2 * S, 4.0 * S, (0.90, 0.76, 0.58), 71.0, 1.9),
        ]
        for px_p, py_p, rx_p, ry_p, pcol, freq, ph in pebbles:
            hop = abs(math.sin(tg * freq + ph)) * (trem ** 1.35) * (18.0 * S * (10.0 * S / rx_p) ** 0.45)
            jit_x = math.sin(tg * (freq * 0.73) + ph) * trem * 3.5 * S
            rot = math.sin(tg * (freq * 0.5) + ph) * trem * 0.32

            # Contact shadow stays on tie-plate while pebble hops above it!
            ctx.save()
            ctx.translate(px_p + jit_x, py_p + 2 * S)
            ctx.scale(rx_p * (1.0 + 0.15 * hop / (15 * S)), ry_p * 0.42)
            ctx.arc(0.0, 0.0, 1.0, 0.0, TAU)
            ctx.restore()
            ctx.set_source_rgba(0.04, 0.02, 0.02, max(0.15, 0.65 - hop / (28.0 * S)))
            ctx.fill()

            # Bouncing sunlit pebble!
            ctx.save()
            ctx.translate(px_p + jit_x, py_p - hop)
            ctx.rotate(rot)
            fill_shape(
                ctx,
                [(-rx_p, 0.1 * ry_p), (-0.5 * rx_p, -ry_p), (0.6 * rx_p, -0.85 * ry_p),
                 (rx_p, 0.2 * ry_p), (0.3 * rx_p, 0.85 * ry_p), (-0.6 * rx_p, 0.75 * ry_p)],
                pcol, grad=lgrad(0, -ry_p, 0, ry_p, tuple(min(1.0, c * 1.28) for c in pcol), tuple(c * 0.52 for c in pcol)),
            )
            ctx.restore()

        pm, a = surface_to_np(surf)
        bb = core.alpha_bbox(a, pad=2)
        if bb is not None:
            img = over_pm(img, pm, a, bbox=bb)

        img = render_desert_dust(img, tg, g, top_frac=0.25, bot_frac=0.95, strength=0.14, motes=True)
        return img, GRADES[6]


# ==================================================================== SHOT 7
class Shot7:
    """
    00:25.5 – 00:30.5  ~30mm Dramatic Trackside Elevation: The Dusk Steam Express Arrives!
    Locomotive decelerates from left to right along the raised canyon trackway with
    cycling crank-slider rods, backlit golden-crimson steam billows, and brake sparks!
    """
    T0, T1 = 25.5, 30.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=-0.12, pitch=0.02, fl=1380.0 * S, cam_pos=(0.0, 2.2, -10.0), t_ref=28.0, overscan=1.22, stars=False)

    def frame(self, tl, tg, fi):
        u = ease_out(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        z_nose, v_mps, theta = train_kinematics(tg)

        pan = mix(-80.0 * S, 65.0 * S, u)
        canvas = self.bd.canvas(tg, g, shaft_strength=0.95)
        cw, ch = self.bd.cw, self.bd.ch

        # Ground & raised railway ballast berm across lower frame
        track_y = int(0.76 * ch)
        yy, xx = pixel_grid(ch - track_y + 40, cw)
        soil = sample(fbm_tex(256, 1.5, 340), xx * 0.7, yy * 0.9)
        desert_strip = rgb(0.32, 0.15, 0.10) * (0.78 + 0.42 * soil)[..., None]
        canvas[track_y - 40:] = mix(canvas[track_y - 40:], desert_strip, sstep(0.0, 28.0 * S, yy)[..., None])

        # Scale: 1 meter = 86 * S pixels -> grand monumental locomotive scale!
        pm_m = 86.0 * S
        loco_sc = 3.85 * pm_m  # ~331 px boiler/stack unit

        # Locomotive nose advances from 0.24*cw to 0.84*cw as z_nose brakes into station!
        nose_x = self.bd.cw * 0.5 + (z_nose - 5.2) * pm_m * 0.46

        surf, ctx = new_surface(cw, ch)

        # Raised ballast & wooden platform silhouette on right where train pulls in
        fill_poly(ctx, [(0, track_y + 8 * S), (cw, track_y + 8 * S), (cw, ch), (0, ch)], (0.12, 0.07, 0.07))
        ctx.set_source_rgb(0.88, 0.66, 0.42)
        ctx.set_line_width(3.0 * S)
        ctx.move_to(0, track_y)
        ctx.line_to(cw, track_y)
        ctx.stroke()

        # Semaphore tower standing ahead at platform entrance
        sem_x = self.bd.cw * 0.5 + (9.5 - 5.2) * pm_m * 0.46 + 110 * S
        arm_u, _ = semaphore_state(tg)
        ctx.save()
        ctx.translate(sem_x, track_y + 6 * S)
        ctx.scale(5.4 * pm_m, 5.4 * pm_m)
        draw_semaphore_tower(ctx, tg, arm_u=arm_u, dusk_u=dp, detail=0.85)
        ctx.restore()

        # Coupled Pullman coach trailing behind tender!
        coach_cx = nose_x - 2.48 * loco_sc
        ctx.save()
        ctx.translate(coach_cx, track_y)
        ctx.scale(loco_sc * 0.96, loco_sc * 0.96)
        draw_pullman_coach_side(ctx, tg, dusk_u=dp, detail=0.9)
        ctx.restore()

        # Steam Locomotive + cycling driving wheels + decelerating brake sparks!
        sparks = clamp01(v_mps / 8.0) * sstep(25.7, 26.5, tg) * (1.0 - sstep(29.6, 30.4, tg))
        ctx.save()
        ctx.translate(nose_x - 1.00 * loco_sc, track_y)
        ctx.scale(loco_sc, loco_sc)
        (st_lx, st_ly), (cyl_lx, cyl_ly), (hl_lx, hl_ly) = draw_locomotive_side(
            ctx, tg, theta, dusk_u=dp, brake_sparks=sparks, facing=1.0, detail=1.0,
        )
        ctx.restore()

        # Sculptural backlit smokestack plume trailing up-and-left!
        st_x = (nose_x - 1.00 * loco_sc) + st_lx * loco_sc
        st_y = track_y + st_ly * loco_sc
        draw_steam_plume(
            ctx, (st_x, st_y),
            drift_vec=(-165.0 * S - v_mps * 14.0 * S, -28.0 * S),
            age_span=2.8, t=tg, n_puffs=22, base_r=26.0 * S, dusk_u=dp, alpha_scale=0.95, seed=17,
        )
        # Cylinder drain steam jetting forward near rail!
        cyl_x = (nose_x - 1.00 * loco_sc) + cyl_lx * loco_sc
        cyl_y = track_y + cyl_ly * loco_sc
        draw_steam_plume(
            ctx, (cyl_x, cyl_y),
            drift_vec=(-90.0 * S, 6.0 * S),
            age_span=1.6, t=tg * 1.6, n_puffs=12, base_r=15.0 * S, dusk_u=dp, alpha_scale=0.72, seed=29,
        )

        pm, a = surface_to_np(surf)
        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(nose_x - 0.5 * loco_sc, track_y - 0.5 * loco_sc),
            sun_xy=(cw * 0.62, ch * 0.38),
            rim_w=3.2 * S, sun_boost=1.15, blur_sigma=0.0,
        )
        if bbox is not None:
            canvas = over_pm(canvas, pm, a, bbox=bbox)

        # Bright parabolic headlamp cone & glow!
        hl_sx = (nose_x - 1.00 * loco_sc) + hl_lx * loco_sc
        hl_sy = track_y + hl_ly * loco_sc
        canvas = render_point_glow(canvas, hl_sx, hl_sy, rgb(1.75, 1.35, 0.72), 0.95, 78.0 * S)

        img = self.bd.crop(canvas, ox=pan)
        img = render_desert_dust(img, tg, g, top_frac=0.45, bot_frac=0.95, strength=0.16, motes=False)
        return img, GRADES[7]


# ==================================================================== SHOT 8
class Shot8:
    """
    00:30.5 – 00:35.0  ~50mm Medium Platform Shot Through Parting White Cylinder Steam:
    Elias tips his stationmaster's cap in farewell while Clara lifts her suitcase to board!
    """
    T0, T1 = 30.5, 35.0

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=0.12, pitch=0.015, fl=1950.0 * S, cam_pos=(-2.8, 1.9, -3.5), t_ref=32.8, overscan=1.08, stars=False)

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        dp = dusk_progress(tg)

        img = self.bd.crop(self.bd.canvas(tg, g, shaft_strength=0.6), ox=u * 10.0 * S)

        surf, ctx = new_surface()
        plat_y = 0.85 * H

        # Background halted dark-olive Pullman passenger coach & open vestibule on right!
        coach_sc = 0.96 * H
        ctx.save()
        ctx.translate(0.76 * W, plat_y + 0.14 * H)
        ctx.scale(coach_sc, coach_sc)
        draw_pullman_coach_side(ctx, tg, dusk_u=dp, detail=1.0)
        ctx.restore()

        # Wooden whistle-stop platform planks across bottom
        fill_poly(
            ctx,
            [(-20, plat_y), (W + 20, plat_y), (W + 20, H + 20), (-20, H + 20)],
            (0.24, 0.14, 0.10), grad=lgrad(0, plat_y, 0, H, (0.36, 0.21, 0.14), (0.12, 0.07, 0.06)),
        )
        ctx.set_source_rgba(0.06, 0.03, 0.03, 0.45)
        ctx.set_line_width(2.0 * S)
        for px_l in np.linspace(40 * S, W - 40 * S, 16):
            ctx.move_to(px_l, plat_y)
            ctx.line_to(px_l - 45 * S, H)
        ctx.stroke()

        # Back-layer drifting steam behind characters
        steam_env = sstep(30.65, 31.35, tg) * (1.0 - 0.58 * sstep(32.4, 34.8, tg))
        draw_steam_plume(
            ctx, (0.95 * W, plat_y - 10 * S),
            drift_vec=(-340.0 * S, -35.0 * S),
            age_span=2.6, t=tg, n_puffs=16, base_r=48.0 * S, dusk_u=dp, alpha_scale=0.65 * steam_env, seed=41,
        )

        # Elias on left tipping his stationmaster's cap gently (31.6 .. 33.8s)
        cap_tip = sstep(31.45, 32.35, tg) * (1.0 - 0.45 * sstep(33.6, 34.6, tg))
        ctx.save()
        ctx.translate(0.29 * W, plat_y + 12 * S)
        ctx.scale(0.66 * H, 0.66 * H)
        draw_E_side(ctx, tg, g, cap_tip=cap_tip, facing=1.0, detail=1.0)
        ctx.restore()

        # Clara on right lifting her leather suitcase & stepping toward the Pullman vestibule!
        lift_u = ease_io((tg - 31.3) / 1.4)
        step_u = ease_io((tg - 32.6) / 1.9)
        mx = mix(0.56 * W, 0.66 * W, step_u)
        ctx.save()
        ctx.translate(mx, plat_y + 10 * S)
        ctx.scale(0.62 * H, 0.62 * H)
        draw_M_side(ctx, tg, g, lift_case=lift_u, step_up=step_u, facing=1.0, detail=1.0)
        ctx.restore()

        # Foreground translucent cylinder steam washing across their boots & parting!
        draw_steam_plume(
            ctx, (0.92 * W, plat_y + 24 * S),
            drift_vec=(-420.0 * S, -18.0 * S),
            age_span=2.2, t=tg + 0.4, n_puffs=14, base_r=54.0 * S, dusk_u=dp, alpha_scale=0.72 * steam_env, seed=43,
        )

        pm, a = surface_to_np(surf)
        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(0.45 * W, 0.55 * H),
            sun_xy=(0.12 * W, 0.22 * H),
            rim_w=3.4 * S, sun_boost=1.05,
            point_xy=(0.74 * W, 0.44 * H),
            point_color=rgb(1.25, 0.80, 0.35),
            point_strength=0.65, point_radius=460.0 * S,
            blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)
        return img, GRADES[8]


# ==================================================================== SHOT 9
class Shot9:
    """
    00:35.0 – 00:39.5  ~85mm Intimate Close-Up Through the Brass-Trimmed Pullman Window:
    Clara sits inside the warm tungsten compartment and places her fingertips near the glass!
    """
    T0, T1 = 35.0, 39.5

    def __init__(self):
        pass

    def frame(self, tl, tg, fi):
        u = ease_io(tl / (self.T1 - self.T0))
        g = wind_gust(tg)
        hand_u = ease_io((tg - 35.65) / 1.65)

        # Render slightly overscanned for gentle camera push-in onto the window
        ow, oh = int(W * 1.06), int(H * 1.06)
        surf, ctx = new_surface(ow, oh)
        draw_coach_window_closeup(ctx, ow, oh, tg, g, hand_to_glass=hand_u)
        pm, _ = surface_to_np(surf)

        # Subtle push-in crop
        zoom = mix(1.0, 1.045, u)
        cw_c = int(round(W / zoom))
        ch_c = int(round(H / zoom))
        x0 = (ow - cw_c) // 2
        y0 = (oh - ch_c) // 2
        img = cv2.resize(pm[y0:y0 + ch_c, x0:x0 + cw_c], (W, H), interpolation=cv2.INTER_LINEAR)

        # Add HDR warm sconce glow bloom inside upper-left of coach window!
        img = render_point_glow(img, 0.26 * W, 0.34 * H, rgb(1.25, 0.78, 0.32), 0.42, 165.0 * S)
        return img, GRADES[9]


# ==================================================================== SHOT 10
class Shot10:
    """
    00:39.5 – 00:43.5  ~45mm Low Mechanical Close-Up: Whistle Steam & Driving Wheel Lurch!
    At 40.10s steam surges from cylinder cocks; at 41.00s the spoked driving wheel,
    coupling rod & piston rod lurch into smooth rotation!
    """
    T0, T1 = 39.5, 43.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=-0.10, pitch=0.01, fl=1800.0 * S, cam_pos=(0.0, 1.1, 0.0), t_ref=41.5, overscan=1.10, stars=False)
        base = self.bd.canvas(41.5, 0.35, shaft_strength=0.4)
        base = render_desert_floor(base, self.bd.view, 41.5)
        q = cv2.resize(base, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), 3.2 * S)
        self.bg_plate = cv2.resize(q, (self.bd.cw, self.bd.ch), interpolation=cv2.INTER_LINEAR)

    def frame(self, tl, tg, fi):
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        z_nose, v_mps, theta = train_kinematics(tg)

        # Camera tracks partially with the accelerating wheel before letting it pull ahead!
        dz = z_nose - 12.0  # 0.0 before 41.0s, then grows quadratically
        cam_follow = min(dz * 0.62, 1.65)
        rel_x = (dz - cam_follow) * 210.0 * S

        img = self.bd.crop(self.bg_plate, ox=min(85.0 * S, cam_follow * 48.0 * S))

        surf, ctx = new_surface()
        rail_y = 0.84 * H

        # Foreground ballast, sleepers & gleaming steel railhead
        fill_poly(ctx, [(-20, rail_y + 18 * S), (W + 20, rail_y + 18 * S), (W + 20, H + 20), (-20, H + 20)], (0.09, 0.06, 0.07))
        tie_shift = (cam_follow * 210.0 * S) % (142.0 * S)
        for tx in np.arange(-140 * S, W + 200 * S, 142.0 * S):
            tx_s = tx - tie_shift
            fill_poly(ctx, [(tx_s, rail_y + 14 * S), (tx_s + 64 * S, rail_y + 14 * S),
                            (tx_s + 72 * S, rail_y + 42 * S), (tx_s - 8 * S, rail_y + 42 * S)], (0.16, 0.09, 0.07))
        # Steel rail web & sunlit railhead
        fill_poly(ctx, [(-20, rail_y), (W + 20, rail_y), (W + 20, rail_y + 18 * S), (-20, rail_y + 18 * S)], (0.16, 0.12, 0.14))
        fill_poly(ctx, [(-20, rail_y - 8 * S), (W + 20, rail_y - 8 * S), (W + 20, rail_y + 2 * S), (-20, rail_y + 2 * S)], (0.86, 0.64, 0.44))

        # Dark locomotive underframe & running board above wheels
        wx_center = 0.34 * W + rel_x
        R_px = 235.0 * S
        fill_poly(
            ctx,
            [(wx_center - 3.2 * R_px, -20), (wx_center + 4.4 * R_px, -20),
             (wx_center + 4.4 * R_px, rail_y - R_px * 1.65), (wx_center - 3.2 * R_px, rail_y - R_px * 1.65)],
            (0.08, 0.08, 0.11),
        )
        # Oxide-red running board skirt
        fill_poly(
            ctx,
            [(wx_center - 3.2 * R_px, rail_y - R_px * 1.72), (wx_center + 4.4 * R_px, rail_y - R_px * 1.72),
             (wx_center + 4.4 * R_px, rail_y - R_px * 1.56), (wx_center - 3.2 * R_px, rail_y - R_px * 1.56)],
            (0.46, 0.12, 0.10),
        )

        # True Coupled Driving-Wheel & Crank-Slider Piston Rod Rig!
        draw_driving_gear(
            ctx,
            (wx_center - 1.12 * R_px, rail_y - R_px - 4 * S),
            (wx_center + 1.12 * R_px, rail_y - R_px - 4 * S),
            R_px, theta, facing=1.0, detail=1.0,
        )

        # Pressurized steam bursts synced with 40.1s whistle & 41.0s cylinder chuffs!
        steam_jet = sstep(40.05, 40.30, tg) * (0.55 + 0.45 * sstep(40.95, 41.35, tg))
        if steam_jet > 0.02:
            cyl_sx = wx_center + 3.85 * R_px
            draw_steam_plume(
                ctx, (cyl_sx, rail_y - R_px * 0.72),
                drift_vec=(-310.0 * S - v_mps * 40.0 * S, 24.0 * S),
                age_span=1.7, t=tg * 1.8, n_puffs=18, base_r=38.0 * S,
                dusk_u=dp, alpha_scale=0.88 * steam_jet, seed=61,
            )

        pm, a = surface_to_np(surf)
        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(wx_center, rail_y - R_px),
            sun_xy=(0.85 * W, 0.25 * H),
            rim_w=3.5 * S, sun_boost=1.15, blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)
        return img, GRADES[10]


# ==================================================================== SHOT 11
class Shot11:
    """
    00:43.5 – 00:48.5  ~55mm Emotional Strobing-Light Portrait of Elias on the Platform!
    Illuminated golden Pullman coach windows stream rapidly past off-camera right (43.5..47.1s),
    casting rhythmic strobing rectangles of amber light across his weathered face & spectacles
    until the final caboose clears, leaving him in cool indigo twilight as a red leaf swirls past!
    """
    T0, T1 = 43.5, 48.5

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=-0.22, pitch=0.015, fl=2250.0 * S, cam_pos=(-2.0, 2.2, 0.0), t_ref=46.0, overscan=1.08, stars=True)
        base = self.bd.canvas(46.0, 0.45, shaft_strength=0.25)
        base = render_desert_floor(base, self.bd.view, 46.0)
        q = cv2.resize(base, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        q = cv2.GaussianBlur(q, (0, 0), 4.8 * S)
        self.bokeh_bg = cv2.resize(q, (W, H), interpolation=cv2.INTER_LINEAR)

    def frame(self, tl, tg, fi):
        g = wind_gust(tg)
        z_nose, v_mps, _ = train_kinematics(tg)

        # Train coaches occupy [z_nose - 46.0 .. z_nose - 15.0]; Elias stands at Z = 0.0!
        # At t=43.5s, z_nose = 15.8m (coach 1 right in front of Elias!);
        # At t=47.15s, z_nose - 46.0 passes Z = 0.0 (caboose clears Elias into open twilight!)
        z_rel = z_nose - 15.0  # how far coaches have traveled past Elias
        in_train = sstep(-0.5, 0.8, z_rel) * (1.0 - sstep(29.8, 31.8, z_rel))

        # Periodic Pullman windows every 1.65m -> crisp-soft rectangular light pulses!
        win_phase = (z_rel / 1.65) * TAU
        raw_pulse = max(0.0, math.sin(win_phase)) ** 1.6
        strobe_int = float(clamp01(raw_pulse * in_train))

        img = self.bokeh_bg.copy()
        # Subtle warm bounce on background dust haze during each window flash
        if strobe_int > 0.02:
            yy, xx = pixel_grid(H, W)
            beam = np.exp(-(((xx - 0.72 * W) / (0.45 * W)) ** 2)) * strobe_int * 0.16
            img += rgb(1.15, 0.68, 0.28) * beam[..., None]

        # Elias's eyes & head subtly follow the departing coaches toward +X as the last car clears!
        look_follow = ease_io((tg - 44.2) / 3.2)
        ex = 0.44 * W
        ey = 0.48 * H + 3.0 * S * math.sin(tg * 1.65)
        sc = 0.54 * H

        surf, ctx = new_surface()
        ctx.save()
        ctx.translate(ex, ey)
        ctx.scale(sc, sc)
        draw_E_portrait_strobe(ctx, tg, g, strobe_int=strobe_int, look_follow=look_follow)
        ctx.restore()
        pm, a = surface_to_np(surf)

        # Dynamic point-light strobe from passing golden coach windows on camera-right!
        # Plus brief ruby-red tail-lantern wash right at z_rel ~ 31.0m (t ~ 47.1s)!
        ruby_flash = math.exp(-((z_rel - 31.2) / 1.4) ** 2)
        p_col = mix(rgb(1.35, 0.82, 0.34), rgb(1.35, 0.22, 0.18), clamp01(ruby_flash * 1.2))
        p_str = max(strobe_int * 1.25, ruby_flash * 0.85)

        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(ex, ey),
            sun_xy=(0.95 * W, 0.42 * H),
            rim_w=4.8 * S, sun_boost=0.45,
            point_xy=(W * 1.05, H * 0.46),
            point_color=p_col,
            point_strength=p_str,
            point_radius=820.0 * S,
            blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)

        # Aerodynamic wake gust at 46.7..48.4s whips dry crimson-ochre cottonwood leaves across open air!
        if tg > 46.65:
            lsurf, lctx = new_surface()
            for l_off, y_base, sc_l, rot_k in (
                (0.00, 0.62, 1.15, 6.2),
                (0.22, 0.86, 0.82, -8.4),
            ):
                lu = (tg - 46.65 - l_off) / 1.65
                if 0.0 < lu < 1.0:
                    lx_f = mix(1.04 * W, -0.06 * W, lu)
                    ly_f = (y_base - 0.07 * math.sin(lu * math.pi * 1.6)) * H + math.sin(tg * 8.5 + l_off * 9.0) * 14.0 * S
                    lctx.save()
                    lctx.translate(lx_f, ly_f)
                    lctx.rotate(tg * rot_k + l_off * 4.0)
                    lctx.scale(sc_l, sc_l)
                    fill_shape(lctx, [(-28 * S, 0), (-6 * S, -14 * S), (28 * S, 0), (-6 * S, 13 * S)], (0.78, 0.30, 0.15))
                    ribbon(lctx, [(-34 * S, 2 * S), (24 * S, 0)], 2.4 * S, 1.0 * S, (0.42, 0.15, 0.08))
                    lctx.restore()
            lpm, la = surface_to_np(lsurf)
            lbb = core.alpha_bbox(la, pad=10)
            if lbb is not None:
                y0, y1, x0, x1 = lbb
                lpm[y0:y1, x0:x1] = cv2.GaussianBlur(lpm[y0:y1, x0:x1], (0, 0), 1.3 * S)
                la[y0:y1, x0:x1] = cv2.GaussianBlur(la[y0:y1, x0:x1], (0, 0), 1.3 * S)
                img = over_pm(img, lpm, la, bbox=lbb)

        img = render_desert_dust(img, tg, g, top_frac=0.20, bot_frac=0.95, strength=0.14 + 0.12 * ruby_flash, motes=False)
        return img, GRADES[11]


# ==================================================================== SHOT 12
class Shot12:
    """
    00:48.5 – 00:53.0  ~35mm Symmetrical Down-the-Tracks Wide:
    Elias stands alone at the platform edge as the dark caboose shrinks into the violet canyon,
    its twin ruby-red tail lanterns glowing smaller and smaller along the steel rails!
    """
    T0, T1 = 48.5, 53.0

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=SUN_AZ, pitch=0.018, fl=1520.0 * S, cam_pos=(0.0, 1.92, -4.5), t_ref=50.8, stars=True)

    def frame(self, tl, tg, fi):
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, lev_u = semaphore_state(tg)
        z_nose, _, _ = train_kinematics(tg)
        z_caboose = max(18.0, z_nose - 46.0)  # recedes from ~22m to ~76m!

        def caboose_ruby_glow(img_in, sx, sy, sc, anchor):
            if not anchor:
                return img_in
            for lx, ly in anchor:
                gx = sx + lx * sc
                gy = sy + ly * sc
                img_in = render_point_glow(img_in, gx, gy, rgb(1.65, 0.18, 0.15), 0.95, max(14.0 * S, 0.22 * sc))
                img_in = render_point_glow(img_in, gx, gy, rgb(2.10, 0.55, 0.35), 0.75, max(5.0 * S, 0.07 * sc))
            return img_in

        actors = [
            dict(
                draw=lambda c: draw_caboose_rear(c, tg, dusk_u=dp),
                X=0.0, Y=RAIL_Y, Z=z_caboose, height=3.85,
                shadow_w=0.95, rim_w=1.6 * S, blur=0.4 * S,
                glow_cb=caboose_ruby_glow,
            ),
            dict(
                draw=lambda c: draw_semaphore_tower(c, tg, arm_u=arm_u, dusk_u=dp, detail=0.9),
                X=SEMAPHORE_POS[0], Y=0.0, Z=SEMAPHORE_POS[1], height=6.60,
                shadow_w=0.40, rim_w=2.0 * S, glow_cb=_semaphore_glow_cb(arm_u),
            ),
            dict(
                draw=lambda c: draw_E_back(c, tg, g, detail=0.95),
                X=-1.68, Y=PLATFORM_Y, Z=0.80, height=E_HEIGHT,
                shadow_w=0.34, rim_w=2.4 * S, blur=0.0,
            ),
        ]
        img = compose_world_scene(
            self.bd, (0.0, 1.92, -4.5), SUN_AZ, 0.018, 1520.0 * S, tg, g,
            actors=actors, focus_depth=6.5, dof_k=0.04,
            ruby_glow_z=z_caboose, dust_strength=0.12, shaft_strength=0.15,
        )
        return img, GRADES[12]


# ==================================================================== SHOT 13
class Shot13:
    """
    00:53.0 – 00:56.5  ~65mm Twilight Close-Up on the Semaphore Signal Head:
    Against emerging stars, the vermilion blade drops to horizontal rest at 54.20s
    with a crisp mechanical iron clack — hard-cutting the musical score to silence!
    """
    T0, T1 = 53.0, 56.5

    def __init__(self):
        # Tilted high into the canyon sky (pitch=-0.27) so the semaphore blade & lamp stand against the stars!
        self.bd = CanyonBackdrop(yaw=SUN_AZ, pitch=-0.27, fl=1950.0 * S, cam_pos=(-1.8, 2.0, 2.0), t_ref=54.8, overscan=1.06, stars=True)

    def frame(self, tl, tg, fi):
        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, _ = semaphore_state(tg)

        img = self.bd.crop(self.bd.canvas(tg, g, shaft_strength=0.0))

        # Render upper mast & spectacle/blade large and crisp against the starry indigo sky!
        surf, ctx = new_surface()
        sx = 0.44 * W
        sy_base = 2.65 * H
        sc = 2.25 * H
        ctx.save()
        ctx.translate(sx, sy_base)
        ctx.scale(sc, sc)
        anchor = draw_semaphore_tower(ctx, tg, arm_u=arm_u, dusk_u=dp, detail=1.0)
        ctx.restore()

        pm, a = surface_to_np(surf)
        pm, a, bbox = light_and_blur_layer(
            pm, a, tg,
            at_xy=(sx, 0.44 * H),
            sun_xy=(0.75 * W, 0.85 * H),
            rim_w=3.2 * S, sun_boost=0.85, blur_sigma=0.0,
        )
        if bbox is not None:
            img = over_pm(img, pm, a, bbox=bbox)

        img = _semaphore_glow_cb(arm_u)(img, sx, sy_base, sc, anchor)
        return img, GRADES[13]


# ==================================================================== SHOT 14
class Shot14:
    """
    00:56.5 – 01:00.0  ~32mm Final Static Twilight Master & Hard Cut to Black at 58.80s:
    The empty railway vanishes into indigo twilight; Elias walks slowly back toward the
    warm porch lamp of the solitary wooden depot. Hard cut to black & silence at 58.80s.
    """
    T0, T1 = 56.5, 60.0

    def __init__(self):
        self.bd = CanyonBackdrop(yaw=0.025, pitch=0.038, fl=1360.0 * S, cam_pos=(-0.68, 2.65, -9.4), t_ref=57.8, overscan=1.06, stars=True)

    def frame(self, tl, tg, fi):
        if tg >= CUT_TO_BLACK_T:
            return None, GRADES[14]

        g = wind_gust(tg)
        dp = dusk_progress(tg)
        arm_u, lev_u = semaphore_state(tg)

        # Elias walks slowly from platform edge (-1.75, +0.4) back toward warm depot porch (-2.65, -0.9)
        walk_u = ease_io((tg - 56.55) / 2.20)
        ex = mix(-1.78, -2.58, walk_u)
        ez = mix(0.45, -0.85, walk_u)
        step_ph = (tg - 56.5) * 6.2 if tg > 56.55 else 0.0

        actors = [
            dict(
                draw=lambda c: draw_depot_structure(c, tg, g, dusk_u=dp, detail=0.95),
                X=DEPOT_POS[0], Y=PLATFORM_Y, Z=DEPOT_POS[1], height=3.45,
                shadow_w=1.35, rim_w=2.0 * S, glow_cb=_depot_glow_cb(dp),
            ),
            dict(
                draw=lambda c: draw_semaphore_tower(c, tg, arm_u=arm_u, dusk_u=dp, detail=0.9),
                X=SEMAPHORE_POS[0], Y=0.0, Z=SEMAPHORE_POS[1], height=6.60,
                shadow_w=0.45, rim_w=1.8 * S, glow_cb=_semaphore_glow_cb(arm_u),
            ),
            dict(
                draw=lambda c: draw_signal_lever(c, tg, lever_u=lev_u, detail=0.75),
                X=LEVER_POS[0], Y=PLATFORM_Y, Z=LEVER_POS[1], height=0.95,
                shadow_w=0.22, rim_w=1.5 * S,
            ),
            dict(
                draw=lambda c: draw_E_back(c, tg, g, step_phase=step_ph, detail=0.9),
                X=ex, Y=PLATFORM_Y, Z=ez, height=E_HEIGHT,
                shadow_w=0.34, rim_w=2.4 * S, point_strength=0.95,
            ),
        ]
        img = compose_world_scene(
            self.bd, (-0.68, 2.65, -9.4), 0.025, 0.038, 1360.0 * S, tg, g,
            actors=actors, focus_depth=9.5, dof_k=0.06,
            dust_strength=0.09, shaft_strength=0.0,
        )
        return img, GRADES[14]


SHOTS = [
    Shot1, Shot2, Shot3, Shot4, Shot5, Shot6, Shot7,
    Shot8, Shot9, Shot10, Shot11, Shot12, Shot13, Shot14,
]


def shot_for(t):
    for cls in SHOTS:
        if cls.T0 <= t < cls.T1:
            return cls
    return SHOTS[-1]
