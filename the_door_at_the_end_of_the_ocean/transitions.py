"""
transitions.py — Artistic scene transitions and the multi-stage memory dissolution
(Shot 07: 00:47–00:55) for THE DOOR AT THE END OF THE OCEAN.

Implements a non-linear, multi-mechanism transition instead of a simple opacity fade:
  1. Floorboards ripple and transition from the bottom up into ocean waves.
  2. Curtains and walls dissolve into drifting atmospheric ribbons carried by the wind.
  3. Table and chairs fracture horizontally into shimmering water reflections.
  4. Warm interior light gradually loses intensity.
  5. The child dissolves into warm golden light and ascending reflection motes
     just before the protagonist's reaching hand can touch him.
"""
import math
import numpy as np
import cv2
from core import W, H, clamp, smooth, seg, fbm, col8, fill_poly, draw_line, bezier_curve
from interior import compute_portal_mask, render_interior_room


def dissolution_state(t):
    """Returns the staggered artistic dissolution parameters for time t in [0..60]."""
    if t < 47.0:
        return {
            "active": False,
            "done": False,
            "light_intensity": 1.0,
            "floor_ripple": 0.0,
            "curtain_dissolve": 0.0,
            "table_fracture": 0.0,
            "child_dissolve": 0.0,
            "wave_erosion": 0.0,
        }
    if t >= 54.0:
        return {
            "active": False,
            "done": True,
            "light_intensity": 0.0,
            "floor_ripple": 1.0,
            "curtain_dissolve": 1.0,
            "table_fracture": 1.0,
            "child_dissolve": 1.0,
            "wave_erosion": 1.0,
        }

    return {
        "active": True,
        "done": False,
        "light_intensity": 1.0 - 0.88 * seg(t, 47.4, 53.6),
        "floor_ripple": seg(t, 47.1, 50.8),
        "curtain_dissolve": seg(t, 47.8, 51.8),
        "table_fracture": seg(t, 48.6, 52.6),
        "child_dissolve": seg(t, 49.4, 53.4),
        "wave_erosion": seg(t, 47.5, 53.8),
    }


def render_portal_and_room(canvas, cam, t, open_angle, child_pose):
    """
    Renders the interior room clipped through the open doorway portal onto `canvas`
    (which already contains the sky and ocean). During Shot 07 (47.0..54.0s),
    executes the multi-layered artistic dissolution into the surrounding ocean.
    """
    state = dissolution_state(t)
    if state["done"] or open_angle <= 0.015:
        return

    portal_mask, bbox = compute_portal_mask(cam, open_angle)
    if bbox is None:
        return

    x0, y0, x1, y1 = bbox
    rw, rh = x1 - x0, y1 - y0
    if rw < 2 or rh < 2:
        return

    # Render the interior room into a working buffer (initialized with the ocean/sky behind it
    # so as individual room elements dissolve, the true ocean/sky beneath naturally emerges)
    room_buf = canvas.copy()
    render_interior_room(
        room_buf,
        cam,
        t,
        child_pose,
        light_intensity=state["light_intensity"],
        floor_ripple_amt=state["floor_ripple"],
        curtain_dissolve_amt=state["curtain_dissolve"],
        table_fracture_amt=state["table_fracture"],
        child_dissolve_amt=state["child_dissolve"],
    )

    roi_ocean = canvas[y0:y1, x0:x1].astype(np.float32)
    roi_room = room_buf[y0:y1, x0:x1].astype(np.float32)
    p_mask = (portal_mask[y0:y1, x0:x1].astype(np.float32) / 255.0)[..., None]

    if state["active"]:
        erosion = state["wave_erosion"]
        yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
        u_norm = xx / max(rw - 1.0, 1.0)
        v_norm = yy / max(rh - 1.0, 1.0)  # 0 at top of doorway, 1 at ocean threshold bottom

        # 1. Horizontal water-reflection wave displacement across the dissolving room
        wave_amp = (4.0 + 38.0 * (erosion ** 1.4)) * (0.35 + 0.65 * v_norm)
        wave_dx = wave_amp * np.sin(yy * 0.24 - t * 6.5 + u_norm * 4.0)
        wave_dy = (2.0 + 12.0 * erosion) * np.cos(xx * 0.14 - t * 4.8)
        roi_room = cv2.remap(
            roi_room,
            np.clip(xx + wave_dx, 0, rw - 1),
            np.clip(yy + wave_dy, 0, rh - 1),
            interpolation=cv2.INTER_LINEAR,
        )

        # 2. Organic bottom-up ocean ripple mask + fractal atmospheric erosion
        noise_tex = cv2.resize(fbm(256, 8, 4, seed=55), (rw, rh), interpolation=cv2.INTER_LINEAR)
        ripple_rings = 0.5 + 0.5 * np.sin((1.0 - v_norm) * 26.0 - t * 5.5 + noise_tex * 4.5)

        # Bottom of the room (floor) turns into ocean first; upper room dissolves into mist
        keep_thresh = (1.0 - v_norm) * 0.48 + noise_tex * 0.36 + ripple_rings * 0.16
        room_vis = smooth(clamp((keep_thresh - erosion * 1.12 + 0.18) / 0.28, 0.0, 1.0))[..., None]

        # Add golden-white reflection shimmer along the dissolving boundary
        edge_band = (room_vis * (1.0 - room_vis) * 4.0)
        gold_shimmer = np.array([255.0, 216.0, 148.0], dtype=np.float32)
        roi_blended = (
            roi_ocean * (1.0 - room_vis)
            + roi_room * room_vis
            + gold_shimmer[None, None, :] * edge_band * (1.0 - erosion * 0.6) * 0.55
        )
        out_roi = roi_ocean * (1.0 - p_mask) + roi_blended * p_mask
        canvas[y0:y1, x0:x1] = np.clip(out_roi, 0, 255).astype(np.uint8)

        # 3. Drifting atmospheric curtain ribbons & warm light motes where the child was sitting
        _draw_dissolution_ribbons_and_motes(canvas, cam, t, erosion, state["child_dissolve"])
    else:
        out_roi = roi_ocean * (1.0 - p_mask) + roi_room * p_mask
        canvas[y0:y1, x0:x1] = np.clip(out_roi, 0, 255).astype(np.uint8)


def _draw_dissolution_ribbons_and_motes(canvas, cam, t, erosion, child_dissolve):
    """
    Draws drifting atmospheric shapes from the dissolving curtains and warm light
    reflections ascending from the child's silhouette during Shot 07.
    """
    if erosion <= 0.02 or erosion >= 0.98:
        return

    env = math.sin(erosion * math.pi)
    overlay = canvas.copy()

    # 1. Curtains dissolving into soft drifting atmospheric shapes/ribbons
    for k in range(5):
        drift = (t - 47.5) * (0.22 + 0.05 * k)
        y_base = 1.15 + 0.16 * k + 0.08 * math.sin(t * 1.4 + k)
        x_start = -0.55 + 0.25 * drift
        z_depth = 1.65 - 0.15 * k
        p0 = [x_start, y_base, z_depth]
        p1 = [x_start + 0.22, y_base + 0.08 * math.sin(t * 2.0 + k), z_depth - 0.1]
        p2 = [x_start + 0.45, y_base - 0.06 * math.cos(t * 1.8 + k), z_depth - 0.2]
        p3 = [x_start + 0.68, y_base + 0.05, z_depth - 0.3]
        xy_pts, z_pts = cam.project(np.array([p0, p1, p2, p3], dtype=np.float64))
        if z_pts.min() > 0.1:
            curve = bezier_curve(xy_pts[0], xy_pts[1], xy_pts[2], xy_pts[3], num=14)
            c_rib = col8((0.92, 0.84, 0.74))
            draw_line(overlay, curve, c_rib, thickness=max(1.5, 4.5 * (1.0 - erosion)))

    # 2. Warm golden light reflections where the child fades into the light
    if 0.05 < child_dissolve < 0.96:
        c_env = math.sin(child_dissolve * math.pi)
        rng = np.random.default_rng(19)
        for m in range(16):
            ang = rng.uniform(0.0, 2.0 * math.pi)
            rad = rng.uniform(0.02, 0.24) * (0.4 + 0.9 * child_dissolve)
            rise = child_dissolve * rng.uniform(0.12, 0.48)
            mx = -0.14 + rad * math.cos(ang) + 0.08 * child_dissolve
            my = 0.68 + rng.uniform(-0.15, 0.35) + rise
            mz = 1.82 + rad * math.sin(ang) * 0.5
            sx, sy, zm = cam.project_point([mx, my, mz])
            if zm > 0.1:
                w_bar = int(round(8.0 + 18.0 * rng.random()))
                # Draw horizontal water-reflection light bar & soft golden mote
                p_a = np.array([[sx - w_bar, sy], [sx + w_bar, sy]], dtype=np.float32)
                draw_line(overlay, p_a, (255, 224, 158), thickness=1.6)
                cv2.circle(overlay, (int(round(sx)), int(round(sy))), 2, (255, 238, 196), -1, cv2.LINE_AA)

    alpha = float(clamp(env * 0.62, 0.0, 0.75))
    canvas[:] = np.clip(canvas.astype(np.float32) * (1.0 - alpha) + overlay.astype(np.float32) * alpha, 0, 255).astype(np.uint8)
