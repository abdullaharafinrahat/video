"""
door.py — Procedural wooden door construction, wood grain texture, recessed panels,
scratches, water contact meniscus, 3D thickness, and opening animation.
"""
import math
from functools import lru_cache
import numpy as np
import cv2
from core import W, H, fbm, clamp, smooth, col8, fill_poly, draw_line
from world import sky_key_colors

DOOR_W = 0.92
DOOR_H = 2.08
DOOR_THICK = 0.058
FRAME_W = 0.078
FRAME_THICK = 0.088


@lru_cache(maxsize=1)
def build_door_texture():
    """
    Synthesizes a high-resolution (768 x 384 x 3) procedural wooden door surface
    with organic wood grain, knots, 4 recessed panels with beveled moldings,
    weathered scratches, and bottom water-wicking stain.
    Returns float32 RGB in [0..1].
    """
    th, tw = 768, 384
    y, x = np.mgrid[0:th, 0:tw].astype(np.float32)
    u = x / (tw - 1.0)  # 0 (hinge left) .. 1 (handle right)
    v = y / (th - 1.0)  # 0 (top) .. 1 (bottom touching ocean)

    # 1. Organic vertical wood grain (stretched fBm + growth ring waves)
    n1 = cv2.resize(fbm(512, 8, 5, seed=101), (tw, th // 4), interpolation=cv2.INTER_LINEAR)
    n1 = cv2.resize(n1, (tw, th), interpolation=cv2.INTER_LINEAR)
    n2 = cv2.resize(fbm(512, 32, 4, seed=103), (tw, th), interpolation=cv2.INTER_LINEAR)

    ring_phase = u * 42.0 + n1 * 9.5 + 0.35 * np.sin(v * 14.0)
    grain = 0.55 * (0.5 + 0.5 * np.sin(ring_phase)) + 0.45 * n2

    # Subtle wood knots
    knots = [
        (0.18, 0.32, 0.035, 0.065),
        (0.76, 0.64, 0.030, 0.055),
        (0.34, 0.81, 0.025, 0.048),
    ]
    for ku, kv, rx, ry in knots:
        dk = np.sqrt(((u - ku) / rx) ** 2 + ((v - kv) / ry) ** 2)
        knot_mask = np.exp(-dk * dk * 1.8)
        grain = grain * (1.0 - 0.55 * knot_mask) + 0.12 * np.sin(dk * 12.0) * knot_mask

    # Base aged walnut/cedar wood colors
    c_dark = np.array([0.19, 0.135, 0.10], dtype=np.float32)
    c_light = np.array([0.36, 0.255, 0.185], dtype=np.float32)
    wood = c_dark[None, None, :] * (1.0 - grain[..., None]) + c_light[None, None, :] * grain[..., None]

    # Vertical plank stile seams
    for seam_u in (0.14, 0.50, 0.86):
        d_seam = np.exp(-((u - seam_u) / 0.004) ** 2)
        wood *= (1.0 - 0.32 * d_seam[..., None])

    # 2. Four traditional recessed panels (2 upper, 2 lower) with 3D beveled moldings
    panels = [
        (0.16, 0.46, 0.08, 0.44),  # top-left panel
        (0.54, 0.84, 0.08, 0.44),  # top-right panel
        (0.16, 0.46, 0.54, 0.88),  # bottom-left panel
        (0.54, 0.84, 0.54, 0.88),  # bottom-right panel
    ]
    bevel_w, bevel_h = 0.024, 0.014
    for u0, u1, v0, v1 in panels:
        inside = (u >= u0) & (u <= u1) & (v >= v0) & (v <= v1)
        inner = (u >= u0 + bevel_w) & (u <= u1 - bevel_w) & (v >= v0 + bevel_h) & (v <= v1 - bevel_h)
        bevel = inside & (~inner)

        # Slightly darker recessed field
        wood[inner] *= 0.88

        # Top & left bevels in shadow; bottom & right bevels catch sky light
        top_b = bevel & ((v - v0) / bevel_h < np.minimum((u - u0) / bevel_w, (u1 - u) / bevel_w))
        bot_b = bevel & ((v1 - v) / bevel_h < np.minimum((u - u0) / bevel_w, (u1 - u) / bevel_w))
        left_b = bevel & (~top_b) & (~bot_b) & (u < 0.5 * (u0 + u1))
        right_b = bevel & (~top_b) & (~bot_b) & (u >= 0.5 * (u0 + u1))

        wood[top_b] *= 0.56
        wood[left_b] *= 0.72
        wood[bot_b] *= 1.24
        wood[right_b] *= 1.12

    # 3. Subtle weathered scratches near the handle and lower panel
    rng = np.random.default_rng(77)
    scratch_layer = np.zeros((th, tw), dtype=np.float32)
    for _ in range(18):
        su = rng.uniform(0.12, 0.92)
        sv = rng.uniform(0.35, 0.92)
        ang = rng.uniform(-0.45, 0.45)
        length = rng.uniform(8.0, 26.0)
        p0 = (int(su * tw), int(sv * th))
        p1 = (int(su * tw + math.cos(ang) * length), int(sv * th + math.sin(ang) * length))
        cv2.line(scratch_layer, p0, p1, 1.0, 1, cv2.LINE_AA)
    wood = wood * (1.0 - 0.14 * scratch_layer[..., None]) + np.array([0.46, 0.36, 0.27], np.float32) * (0.18 * scratch_layer[..., None])

    # 4. Believable water contact: dark capillary wetness along bottom 7% of the door
    wet_band = smooth(clamp((v - 0.90 + 0.015 * np.sin(u * 25.0)) / 0.08, 0.0, 1.0))
    wood *= (1.0 - 0.52 * wet_band[..., None])

    return np.clip(wood, 0.0, 1.0)


def get_portal_quad_3d():
    """Returns the 4 inner corners of the doorway portal at Z=0: TL, TR, BR, BL."""
    hw = DOOR_W * 0.5
    return np.array([
        [-hw, DOOR_H, 0.0],
        [hw, DOOR_H, 0.0],
        [hw, 0.0, 0.0],
        [-hw, 0.0, 0.0],
    ], dtype=np.float64)


def get_door_leaf_quad_3d(open_angle=0.0):
    """
    Returns the 4 front corners (TL, TR, BR, BL) and 4 back corners of the hinged door leaf.
    Hinge is at x = -DOOR_W/2, z = 0. Opens inward (+Z) as open_angle increases.
    """
    hx = -DOOR_W * 0.5
    ca, sa = math.cos(open_angle), math.sin(open_angle)
    # Vector along door width from hinge
    vx, vz = DOOR_W * ca, DOOR_W * sa
    # Vector along door thickness normal (pointing toward +Z when closed)
    nx, nz = -DOOR_THICK * sa, DOOR_THICK * ca

    front = np.array([
        [hx, DOOR_H, 0.0],
        [hx + vx, DOOR_H, vz],
        [hx + vx, 0.0, vz],
        [hx, 0.0, 0.0],
    ], dtype=np.float64)
    back = front + np.array([nx, 0.0, nz], dtype=np.float64)
    return front, back


def handle_world_pos(open_angle=0.0):
    """Returns 3D world position of the door lever handle grip."""
    hx = -DOOR_W * 0.5
    ca, sa = math.cos(open_angle), math.sin(open_angle)
    r_handle = DOOR_W * 0.85
    # Slightly in front of the door surface (-Z side when closed)
    x = hx + r_handle * ca + 0.045 * sa
    z = r_handle * sa - 0.045 * ca
    return np.array([x, 0.98, z], dtype=np.float64)


def draw_door(canvas, cam, t, open_angle=0.0, handle_turn=0.0, room_glow=0.0):
    """
    Renders the complete 3D wooden doorframe, rotating door leaf with warped wood-grain
    texture, dimensional side thickness, metal handle, and water contact onto `canvas`.
    """
    pal = sky_key_colors(t)
    dist = float(np.linalg.norm(cam.eye - np.array([0.0, 1.0, 0.0])))
    fog_amt = float(1.0 - math.exp(-0.022 * max(dist - 1.5, 0.0)))
    hz_rgb = pal["horizon"]

    def apply_fog(rgb01):
        c = np.asarray(rgb01, dtype=np.float32)
        return c * (1.0 - fog_amt) + hz_rgb * fog_amt

    # 1. Outer wooden doorframe (left post, right post, top lintel) with 3D depth
    hw = DOOR_W * 0.5
    fw = FRAME_W
    ft = FRAME_THICK * 0.5

    frame_front_col = col8(apply_fog(np.array([0.23, 0.165, 0.125]) * (0.85 + 0.25 * room_glow)))
    frame_side_col = col8(apply_fog(np.array([0.16, 0.115, 0.088]) + np.array([0.38, 0.25, 0.10]) * room_glow))
    frame_wet_col = col8(apply_fog(np.array([0.11, 0.08, 0.065])))

    def draw_box_faces(x0, x1, y0, y1, z0, z1, front_c, side_c):
        # Inner / side faces visible depending on camera eye X
        if cam.eye[0] > x0:
            pts_r = np.array([[x1, y1, z0], [x1, y1, z1], [x1, y0, z1], [x1, y0, z0]])
            xy, z = cam.project(pts_r)
            if z.min() > 0.08:
                fill_poly(canvas, xy, side_c)
        if cam.eye[0] < x1:
            pts_l = np.array([[x0, y1, z0], [x0, y1, z1], [x0, y0, z1], [x0, y0, z0]])
            xy, z = cam.project(pts_l)
            if z.min() > 0.08:
                fill_poly(canvas, xy, side_c)
        # Front face (z0)
        pts_f = np.array([[x0, y1, z0], [x1, y1, z0], [x1, y0, z0], [x0, y0, z0]])
        xy, z = cam.project(pts_f)
        if z.min() > 0.08:
            fill_poly(canvas, xy, front_c)

    # Left post, right post, top lintel
    draw_box_faces(-hw - fw, -hw, 0.0, DOOR_H + fw, -ft, ft, frame_front_col, frame_side_col)
    draw_box_faces(hw, hw + fw, 0.0, DOOR_H + fw, -ft, ft, frame_front_col, frame_side_col)
    draw_box_faces(-hw - fw, hw + fw, DOOR_H, DOOR_H + fw, -ft, ft, frame_front_col, frame_side_col)

    # Wet base darkening on frame posts
    for x0, x1 in ((-hw - fw, -hw), (hw, hw + fw)):
        pts_w = np.array([[x0, 0.13, -ft - 0.002], [x1, 0.13, -ft - 0.002], [x1, 0.0, -ft - 0.002], [x0, 0.0, -ft - 0.002]])
        xy, z = cam.project(pts_w)
        if z.min() > 0.08:
            fill_poly(canvas, xy, frame_wet_col)

    # 2. Door Leaf with perspective-warped wood grain texture & 3D thickness
    front_3d, back_3d = get_door_leaf_quad_3d(open_angle)
    xy_front, z_front = cam.project(front_3d)
    xy_back, z_back = cam.project(back_3d)

    if z_front.min() <= 0.08:
        return

    # 2a. Side thickness edge of the door leaf (handle edge: index 1, 2)
    edge_col = col8(apply_fog(np.array([0.28, 0.19, 0.13]) + np.array([0.42, 0.28, 0.12]) * room_glow))
    edge_quad = np.array([xy_front[1], xy_back[1], xy_back[2], xy_front[2]], dtype=np.float32)
    fill_poly(canvas, edge_quad, edge_col)

    # Top thickness edge if camera is above door
    if cam.eye[1] > DOOR_H:
        top_quad = np.array([xy_front[0], xy_front[1], xy_back[1], xy_back[0]], dtype=np.float32)
        fill_poly(canvas, top_quad, edge_col)

    # 2b. Perspective warp the procedural wood grain texture onto the door leaf quad
    tex = build_door_texture()
    th, tw = tex.shape[:2]

    # Modulate texture brightness by angle to sun & warm interior rim glow
    angle_shade = 0.94 - 0.18 * math.sin(open_angle * 0.85)
    lit_tex = tex * angle_shade
    if room_glow > 0.01:
        # Warm rim glow along the right edge and panels when door opens
        u_grid = np.linspace(0.0, 1.0, tw, dtype=np.float32)[None, :, None]
        warm_edge = (u_grid ** 2.2) * room_glow * np.array([0.45, 0.28, 0.10], dtype=np.float32)
        lit_tex = lit_tex + warm_edge

    lit_tex = lit_tex * (1.0 - fog_amt) + hz_rgb[None, None, :] * fog_amt
    tex_u8 = np.clip(lit_tex * 255.0, 0, 255).astype(np.uint8)

    # Compute bounding box of projected door quad for fast ROI perspective warp
    x_min = max(0, int(np.floor(xy_front[:, 0].min())) - 2)
    y_min = max(0, int(np.floor(xy_front[:, 1].min())) - 2)
    x_max = min(W, int(np.ceil(xy_front[:, 0].max())) + 2)
    y_max = min(H, int(np.ceil(xy_front[:, 1].max())) + 2)

    if x_max - x_min >= 2 and y_max - y_min >= 2:
        roi_w, roi_h = x_max - x_min, y_max - y_min
        src_pts = np.array([[0, 0], [tw - 1, 0], [tw - 1, th - 1], [0, th - 1]], dtype=np.float32)
        dst_pts = xy_front - np.array([x_min, y_min], dtype=np.float32)
        M = cv2.getPerspectiveTransform(src_pts, dst_pts)
        warped_rgb = cv2.warpPerspective(tex_u8, M, (roi_w, roi_h), flags=cv2.INTER_LINEAR)

        mask_roi = np.zeros((roi_h, roi_w), dtype=np.uint8)
        fill_poly(mask_roi, dst_pts, 255)
        alpha = (mask_roi.astype(np.float32) / 255.0)[..., None]

        roi_dst = canvas[y_min:y_max, x_min:x_max].astype(np.float32)
        canvas[y_min:y_max, x_min:x_max] = np.clip(roi_dst * (1.0 - alpha) + warped_rgb * alpha, 0, 255).astype(np.uint8)

        # Crisp outline on door leaf edges
        outline_col = col8(apply_fog(np.array([0.12, 0.085, 0.065])))
        draw_line(canvas, xy_front, outline_col, thickness=1.2, closed=True)

    # 3. Metal Handle & Escutcheon Backplate (3D articulated on the door leaf)
    hx = -DOOR_W * 0.5
    ca, sa = math.cos(open_angle), math.sin(open_angle)
    u_h = DOOR_W * 0.86

    # Escutcheon backplate on door surface
    plate_pts = []
    for du, dy in ((-0.018, 0.085), (0.018, 0.085), (0.018, -0.095), (-0.018, -0.095)):
        uu = u_h + du
        plate_pts.append([hx + uu * ca + 0.004 * sa, 0.98 + dy, uu * sa - 0.004 * ca])
    xy_plate, zp = cam.project(np.array(plate_pts))
    if zp.min() > 0.08:
        brass_dark = col8(apply_fog(np.array([0.28, 0.23, 0.16])))
        brass_lit = col8(apply_fog(np.array([0.68, 0.56, 0.38]) + np.array([0.25, 0.18, 0.08]) * room_glow))
        fill_poly(canvas, xy_plate, brass_dark)

        # Lever spindle & handle bar (rotates downward by handle_turn)
        base_p = np.array([hx + u_h * ca + 0.038 * sa, 0.98, u_h * sa - 0.038 * ca])
        lever_len = 0.115
        ang_h = handle_turn * 0.52  # radians downward rotation
        tip_u = u_h - lever_len * math.cos(ang_h)
        tip_y = 0.98 - lever_len * math.sin(ang_h)
        tip_p = np.array([hx + tip_u * ca + 0.042 * sa, tip_y, tip_u * sa - 0.042 * ca])

        xy_h, _ = cam.project(np.array([base_p, tip_p]))
        ppm = cam.px_per_m(float(zp.mean()))
        draw_line(canvas, xy_h, brass_dark, thickness=max(2.0, 0.022 * ppm))
        draw_line(canvas, xy_h, brass_lit, thickness=max(1.2, 0.011 * ppm))

    # 4. Water meniscus highlight where the door frame meets the ocean (y = 0)
    water_line = np.array([[-hw - fw - 0.04, 0.005, -ft - 0.01], [hw + fw + 0.04, 0.005, -ft - 0.01]])
    xy_wl, zw = cam.project(water_line)
    if zw.min() > 0.1:
        meniscus_col = col8(pal["horizon"] * 0.88 + np.array([0.1, 0.1, 0.1]))
        draw_line(canvas, xy_wl, meniscus_col, thickness=1.4)
