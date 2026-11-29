"""
interior.py — The warm, intimate childhood room behind the wooden door
for THE DOOR AT THE END OF THE OCEAN.

Includes:
  - Honey-oak wooden floor with perspective plank seams
  - Sunlit ochre-cream walls with baseboard and subtle patina
  - Window overlooking a familiar green hillside and warm sky
  - Gently swaying sheer curtains & volumetric golden sunbeams
  - Small wooden table, two wooden chairs, paper sheets, and childhood objects
  - Portal clipping through the open doorway at Z = 0
"""
import math
import numpy as np
import cv2
from core import W, H, clamp, smooth, wind_gust, col8, fill_poly, draw_line, bezier_curve
from door import get_portal_quad_3d, get_door_leaf_quad_3d
from figures import draw_child_at_table

# Room 3D bounds (visible through the portal at Z = 0, extending from Z = 0 to Z = 3.2)
ROOM_X0, ROOM_X1 = -1.45, 1.45
ROOM_Y0, ROOM_Y1 = 0.0, 2.55
ROOM_Z0, ROOM_Z1 = 0.0, 3.25


def compute_portal_mask(cam, open_angle):
    """
    Computes the 2D screen mask (uint8 HxW) of the open doorway aperture through which
    the interior room is visible (the portal quad minus the closed portion of the door leaf).
    """
    mask = np.zeros((H, W), dtype=np.uint8)
    if open_angle <= 0.015:
        return mask, None

    portal_3d = get_portal_quad_3d()
    xy_p, z_p = cam.project(portal_3d)
    if z_p.min() <= 0.05:
        return mask, None

    fill_poly(mask, xy_p, 255)

    # Subtract the area still covered by the swinging door leaf if it partially occludes the portal
    front_3d, _ = get_door_leaf_quad_3d(open_angle)
    xy_leaf, z_leaf = cam.project(front_3d)
    # If the door leaf swings inward (+Z), the room is behind/beside it; when open_angle < 1.1 rad,
    # the leaf occludes the left portion of the portal from cameras at Z < 0.
    if cam.eye[2] < 0.0 and open_angle < 1.22:
        fill_poly(mask, xy_leaf, 0)

    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return mask, None
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return mask, bbox


def render_interior_room(
    room_canvas,
    cam,
    t,
    child_pose,
    light_intensity=1.0,
    floor_ripple_amt=0.0,
    curtain_dissolve_amt=0.0,
    table_fracture_amt=0.0,
    child_dissolve_amt=0.0,
):
    """
    Draws the complete 3D interior room into `room_canvas` (uint8 HxWx3).
    Each architectural layer supports independent artistic dissolution parameters for Shot 07.
    """
    li = float(clamp(light_intensity, 0.0, 1.2))
    gust = wind_gust(t)

    def warm_c(r, g, b, boost=1.0):
        scale = li * boost
        return col8((min(1.0, r * scale), min(1.0, g * scale), min(1.0, b * scale)))

    # 1. Room Walls & Ceiling (3D perspective quads)
    x0, x1 = ROOM_X0, ROOM_X1
    y0, y1 = ROOM_Y0, ROOM_Y1
    z0, z1 = ROOM_Z0, ROOM_Z1

    p_bl_f, p_br_f = [x0, y0, z0], [x1, y0, z0]
    p_tl_f, p_tr_f = [x0, y1, z0], [x1, y1, z0]
    p_bl_b, p_br_b = [x0, y0, z1], [x1, y0, z1]
    p_tl_b, p_tr_b = [x0, y1, z1], [x1, y1, z1]

    # Back wall
    xy_back, zb = cam.project(np.array([p_tl_b, p_tr_b, p_br_b, p_bl_b], float))
    if zb.min() > 0.08:
        fill_poly(room_canvas, xy_back, warm_c(0.86, 0.72, 0.54))

    # Left wall (contains the sunlit window)
    xy_left, zl = cam.project(np.array([p_tl_f, p_tl_b, p_bl_b, p_bl_f], float))
    if zl.min() > 0.08:
        fill_poly(room_canvas, xy_left, warm_c(0.80, 0.66, 0.48))

    # Right wall
    xy_right, zr = cam.project(np.array([p_tr_b, p_tr_f, p_br_f, p_br_b], float))
    if zr.min() > 0.08:
        fill_poly(room_canvas, xy_right, warm_c(0.76, 0.62, 0.45))

    # Ceiling
    xy_ceil, zc = cam.project(np.array([p_tl_f, p_tr_f, p_tr_b, p_tl_b], float))
    if zc.min() > 0.08:
        fill_poly(room_canvas, xy_ceil, warm_c(0.72, 0.58, 0.42))

    # 2. Wooden Floorboards with Perspective Plank Seams & Sunlit Patch
    if floor_ripple_amt < 0.98:
        floor_alpha = 1.0 - smooth(floor_ripple_amt)
        xy_fl, zf = cam.project(np.array([p_bl_b, p_br_b, p_br_f, p_bl_f], float))
        if zf.min() > 0.08:
            fl_layer = room_canvas.copy()
            fill_poly(fl_layer, xy_fl, warm_c(0.56, 0.39, 0.24))

            # Sunlit golden floor patch cast from the left window onto the floorboards
            sun_patch = np.array([
                [-0.95, 0.002, 1.05],
                [0.48, 0.002, 1.25],
                [0.62, 0.002, 2.35],
                [-0.95, 0.002, 2.20],
            ], dtype=np.float64)
            xy_sp, _ = cam.project(sun_patch)
            fill_poly(fl_layer, xy_sp, warm_c(0.92, 0.73, 0.44))

            # Longitudinal & cross floorboard plank seams (wavy when floor_ripple_amt > 0)
            seam_col = warm_c(0.38, 0.25, 0.15)
            ripple_hi = warm_c(0.88, 0.78, 0.58)
            for px in np.linspace(x0 + 0.18, x1 - 0.18, 11):
                zs_line = np.linspace(z0 + 0.1, z1, 14)
                wave_dx = 0.045 * floor_ripple_amt * np.sin(zs_line * 10.0 - t * 4.5 + px * 4.0)
                pts_plank = np.stack([px + wave_dx, np.zeros_like(zs_line) + 0.003, zs_line], axis=1)
                xy_pl, zpl = cam.project(pts_plank)
                if zpl.min() > 0.08:
                    draw_line(fl_layer, xy_pl, seam_col, thickness=1.1)
                    if floor_ripple_amt > 0.12:
                        draw_line(fl_layer, xy_pl + np.array([1.5, 0.0], np.float32), ripple_hi, thickness=1.0)

            room_canvas[:] = np.clip(
                room_canvas.astype(np.float32) * (1.0 - floor_alpha) + fl_layer.astype(np.float32) * floor_alpha,
                0, 255
            ).astype(np.uint8)

    # Wooden baseboard along back and side walls
    base_h = 0.11
    for w_pts in (
        [[x0, base_h, z1], [x1, base_h, z1], [x1, 0, z1], [x0, 0, z1]],
        [[x0, base_h, z0], [x0, base_h, z1], [x0, 0, z1], [x0, 0, z0]],
        [[x1, base_h, z1], [x1, base_h, z0], [x1, 0, z0], [x1, 0, z1]],
    ):
        xy_bb, zbb = cam.project(np.array(w_pts, float))
        if zbb.min() > 0.08:
            fill_poly(room_canvas, xy_bb, warm_c(0.45, 0.30, 0.18))

    # 3. Familiar Window Landscape & Gently Swaying Curtains
    # Place window on left-back area so it is clearly visible through the doorway in Shots 05, 06, 07
    win_x0, win_x1 = -0.88, -0.22
    win_y0, win_y1 = 0.96, 1.88
    win_z = z1 - 0.02
    win_quad = np.array([
        [win_x0, win_y1, win_z],
        [win_x1, win_y1, win_z],
        [win_x1, win_y0, win_z],
        [win_x0, win_y0, win_z],
    ], dtype=np.float64)
    xy_win, zw = cam.project(win_quad)
    if zw.min() > 0.08 and curtain_dissolve_amt < 0.96:
        # Warm summer sky outside window
        fill_poly(room_canvas, xy_win, warm_c(0.98, 0.91, 0.74, boost=1.1))
        # Familiar sunlit green hillside silhouette in lower third of window
        hill_y = win_y0 + 0.32 * (win_y1 - win_y0)
        hill_quad = np.array([
            [win_x0, hill_y + 0.06, win_z],
            [0.5 * (win_x0 + win_x1), hill_y + 0.11, win_z],
            [win_x1, hill_y + 0.02, win_z],
            [win_x1, win_y0, win_z],
            [win_x0, win_y0, win_z],
        ], dtype=np.float64)
        xy_hill, _ = cam.project(hill_quad)
        fill_poly(room_canvas, xy_hill, warm_c(0.58, 0.72, 0.46))

        # Window wooden mullions (cross bars) & frame
        frame_c = warm_c(0.48, 0.33, 0.21)
        draw_line(room_canvas, xy_win, frame_c, thickness=2.2, closed=True)
        mid_v, _ = cam.project(np.array([[0.5 * (win_x0 + win_x1), win_y1, win_z], [0.5 * (win_x0 + win_x1), win_y0, win_z]]))
        mid_h, _ = cam.project(np.array([[win_x0, 0.5 * (win_y0 + win_y1), win_z], [win_x1, 0.5 * (win_y0 + win_y1), win_z]]))
        draw_line(room_canvas, mid_v, frame_c, thickness=1.6)
        draw_line(room_canvas, mid_h, frame_c, thickness=1.6)

        # Gently moving sheer curtains on left & right of window
        sway = (0.045 * gust + 0.18 * curtain_dissolve_amt) * math.sin(t * 2.2)
        for side_x, dir_s in ((win_x0, 1.0), (win_x1, -1.0)):
            c_pts = np.array([
                [side_x - 0.04 * dir_s, win_y1 + 0.03, win_z - 0.02],
                [side_x + 0.13 * dir_s, win_y1 + 0.03, win_z - 0.02],
                [side_x + (0.11 * dir_s + sway), win_y0 + 0.35, win_z - 0.04],
                [side_x + (0.16 * dir_s + 1.5 * sway), win_y0 - 0.08, win_z - 0.05],
                [side_x - 0.03 * dir_s + 0.5 * sway, win_y0 - 0.08, win_z - 0.03],
            ], dtype=np.float64)
            xy_curt, _ = cam.project(c_pts)
            fill_poly(room_canvas, xy_curt, warm_c(0.96, 0.89, 0.76, boost=1.05))

    # 4. Subtle Childhood Wall Details (Framed Sea Drawing & Small Bookshelf)
    if curtain_dissolve_amt < 0.85:
        # Framed childhood drawing of the ocean & a paper boat on the right side of the back wall
        pic_quad = np.array([
            [0.24, 1.62, z1 - 0.01],
            [0.58, 1.62, z1 - 0.01],
            [0.58, 1.34, z1 - 0.01],
            [0.24, 1.34, z1 - 0.01],
        ], dtype=np.float64)
        xy_pic, zp = cam.project(pic_quad)
        if zp.min() > 0.08:
            fill_poly(room_canvas, xy_pic, warm_c(0.92, 0.87, 0.76))
            draw_line(room_canvas, xy_pic, warm_c(0.42, 0.28, 0.18), thickness=1.8, closed=True)
            # Sea band inside drawing
            sea_quad = np.array([
                [0.26, 1.46, z1 - 0.012],
                [0.56, 1.46, z1 - 0.012],
                [0.56, 1.36, z1 - 0.012],
                [0.26, 1.36, z1 - 0.012],
            ], dtype=np.float64)
            xy_sea, _ = cam.project(sea_quad)
            fill_poly(room_canvas, xy_sea, warm_c(0.42, 0.58, 0.68))

        # Small wooden wall shelf with childhood books
        shelf_pts = np.array([
            [0.22, 1.12, z1 - 0.01],
            [0.64, 1.12, z1 - 0.01],
            [0.64, 1.08, z1 - 0.14],
            [0.22, 1.08, z1 - 0.14],
        ], dtype=np.float64)
        xy_sh, zsh = cam.project(shelf_pts)
        if zsh.min() > 0.08:
            fill_poly(room_canvas, xy_sh, warm_c(0.46, 0.31, 0.19))
            # Three small colorful books leaning on the shelf
            for bx0, bx1, bh, bcol in (
                (0.26, 0.30, 0.16, (0.68, 0.32, 0.26)),
                (0.31, 0.35, 0.18, (0.32, 0.48, 0.56)),
                (0.36, 0.40, 0.15, (0.72, 0.62, 0.34)),
            ):
                bk = np.array([
                    [bx0, 1.12 + bh, z1 - 0.06],
                    [bx1, 1.12 + bh, z1 - 0.06],
                    [bx1, 1.12, z1 - 0.06],
                    [bx0, 1.12, z1 - 0.06],
                ], dtype=np.float64)
                xy_bk, _ = cam.project(bk)
                fill_poly(room_canvas, xy_bk, warm_c(*bcol))

    # 5. Two Wooden Chairs & Small Wooden Table (supports horizontal water-reflection fracture in Shot 07)
    if table_fracture_amt < 0.98:
        furn_layer = room_canvas.copy() if table_fracture_amt > 0.02 else room_canvas
        _draw_chairs_and_table(furn_layer, cam, t, warm_c)
        if table_fracture_amt > 0.02:
            # Fracture horizontally along water-wave reflection scanlines
            h_img, w_img = furn_layer.shape[:2]
            yy, xx = np.mgrid[0:h_img, 0:w_img].astype(np.float32)
            disp_x = (table_fracture_amt * 28.0) * np.sin(yy * 0.22 - t * 6.0)
            warped_furn = cv2.remap(furn_layer, np.clip(xx + disp_x, 0, w_img - 1), yy, interpolation=cv2.INTER_LINEAR)
            f_alpha = 1.0 - smooth(table_fracture_amt)
            room_canvas[:] = np.clip(
                room_canvas.astype(np.float32) * (1.0 - f_alpha) + warped_furn.astype(np.float32) * f_alpha,
                0, 255
            ).astype(np.uint8)

    # 6. Character B — The Child seated at the wooden table
    draw_child_at_table(room_canvas, cam, t, child_pose, dissolve_amt=child_dissolve_amt)

    # 7. Volumetric Golden Sunbeams Slanting from Window Across the Room
    if li > 0.08:
        beam_layer = np.zeros_like(room_canvas, dtype=np.float32)
        beam_poly = np.array([
            [win_x0, win_y1, win_z],
            [win_x1, win_y1, win_z],
            [0.55, 0.0, 1.25],
            [-0.45, 0.0, 1.35],
        ], dtype=np.float64)
        xy_bm, zbm = cam.project(beam_poly)
        if zbm.min() > 0.08:
            mask_bm = np.zeros((H, W), dtype=np.uint8)
            fill_poly(mask_bm, xy_bm, 255)
            mask_blur = cv2.GaussianBlur(mask_bm.astype(np.float32) / 255.0, (0, 0), 18.0)
            sun_tint = np.array([255.0, 218.0, 142.0], dtype=np.float32) * (0.22 * li)
            room_canvas[:] = np.clip(room_canvas.astype(np.float32) + mask_blur[..., None] * sun_tint[None, None, :], 0, 255).astype(np.uint8)


def _draw_chairs_and_table(canvas, cam, t, warm_c):
    """Draws the small wooden table, two wooden chairs, and unfolded paper sheets."""
    c_wood_top = warm_c(0.66, 0.46, 0.28)
    c_wood_side = warm_c(0.48, 0.32, 0.19)
    c_wood_dark = warm_c(0.35, 0.23, 0.14)

    def draw_leg(x, z, y0, y1, r=0.022):
        pts = np.array([
            [x - r, y1, z - r], [x + r, y1, z - r],
            [x + r * 0.8, y0, z - r], [x - r * 0.8, y0, z - r],
        ], dtype=np.float64)
        xy, zl = cam.project(pts)
        if zl.min() > 0.08:
            fill_poly(canvas, xy, c_wood_dark)

    # Chair 1 (Far chair where the child sits: z = 1.88, x = 0.06)
    cx1, cz1 = 0.06, 1.88
    for lx, lz in ((cx1 - 0.16, cz1 - 0.15), (cx1 + 0.16, cz1 - 0.15), (cx1 - 0.16, cz1 + 0.15), (cx1 + 0.16, cz1 + 0.15)):
        draw_leg(lx, lz, 0.0, 0.44, 0.018)
    back1 = np.array([
        [cx1 - 0.17, 0.88, cz1 + 0.15],
        [cx1 + 0.17, 0.88, cz1 + 0.15],
        [cx1 + 0.17, 0.44, cz1 + 0.15],
        [cx1 - 0.17, 0.44, cz1 + 0.15],
    ], dtype=np.float64)
    xy_b1, zb1 = cam.project(back1)
    if zb1.min() > 0.08:
        fill_poly(canvas, xy_b1, c_wood_side)

    # Chair 2 (Empty second chair on left side of table: x = -0.34, z = 1.56)
    cx2, cz2 = -0.34, 1.56
    for lx, lz in ((cx2 - 0.14, cz2 - 0.14), (cx2 + 0.14, cz2 - 0.14), (cx2 - 0.14, cz2 + 0.14), (cx2 + 0.14, cz2 + 0.14)):
        draw_leg(lx, lz, 0.0, 0.44, 0.018)
    seat2 = np.array([
        [cx2 - 0.15, 0.45, cz2 + 0.15],
        [cx2 + 0.15, 0.45, cz2 + 0.15],
        [cx2 + 0.15, 0.45, cz2 - 0.15],
        [cx2 - 0.15, 0.45, cz2 - 0.15],
    ], dtype=np.float64)
    xy_s2, zs2 = cam.project(seat2)
    if zs2.min() > 0.08:
        fill_poly(canvas, xy_s2, c_wood_top)
    back2 = np.array([
        [cx2 - 0.15, 0.86, cz2 + 0.14],
        [cx2 - 0.15, 0.86, cz2 - 0.14],
        [cx2 - 0.15, 0.45, cz2 - 0.14],
        [cx2 - 0.15, 0.45, cz2 + 0.14],
    ], dtype=np.float64)
    xy_b2, zb2 = cam.project(back2)
    if zb2.min() > 0.08:
        fill_poly(canvas, xy_b2, c_wood_side)

    # Small Wooden Table (x in [-0.24..0.38], z in [1.30..1.76], height y = 0.72)
    tx0, tx1 = -0.24, 0.38
    tz0, tz1 = 1.30, 1.76
    ty = 0.72
    for lx, lz in ((tx0 + 0.05, tz1 - 0.05), (tx1 - 0.05, tz1 - 0.05), (tx0 + 0.05, tz0 + 0.05), (tx1 - 0.05, tz0 + 0.05)):
        draw_leg(lx, lz, 0.0, ty - 0.03, 0.024)

    apron_f = np.array([[tx0, ty, tz0], [tx1, ty, tz0], [tx1, ty - 0.055, tz0], [tx0, ty - 0.055, tz0]], float)
    xy_ap, zap = cam.project(apron_f)
    if zap.min() > 0.08:
        fill_poly(canvas, xy_ap, c_wood_side)

    top_quad = np.array([[tx0, ty, tz1], [tx1, ty, tz1], [tx1, ty, tz0], [tx0, ty, tz0]], float)
    xy_top, ztop = cam.project(top_quad)
    if ztop.min() > 0.08:
        fill_poly(canvas, xy_top, c_wood_top)
        draw_line(canvas, xy_top, c_wood_dark, thickness=1.2, closed=True)

        paper_q = np.array([
            [-0.18, ty + 0.003, 1.58],
            [-0.03, ty + 0.003, 1.61],
            [-0.01, ty + 0.003, 1.43],
            [-0.16, ty + 0.003, 1.40],
        ], dtype=np.float64)
        xy_pap, _ = cam.project(paper_q)
        fill_poly(canvas, xy_pap, warm_c(0.95, 0.91, 0.84, boost=1.08))
