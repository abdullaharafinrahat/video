"""
figures.py — Procedural articulated character rigs for Character A (The Man)
and Character B (The Child), plus the 3D origami paper boat.

Separated articulated components:
  - Head, Hair (wind-responsive locks), Neck, Torso
  - Upper arms, Forearms, Hands (with articulated fingers)
  - Upper legs, Lower legs, Feet
  - Coat (dynamic multi-panel wind simulation), Clothing details
  - Paper boat (held, folded on table, or floating on water)
"""
import math
import numpy as np
import cv2
from core import W, H, clamp, clampf, lerp, smooth, wind_gust, col8, fill_poly, draw_line, unit
from world import sky_key_colors


# ------------------------------------------------------------------ Character Palettes (Linear/Display 0..1)
# Character A — The Man
MAN_COAT = np.array([0.16, 0.17, 0.20], dtype=np.float32)       # charcoal-grey wool coat
MAN_COAT_DARK = np.array([0.10, 0.11, 0.13], dtype=np.float32)
MAN_COAT_HI = np.array([0.26, 0.27, 0.31], dtype=np.float32)
MAN_SHIRT = np.array([0.76, 0.73, 0.68], dtype=np.float32)      # muted warm off-white collar
MAN_TROUSER = np.array([0.24, 0.19, 0.15], dtype=np.float32)    # muted brown trousers
MAN_SHOE = np.array([0.09, 0.08, 0.075], dtype=np.float32)      # simple dark shoes
MAN_SKIN = np.array([0.84, 0.70, 0.60], dtype=np.float32)       # warm natural skin tone
MAN_SKIN_SHAD = np.array([0.64, 0.50, 0.42], dtype=np.float32)
MAN_HAIR = np.array([0.10, 0.085, 0.09], dtype=np.float32)      # messy dark hair

# Character B — The Child (shares visual identity with The Man)
CHILD_VEST = np.array([0.20, 0.21, 0.25], dtype=np.float32)     # charcoal cardigan/vest echoing coat
CHILD_SHIRT = np.array([0.68, 0.61, 0.52], dtype=np.float32)    # warm sunlit cream sleeves (controlled exposure)
CHILD_TROUSER = np.array([0.28, 0.22, 0.17], dtype=np.float32)  # muted brown trousers
CHILD_SKIN = np.array([0.75, 0.61, 0.51], dtype=np.float32)
CHILD_SKIN_SHAD = np.array([0.56, 0.43, 0.35], dtype=np.float32)
CHILD_HAIR = np.array([0.11, 0.09, 0.095], dtype=np.float32)


# ------------------------------------------------------------------ 3D Rotation & Geometry Helpers
def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def _hull_2d(pts_2d):
    if len(pts_2d) < 3:
        return pts_2d
    idx = cv2.convexHull(pts_2d.astype(np.float32), returnPoints=False)
    return pts_2d[idx.ravel()]


def _capsule_ring_pts(p0, p1, r0, r1, n_Sides=20, z_squash=1.0):
    """Generates smooth 3D surface points and outward normals for a tapered limb/torso segment."""
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    axis = p1 - p0
    L = np.linalg.norm(axis)
    if L < 1e-6:
        axis = np.array([0.0, 1.0, 0.0])
    else:
        axis = axis / L
    up = np.array([0.0, 0.0, 1.0]) if abs(axis[1]) > 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(axis, up)
    u /= max(np.linalg.norm(u), 1e-8)
    v = np.cross(axis, u)

    angs = np.linspace(0.0, 2.0 * math.pi, n_Sides, endpoint=False)
    ca, sa = np.cos(angs)[:, None], (np.sin(angs) * z_squash)[:, None]
    radial = ca * u[None, :] + sa * v[None, :]
    nrm_r = unit(ca * u[None, :] + (np.sin(angs) / max(z_squash, 0.2))[:, None] * v[None, :])

    pts0 = p0[None, :] + r0 * radial
    pts1 = p1[None, :] + r1 * radial
    cap0 = p0[None, :] - 0.28 * r0 * axis[None, :] + 0.72 * r0 * radial[::2]
    cap1 = p1[None, :] + 0.28 * r1 * axis[None, :] + 0.72 * r1 * radial[::2]
    pts = np.vstack([pts0, pts1, cap0, cap1])
    nrm = np.vstack([nrm_r, nrm_r, nrm_r[::2], nrm_r[::2]])
    return pts, nrm


def _fill_cel_limb(canvas, hull_2d, col_base, col_shd, col_rim, light_dx=1.0, rim_frac=0.14):
    """
    Renders a 2D projected hull with clean 2D feature-film cel shading:
    base tone, subtle shadow edge on the away-from-light side, and a thin
    crescent rim highlight along the lit edge (never a giant blob in the center).
    """
    if len(hull_2d) < 3:
        return
    ctr = hull_2d.mean(axis=0)
    # 1. Fill full silhouette with shadow/edge tone, then inset slightly for midtone
    fill_poly(canvas, hull_2d, col_shd)
    mid_poly = ctr[None, :] + (hull_2d - ctr[None, :]) * 0.94
    shift_x = np.array([light_dx * 1.5, -0.5], dtype=np.float32)
    mid_poly = mid_poly + shift_x[None, :]
    fill_poly(canvas, mid_poly, col_base)

    # 2. Thin crescent rim highlight on the lit edge
    if col_rim is not None:
        dx_pts = (hull_2d[:, 0] - ctr[0]) * (1.0 if light_dx >= 0 else -1.0)
        span = max(float(hull_2d[:, 0].max() - hull_2d[:, 0].min()), 1.0)
        if span > 6.0:
            lit_mask = dx_pts > (0.12 * span)
            if np.sum(lit_mask) >= 2:
                outer_arc = hull_2d[lit_mask]
                inner_arc = ctr[None, :] + (outer_arc - ctr[None, :]) * (1.0 - rim_frac)
                crescent = np.vstack([outer_arc, inner_arc[::-1]])
                fill_poly(canvas, crescent, col_rim)


class BodyPart:
    __slots__ = ("name", "pts", "nrm", "base_col", "group", "depth_bias")

    def __init__(self, name, pts, nrm, base_col, group="body", depth_bias=0.0):
        self.name = name
        self.pts = np.asarray(pts, dtype=np.float64)
        self.nrm = np.asarray(nrm, dtype=np.float64)
        self.base_col = np.asarray(base_col, dtype=np.float32)
        self.group = group
        self.depth_bias = float(depth_bias)

    @property
    def center(self):
        return self.pts.mean(axis=0)


# ------------------------------------------------------------------ 3D Origami Paper Boat
def draw_paper_boat_3d(canvas, cam, center_3d, yaw=0.0, pitch=0.0, roll=0.0, scale=0.14, warm_light=0.0, t=0.0):
    """
    Draws a crisp, dimensional 3D origami paper boat at `center_3d` with realistic
    paper facets (bow, stern, left/right gunwales, central peak sail) and crease lines.
    """
    c = np.asarray(center_3d, dtype=np.float64)
    R = rot_y(yaw) @ rot_x(pitch) @ rot_z(roll)
    s = float(scale)

    def tr(local_pts):
        p = np.asarray(local_pts, dtype=np.float64) * s
        return (p @ R.T) + c[None, :]

    bow = [0.0, 0.22, 0.56]
    stern = [0.0, 0.22, -0.56]
    keel_f = [0.0, 0.0, 0.36]
    keel_b = [0.0, 0.0, -0.36]
    gun_l_f = [-0.20, 0.18, 0.24]
    gun_l_b = [-0.20, 0.18, -0.24]
    gun_r_f = [0.20, 0.18, 0.24]
    gun_r_b = [0.20, 0.18, -0.24]
    sail_top = [0.0, 0.45, 0.0]
    sail_f = [0.0, 0.14, 0.20]
    sail_b = [0.0, 0.14, -0.20]
    sail_l = [-0.09, 0.13, 0.0]
    sail_r = [0.09, 0.13, 0.0]

    warm = np.array([1.0, 0.88, 0.68], dtype=np.float32) * warm_light
    p_lit = np.clip(np.array([0.97, 0.95, 0.91], np.float32) + warm * 0.22, 0.0, 1.0)
    p_mid = np.clip(np.array([0.86, 0.84, 0.81], np.float32) + warm * 0.16, 0.0, 1.0)
    p_shd = np.clip(np.array([0.72, 0.71, 0.70], np.float32) + warm * 0.10, 0.0, 1.0)
    p_line = col8(np.array([0.46, 0.44, 0.43], np.float32))

    facets = [
        ([bow, gun_l_f, gun_l_b, stern, keel_b, keel_f], p_mid),
        ([bow, gun_r_f, gun_r_b, stern, keel_b, keel_f], p_lit),
        ([gun_l_f, gun_r_f, gun_r_b, gun_l_b], p_shd),
        ([sail_top, sail_f, sail_l, sail_b], p_mid),
        ([sail_top, sail_f, sail_r, sail_b], p_lit),
    ]

    proj_facets = []
    for verts, col in facets:
        v3 = tr(verts)
        xy, z = cam.project(v3)
        if z.min() > 0.06:
            proj_facets.append((float(z.mean()), xy, col8(col)))

    proj_facets.sort(key=lambda item: -item[0])
    for _, xy, c8 in proj_facets:
        fill_poly(canvas, xy, c8)
        draw_line(canvas, xy, p_line, thickness=1.0, closed=True)


# ------------------------------------------------------------------ Character A: The Man Rig
class ManRig:
    def __init__(self, pose, t):
        self.pose = pose
        self.t = float(t)
        self.root = np.asarray(pose["root"], dtype=np.float64)
        self.yaw = float(pose.get("yaw", 0.0))
        self.walk_amp = float(pose.get("walk_amp", 0.0))
        self.phase = float(pose.get("phase", 0.0))
        self.lean = float(pose.get("lean", 0.04))
        self.kneel = float(pose.get("kneel", 0.0))
        self.head_yaw = float(pose.get("head_yaw", 0.0))
        self.head_pitch = float(pose.get("head_pitch", 0.0))
        self.reach_r = float(pose.get("reach_r", 0.0))
        self.reach_target = pose.get("reach_target", None)
        self.finger_curl_r = float(pose.get("finger_curl_r", 0.35))
        self.look_boat = float(pose.get("look_boat", 0.0))
        self.has_boat = bool(pose.get("has_boat", True))
        self.parts = []
        self._build()

    def _build(self):
        t = self.t
        A = self.walk_amp
        ph = self.phase
        gust = wind_gust(t)

        bob = 0.020 * A * abs(math.sin(ph))
        pelvis_y = 0.94 - 0.36 * self.kneel + bob
        pelvis = np.array([self.root[0], pelvis_y, self.root[1]], dtype=np.float64)
        self.pelvis = pelvis

        B_yaw = rot_y(self.yaw)
        self.B_yaw = B_yaw
        breath = 0.010 * math.sin(t * 1.65)
        torso_lean = self.lean + 0.04 * A + 0.40 * self.kneel + breath
        C_torso = B_yaw @ rot_y(0.045 * A * math.sin(ph)) @ rot_x(torso_lean)
        self.C_torso = C_torso

        chest = pelvis + C_torso @ np.array([0.0, 0.45, 0.0])
        neck_base = pelvis + C_torso @ np.array([0.0, 0.54, 0.0])
        self.chest = chest
        self.neck_base = neck_base

        # 1. Legs & Feet
        self.feet_world = {}
        for side, tag in ((-1.0, "L"), (1.0, "R")):
            p_leg = ph + (math.pi if side < 0 else 0.0)
            hip_ang = 0.40 * A * math.sin(p_leg) - 0.65 * self.kneel * (1.1 if side > 0 else 0.7)
            knee_ang = 0.05 + 0.65 * A * (max(0.0, math.cos(p_leg + 0.45)) ** 2) + 1.15 * self.kneel

            hip_p = pelvis + B_yaw @ np.array([side * 0.092, -0.02, 0.0])
            R_ul = B_yaw @ rot_x(-hip_ang)
            knee_p = hip_p + R_ul @ np.array([0.0, -0.44, 0.0])

            R_ll = B_yaw @ rot_x(-(hip_ang - knee_ang))
            ankle_p = knee_p + R_ll @ np.array([0.0, -0.43, 0.0])
            ankle_p[1] = max(0.045, ankle_p[1])
            toe_p = ankle_p + B_yaw @ np.array([side * 0.01, -0.035, 0.14])
            self.feet_world[tag] = ankle_p

            pts_u, nrm_u = _capsule_ring_pts(hip_p, knee_p, 0.068, 0.054)
            pts_l, nrm_l = _capsule_ring_pts(knee_p, ankle_p, 0.052, 0.040)
            pts_f, nrm_f = _capsule_ring_pts(ankle_p, toe_p, 0.042, 0.034)

            self.parts.append(BodyPart(f"upper_leg_{tag}", pts_u, nrm_u, MAN_TROUSER, "legs"))
            self.parts.append(BodyPart(f"lower_leg_{tag}", pts_l, nrm_l, MAN_TROUSER * 0.92, "legs"))
            self.parts.append(BodyPart(f"foot_{tag}", pts_f, nrm_f, MAN_SHOE, "feet"))

        # 2. Unified Sleek Torso & Coat Upper Body (flattened front-to-back with z_squash=0.62)
        p_waist = pelvis + C_torso @ np.array([0.0, -0.03, 0.0])
        p_shldr = pelvis + C_torso @ np.array([0.0, 0.51, 0.0])
        pts_tr, nrm_tr = _capsule_ring_pts(p_waist, p_shldr, 0.138, 0.168, n_Sides=22, z_squash=0.62)
        self.parts.append(BodyPart("torso", pts_tr, nrm_tr, MAN_COAT, "torso"))

        # Structured high coat collar
        collar_p0 = neck_base + C_torso @ np.array([0.0, -0.04, -0.01])
        collar_p1 = neck_base + C_torso @ np.array([0.0, 0.04, -0.015])
        pts_c, nrm_c = _capsule_ring_pts(collar_p0, collar_p1, 0.082, 0.088, n_Sides=16, z_squash=0.78)
        self.parts.append(BodyPart("collar", pts_c, nrm_c, MAN_COAT_DARK, "torso", depth_bias=-0.01))

        # 3. Dynamic Wind-Responsive Long Coat Skirt Panels
        self.coat_strips = []
        panel_angles = np.linspace(-0.78 * math.pi, 0.78 * math.pi, 6)
        wind_vec = np.array([0.13 * gust, 0.0, 0.09 * gust * math.sin(t * 2.1 + 0.5)], dtype=np.float64)
        for k in range(5):
            a0, a1 = panel_angles[k], panel_angles[k + 1]
            amid = 0.5 * (a0 + a1)
            flutter = 0.042 * gust * math.sin(3.2 * t - k * 0.85)
            stride_push = 0.052 * A * math.sin(ph + amid)
            strip_quads = []
            n_seg = 4
            for s_idx in range(n_seg + 1):
                u_s = s_idx / n_seg
                y_local = 0.02 - 0.56 * u_s
                rad_x = 0.142 + (0.062 + abs(flutter)) * (u_s ** 1.35)
                rad_z = 0.095 + (0.048 + abs(stride_push)) * (u_s ** 1.35)
                wind_off = wind_vec * (u_s ** 1.6) + (B_yaw @ np.array([flutter * u_s, 0.0, stride_push * u_s]))
                p_left = pelvis + C_torso @ np.array([-rad_x * math.sin(a0), y_local, -rad_z * math.cos(a0)]) + wind_off
                p_right = pelvis + C_torso @ np.array([-rad_x * math.sin(a1), y_local, -rad_z * math.cos(a1)]) + wind_off
                strip_quads.append((p_left, p_right))
            self.coat_strips.append((amid, strip_quads))

        # 4. Neck, Head & Wind-Blown Hair
        H_basis = C_torso @ rot_y(self.head_yaw) @ rot_x(self.head_pitch)
        self.H_basis = H_basis
        head_center = neck_base + H_basis @ np.array([0.0, 0.125, 0.01])
        self.head_center = head_center

        pts_nk, nrm_nk = _capsule_ring_pts(neck_base, head_center - H_basis @ np.array([0.0, 0.04, 0.0]), 0.044, 0.042, n_Sides=14)
        self.parts.append(BodyPart("neck", pts_nk, nrm_nk, MAN_SKIN_SHAD, "head"))

        jaw_p = head_center + H_basis @ np.array([0.0, -0.044, 0.020])
        crown_p = head_center + H_basis @ np.array([0.0, 0.056, -0.005])
        pts_hd, nrm_hd = _capsule_ring_pts(jaw_p, crown_p, 0.072, 0.084, n_Sides=20)
        self.parts.append(BodyPart("head", pts_hd, nrm_hd, MAN_SKIN, "head"))

        # 5. Arms, Forearms & Articulated Hands
        self.hands_info = {}
        for side, tag in ((-1.0, "L"), (1.0, "R")):
            sh_p = pelvis + C_torso @ np.array([side * 0.172, 0.46, 0.0])
            if tag == "L":
                # Left arm holds the paper boat slightly out to his left-front side so it's visible and natural
                arm_pitch = -0.22 - 0.36 * self.look_boat + 0.14 * A * math.sin(ph)
                arm_yaw = -0.22 + 0.25 * self.look_boat
                elb_bend = -0.72 - 0.38 * self.look_boat
                R_ua = C_torso @ rot_y(arm_yaw) @ rot_x(arm_pitch)
                elb_p = sh_p + R_ua @ np.array([-0.04, -0.27, 0.02])
                R_fa = R_ua @ rot_x(elb_bend)
                wrist_p = elb_p + R_fa @ np.array([0.02 + 0.06 * self.look_boat, -0.24, 0.05])
                hand_dir = unit(R_fa @ np.array([0.1, -0.6, 0.8]))
            else:
                swing_pitch = -0.26 * A * math.sin(ph)
                reach_u = self.reach_r
                arm_pitch = lerp(swing_pitch, -1.06, reach_u)
                arm_yaw = lerp(0.06, -0.10, reach_u)
                elb_bend = lerp(-0.20 - 0.16 * A * max(0.0, math.sin(ph)), -0.28, reach_u)

                R_ua = C_torso @ rot_y(arm_yaw) @ rot_x(arm_pitch)
                elb_p = sh_p + R_ua @ np.array([0.02, -0.27, 0.0])
                R_fa = R_ua @ rot_x(elb_bend)
                wrist_fk = elb_p + R_fa @ np.array([-0.02, -0.25, 0.04])

                if self.reach_target is not None and reach_u > 0.01:
                    tgt = np.asarray(self.reach_target, dtype=np.float64)
                    wrist_p = lerp(wrist_fk, tgt, reach_u)
                    mid_sh_w = 0.5 * (sh_p + wrist_p)
                    elb_p = lerp(elb_p, mid_sh_w + C_torso @ np.array([0.06, -0.09, -0.05]), reach_u * 0.85)
                else:
                    wrist_p = wrist_fk
                hand_dir = unit(wrist_p - elb_p)

            pts_ua, nrm_ua = _capsule_ring_pts(sh_p, elb_p, 0.052, 0.044, n_Sides=16)
            pts_fa, nrm_fa = _capsule_ring_pts(elb_p, wrist_p, 0.043, 0.036, n_Sides=16)
            self.parts.append(BodyPart(f"upper_arm_{tag}", pts_ua, nrm_ua, MAN_COAT, "arms"))
            self.parts.append(BodyPart(f"forearm_{tag}", pts_fa, nrm_fa, MAN_COAT, "arms"))

            palm_end = wrist_p + hand_dir * 0.072
            pts_h, nrm_h = _capsule_ring_pts(wrist_p, palm_end, 0.030, 0.024, n_Sides=12)
            self.parts.append(BodyPart(f"hand_{tag}", pts_h, nrm_h, MAN_SKIN, "hands"))
            self.hands_info[tag] = (wrist_p, palm_end, hand_dir)


def draw_man(canvas, cam, rig: ManRig, t, room_glow=0.0):
    """
    Renders Character A (The Man) onto `canvas` with refined feature-film cel shading,
    crescent rim-lighting, coat tailoring details, wind-blown coat panels, articulated fingers,
    profile facial features, hair locks, and depth-sorted paper boat.
    """
    pal = sky_key_colors(t)
    dist = float(np.linalg.norm(cam.eye - rig.chest))
    ppm = cam.px_per_m(dist)
    fog_amt = float(1.0 - math.exp(-0.020 * max(dist - 1.2, 0.0)))
    hz_rgb = pal["horizon"]

    amb_col = pal["ambient"] * 0.78 + np.array([0.14, 0.14, 0.16], np.float32)
    sun_col = pal["sun"] * 0.48
    warm_col = np.array([1.00, 0.80, 0.46], dtype=np.float32) * room_glow * float(math.exp(-0.20 * max(dist - 0.4, 0.0)))

    def shade_col(base_rgb, factor=1.0, rim=0.0):
        c = base_rgb * (amb_col + sun_col * factor) + warm_col * (0.12 * factor + 0.55 * rim)
        c = c * (1.0 - fog_amt) + hz_rgb * fog_amt
        return col8(np.clip(c, 0.0, 1.0))

    # Determine screen-space light direction for crescent rim highlights
    # (Door warm light comes from X=0, Z=0; sun comes from +X, +Z)
    sx_chest, _, _ = cam.project_point(rig.chest)
    sx_door, _, _ = cam.project_point([0.0, 1.1, 0.0])
    light_dx = 1.0 if sx_door >= sx_chest else -1.0

    # 1. Sort all 3D body parts, coat panels, and paper boat back-to-front by true camera depth
    sortable = []
    for pr in rig.parts:
        xy, z = cam.project(pr.pts)
        if z.min() > 0.06:
            sortable.append((float(z.mean()) + pr.depth_bias, "part", pr, xy))

    for amid, strip_quads in rig.coat_strips:
        for s_idx in range(len(strip_quads) - 1):
            p00, p01 = strip_quads[s_idx]
            p10, p11 = strip_quads[s_idx + 1]
            q3d = np.array([p00, p01, p11, p10], dtype=np.float64)
            xy, z = cam.project(q3d)
            if z.min() > 0.06:
                sortable.append((float(z.mean()) - 0.005, "coat", (q3d, amid), xy))

    if rig.has_boat and "L" in rig.hands_info:
        wrist_l, palm_l, hdir_l = rig.hands_info["L"]
        boat_c = palm_l + rig.B_yaw @ np.array([-0.03, 0.015, 0.04])
        _, _, z_boat = cam.project_point(boat_c)
        if z_boat > 0.06:
            sortable.append((z_boat - 0.03, "boat", boat_c, None))

    sortable.sort(key=lambda item: -item[0])

    for depth_val, kind, obj, xy in sortable:
        if kind == "boat":
            draw_paper_boat_3d(
                canvas,
                cam,
                obj,
                yaw=rig.yaw + 0.32,
                pitch=0.06 * math.sin(t * 1.5),
                roll=-0.08,
                scale=0.145,
                warm_light=room_glow,
                t=t,
            )
        elif kind == "coat":
            q3d, amid = obj
            f_lit = 0.88 + 0.16 * math.cos(amid)
            c_panel = shade_col(MAN_COAT, factor=f_lit, rim=0.12 * room_glow)
            fill_poly(canvas, xy, c_panel)
            draw_line(canvas, xy, shade_col(MAN_COAT_DARK, 0.72), thickness=max(1.0, 0.0035 * ppm), closed=True)
        else:
            pr = obj
            hull = _hull_2d(xy)
            if len(hull) < 3:
                continue
            c_shd = shade_col(pr.base_col, factor=0.72, rim=0.0)
            c_mid = shade_col(pr.base_col, factor=0.98, rim=0.10 * room_glow)
            c_rim = shade_col(pr.base_col * 1.25, factor=1.22, rim=0.75 * room_glow)

            _fill_cel_limb(canvas, hull, c_mid, c_shd, c_rim, light_dx=light_dx, rim_frac=0.13)

            if pr.name == "torso":
                _draw_coat_seams(canvas, cam, rig, shade_col, ppm)
            elif pr.name == "head":
                _draw_man_head_and_hair(canvas, cam, rig, shade_col, ppm, t, room_glow)
            elif pr.name == "hand_L":
                _draw_single_hand_fingers(canvas, cam, rig, "L", shade_col, ppm)
            elif pr.name == "hand_R":
                _draw_single_hand_fingers(canvas, cam, rig, "R", shade_col, ppm)


def _draw_coat_seams(canvas, cam, rig: ManRig, shade_col, ppm):
    """Draws subtle tailoring seams (back center seam, shoulder yoke, lapels) on the charcoal coat."""
    if ppm < 40:
        return
    Ct = rig.C_torso
    pel = rig.pelvis
    seam_col = shade_col(MAN_COAT_DARK, 0.65)
    view_dir = unit(cam.eye - rig.chest)
    back_dir = Ct @ np.array([0.0, 0.0, -1.0])
    front_dir = Ct @ np.array([0.0, 0.0, 1.0])

    # Back center seam & shoulder yoke when seen from behind
    if float(np.dot(back_dir, view_dir)) > 0.15:
        seam_pts = np.array([
            pel + Ct @ np.array([0.0, 0.48, -0.105]),
            pel + Ct @ np.array([0.0, 0.24, -0.098]),
            pel + Ct @ np.array([0.0, -0.02, -0.092]),
        ])
        xy_s, zs = cam.project(seam_pts)
        if zs.min() > 0.06:
            draw_line(canvas, xy_s, seam_col, thickness=max(1.0, 0.004 * ppm))
        yoke_pts = np.array([
            pel + Ct @ np.array([-0.14, 0.40, -0.095]),
            pel + Ct @ np.array([0.0, 0.38, -0.105]),
            pel + Ct @ np.array([0.14, 0.40, -0.095]),
        ])
        xy_y, zy = cam.project(yoke_pts)
        if zy.min() > 0.06:
            draw_line(canvas, xy_y, seam_col, thickness=max(1.0, 0.004 * ppm))

    # Front lapels & shirt collar when seen from front/profile
    if float(np.dot(front_dir, view_dir)) > -0.15:
        for s in (-1.0, 1.0):
            lapel = np.array([
                pel + Ct @ np.array([s * 0.065, 0.52, 0.088]),
                pel + Ct @ np.array([s * 0.085, 0.38, 0.098]),
                pel + Ct @ np.array([s * 0.015, 0.24, 0.098]),
            ])
            xy_l, zl = cam.project(lapel)
            if zl.min() > 0.06:
                draw_line(canvas, xy_l, seam_col, thickness=max(1.0, 0.0045 * ppm))


def _draw_man_head_and_hair(canvas, cam, rig: ManRig, shade_col, ppm, t, room_glow):
    """Renders subtle facial details (nose, brow, eyes, lips, ear) and windswept dark hair locks."""
    hc = rig.head_center
    Hb = rig.H_basis
    view_dir = unit(cam.eye - hc)
    face_fwd = Hb @ np.array([0.0, 0.0, 1.0])
    face_right = Hb @ np.array([1.0, 0.0, 0.0])

    facing = float(np.dot(face_fwd, view_dir))
    side_dot = float(np.dot(face_right, view_dir))

    # Draw sculpted profile nose, lips, brow, and eye when side/front of face is visible
    if facing > -0.25 or abs(side_dot) > 0.35:
        n_bridge = hc + Hb @ np.array([0.0, 0.018, 0.076])
        n_tip = hc + Hb @ np.array([0.0, -0.010, 0.098])
        n_base = hc + Hb @ np.array([0.0, -0.022, 0.078])
        xy_n, zn = cam.project(np.array([n_bridge, n_tip, n_base]))
        if zn.min() > 0.06:
            fill_poly(canvas, xy_n, shade_col(MAN_SKIN, 1.12, rim=0.55 * room_glow))
            draw_line(canvas, xy_n, shade_col(MAN_SKIN_SHAD, 0.70), thickness=max(1.0, 0.0038 * ppm))

        eye_open = float(rig.pose.get("eye_open", 0.88))
        for s in (-1.0, 1.0):
            eye_nrm = Hb @ unit(np.array([s * 0.45, 0.0, 0.89]))
            if float(np.dot(eye_nrm, view_dir)) > 0.08:
                brow_p0 = hc + Hb @ np.array([s * 0.012, 0.032, 0.076])
                brow_p1 = hc + Hb @ np.array([s * 0.046, 0.027, 0.064])
                xy_b, _ = cam.project(np.array([brow_p0, brow_p1]))
                draw_line(canvas, xy_b, shade_col(MAN_HAIR, 0.9), thickness=max(1.2, 0.0055 * ppm))

                eye_p = hc + Hb @ np.array([s * 0.029, 0.012, 0.072])
                sx, sy, ze = cam.project_point(eye_p)
                if ze > 0.06:
                    r_eye = max(1, int(round(0.007 * ppm)))
                    r_h = max(1, int(round(r_eye * 0.58 * eye_open)))
                    # Sclera & upper lash line
                    cv2.ellipse(canvas, (int(round(sx)), int(round(sy))), (int(round(r_eye * 1.35)), r_h), 0, 0, 360, (232, 224, 214), -1, cv2.LINE_AA)
                    # Dark iris
                    cv2.ellipse(canvas, (int(round(sx + (1 if s > 0 else -1))), int(round(sy))), (r_eye, r_h), 0, 0, 360, (32, 24, 22), -1, cv2.LINE_AA)
                    if ppm > 120:
                        cv2.circle(canvas, (int(round(sx + 1)), int(round(sy - 1))), max(1, r_eye // 3), (250, 228, 185), -1, cv2.LINE_AA)

        # Subtle mouth & chin contour
        m_l = hc + Hb @ np.array([-0.018, -0.040, 0.072])
        m_c = hc + Hb @ np.array([0.0, -0.039, 0.080])
        m_r = hc + Hb @ np.array([0.018, -0.040, 0.072])
        xy_m, zm = cam.project(np.array([m_l, m_c, m_r]))
        if zm.min() > 0.06:
            draw_line(canvas, xy_m, shade_col(MAN_SKIN_SHAD, 0.60), thickness=max(1.0, 0.0032 * ppm))

    # Full cap of slightly messy dark hair + wind-responsive locks
    gust = wind_gust(t)
    c_hair = shade_col(MAN_HAIR, 0.95, rim=0.18 * room_glow)
    c_hair_hi = shade_col(MAN_HAIR * 1.35, 1.12, rim=0.45 * room_glow)

    # Solid upper & back hair volume so no skin gaps appear between hair locks in close-ups
    cap_nape = hc + Hb @ np.array([0.0, -0.032, -0.032])
    cap_mid = hc + Hb @ np.array([0.0, 0.025, -0.018])
    cap_top = hc + Hb @ np.array([0.0, 0.072, 0.005])
    pts_hc1, _ = _capsule_ring_pts(cap_nape, cap_mid, 0.078, 0.092, n_Sides=20)
    pts_hc2, _ = _capsule_ring_pts(cap_mid, cap_top, 0.092, 0.088, n_Sides=20)
    xy_hc, z_hc = cam.project(np.vstack([pts_hc1, pts_hc2]))
    if z_hc.min() > 0.06:
        fill_poly(canvas, _hull_2d(xy_hc), c_hair)

    hair_locks = [
        ([0.0, 0.078, -0.01], [0.01, 0.02, -0.092], [-0.01, -0.048, -0.086], 0.046),
        ([-0.042, 0.068, -0.02], [-0.078, 0.015, -0.065], [-0.072, -0.044, -0.055], 0.042),
        ([0.042, 0.068, -0.02], [0.078, 0.015, -0.065], [0.075, -0.044, -0.055], 0.042),
        ([-0.055, 0.058, 0.01], [-0.082, 0.012, 0.005], [-0.075, -0.032, 0.012], 0.034),
        ([0.055, 0.058, 0.01], [0.082, 0.012, 0.005], [0.078, -0.032, 0.012], 0.034),
        ([-0.025, 0.072, 0.045], [-0.038, 0.048, 0.085], [-0.022, 0.018, 0.092], 0.028),
        ([0.018, 0.074, 0.045], [0.032, 0.050, 0.086], [0.042, 0.020, 0.088], 0.026),
        ([0.0, 0.085, 0.01], [0.022, 0.095, -0.02], [0.045, 0.075, -0.055], 0.030),
    ]
    for idx, (p0, p1, p2, w_lock) in enumerate(hair_locks):
        wind_sway = np.array([0.016 * gust * math.sin(3.4 * t + idx), 0.004 * gust, -0.008 * gust], dtype=np.float64)
        w0 = hc + Hb @ np.asarray(p0, float)
        w1 = hc + Hb @ np.asarray(p1, float) + 0.5 * wind_sway
        w2 = hc + Hb @ np.asarray(p2, float) + wind_sway
        side_v = Hb @ np.array([w_lock, 0.0, 0.0])
        poly3d = np.array([w0 - side_v, w0 + side_v, w1 + 0.65 * side_v, w2, w1 - 0.65 * side_v])
        xy_lk, z_lk = cam.project(poly3d)
        if z_lk.min() > 0.06:
            fill_poly(canvas, xy_lk, c_hair if idx % 2 == 0 else c_hair_hi)


def _draw_single_hand_fingers(canvas, cam, rig: ManRig, tag: str, shade_col, ppm):
    if ppm < 70 or tag not in rig.hands_info:
        return
    c_skin = shade_col(MAN_SKIN, 1.05, rim=0.35)
    c_shad = shade_col(MAN_SKIN_SHAD, 0.80, rim=0.10)
    wrist_p, palm_p, hdir = rig.hands_info[tag]
    curl = rig.finger_curl_r if tag == "R" else 0.55
    side_vec = unit(np.cross(hdir, np.array([0.0, 1.0, 0.0])))
    down_vec = unit(np.cross(side_vec, hdir))
    for f_i, offset in enumerate((-0.018, -0.006, 0.006, 0.018)):
        knuckle = palm_p + side_vec * offset
        f_len = 0.042 if f_i in (1, 2) else 0.036
        mid_f = knuckle + hdir * (f_len * 0.55 * (1.0 - 0.45 * curl)) - down_vec * (f_len * 0.35 * curl)
        tip_f = mid_f + hdir * (f_len * 0.45 * (1.0 - 0.75 * curl)) - down_vec * (f_len * 0.55 * curl)
        xy_f, zf = cam.project(np.array([knuckle, mid_f, tip_f]))
        if zf.min() > 0.06:
            th = max(1.2, 0.009 * ppm)
            draw_line(canvas, xy_f, c_shad, thickness=th + 0.8)
            draw_line(canvas, xy_f, c_skin, thickness=th)


# ------------------------------------------------------------------ Character B: The Child Rig
def draw_child_at_table(canvas, cam, t, child_pose, dissolve_amt=0.0):
    """
    Renders Character B (The Child — younger version of the protagonist) seated at the
    wooden table inside the warm room, folding or placing a paper boat and looking up.
    Positioned at (x = 0.06, z = 1.82) so he is clearly framed through the open doorway.
    """
    if dissolve_amt >= 0.995:
        return

    seat = np.array([0.06, 0.46, 1.84], dtype=np.float64)
    yaw = float(child_pose.get("yaw", -2.95))          # facing toward doorway (-Z)
    head_yaw = float(child_pose.get("head_yaw", 0.0))
    head_pitch = float(child_pose.get("head_pitch", 0.32))
    fold_phase = float(child_pose.get("fold_phase", 0.0))
    place_boat = float(child_pose.get("place_boat", 0.0))

    B = rot_y(yaw)
    C_torso = B @ rot_x(0.10 - 0.06 * (1.0 - head_pitch))
    chest = seat + C_torso @ np.array([0.0, 0.34, 0.0])
    neck = seat + C_torso @ np.array([0.0, 0.41, 0.0])
    H_basis = C_torso @ rot_y(head_yaw) @ rot_x(head_pitch)
    head_c = neck + H_basis @ np.array([0.0, 0.105, 0.01])

    gold_mix = dissolve_amt ** 0.75
    gold_col = np.array([1.00, 0.88, 0.58], dtype=np.float32)

    def c_int(rgb01, lit=1.0):
        c = np.asarray(rgb01, dtype=np.float32) * lit
        c = c * (1.0 - gold_mix * 0.85) + gold_col * (gold_mix * 0.95)
        return col8(np.clip(c, 0.0, 1.0))

    parts = []
    for side in (-1.0, 1.0):
        hip_p = seat + B @ np.array([side * 0.075, 0.0, 0.0])
        knee_p = hip_p + B @ np.array([side * 0.02, -0.02, 0.26])
        foot_p = knee_p + np.array([0.0, -0.32, 0.02])
        p_u, _ = _capsule_ring_pts(hip_p, knee_p, 0.052, 0.042, n_Sides=14)
        p_l, _ = _capsule_ring_pts(knee_p, foot_p, 0.040, 0.032, n_Sides=14)
        parts.append((p_u, CHILD_TROUSER, 0.85))
        parts.append((p_l, CHILD_TROUSER, 0.78))

    p_t0 = seat + C_torso @ np.array([0.0, -0.02, 0.0])
    p_t1 = seat + C_torso @ np.array([0.0, 0.39, 0.0])
    pts_t, _ = _capsule_ring_pts(p_t0, p_t1, 0.112, 0.124, n_Sides=18, z_squash=0.68)
    parts.append((pts_t, CHILD_VEST, 1.02))

    table_top_y = 0.735
    boat_fold_pos = np.array([0.06, table_top_y, 1.56], dtype=np.float64)
    boat_placed_pos = np.array([0.04, table_top_y, 1.44], dtype=np.float64)
    boat_pos = lerp(boat_fold_pos, boat_placed_pos, place_boat)

    for side in (-1.0, 1.0):
        sh_p = seat + C_torso @ np.array([side * 0.132, 0.35, 0.0])
        elb_p = sh_p + B @ np.array([side * 0.05, -0.14, 0.12])
        fold_osc = 0.018 * math.sin(fold_phase * 5.0 + side) * (1.0 - place_boat)
        rest_off = np.array([-side * (0.05 + 0.05 * place_boat) + fold_osc, 0.01, 0.04 * place_boat])
        wrist_p = boat_fold_pos + rest_off
        p_ua, _ = _capsule_ring_pts(sh_p, elb_p, 0.040, 0.035, n_Sides=14)
        p_fa, _ = _capsule_ring_pts(elb_p, wrist_p, 0.034, 0.028, n_Sides=14)
        p_hd, _ = _capsule_ring_pts(wrist_p, wrist_p + np.array([side * 0.02, 0.0, -0.03]), 0.024, 0.019, n_Sides=12)
        parts.append((p_ua, CHILD_SHIRT, 1.06))
        parts.append((p_fa, CHILD_SKIN, 1.04))
        parts.append((p_hd, CHILD_SKIN, 1.10))

    p_nk, _ = _capsule_ring_pts(neck, head_c - H_basis @ np.array([0.0, 0.03, 0.0]), 0.035, 0.034, n_Sides=12)
    p_hd, _ = _capsule_ring_pts(
        head_c + H_basis @ np.array([0.0, -0.035, 0.015]),
        head_c + H_basis @ np.array([0.0, 0.048, -0.005]),
        0.065, 0.075, n_Sides=18
    )
    parts.append((p_nk, CHILD_SKIN_SHAD, 0.92))
    parts.append((p_hd, CHILD_SKIN, 1.08))

    target = canvas.copy() if dissolve_amt > 0.01 else canvas

    sortable = []
    for pts, col, lit in parts:
        xy, z = cam.project(pts)
        if z.min() > 0.08:
            sortable.append((float(z.mean()), xy, col, lit))
    sortable.sort(key=lambda it: -it[0])

    for _, xy, col, lit in sortable:
        hull = _hull_2d(xy)
        if len(hull) >= 3:
            _fill_cel_limb(
                target,
                hull,
                c_int(col, lit * 0.96),
                c_int(col, lit * 0.76),
                c_int(col, lit * 1.22),
                light_dx=-1.0,
                rim_frac=0.16,
            )

    # Child's eyes, brows, nose, mouth, and matching dark hair locks
    dist_c = float(np.linalg.norm(cam.eye - head_c))
    ppm_c = cam.px_per_m(dist_c)
    for s in (-1.0, 1.0):
        bp0 = head_c + H_basis @ np.array([s * 0.011, 0.025, 0.066])
        bp1 = head_c + H_basis @ np.array([s * 0.036, 0.022, 0.058])
        xy_cb, zcb = cam.project(np.array([bp0, bp1]))
        if zcb.min() > 0.08:
            draw_line(target, xy_cb, c_int(CHILD_HAIR, 0.9), thickness=max(1.0, 0.004 * ppm_c))
        ep = head_c + H_basis @ np.array([s * 0.024, 0.008, 0.066])
        sx, sy, ze = cam.project_point(ep)
        if ze > 0.08:
            re = max(1, int(round(0.0065 * ppm_c)))
            cv2.circle(target, (int(round(sx)), int(round(sy))), re + 1, (238, 228, 212), -1, cv2.LINE_AA)
            cv2.circle(target, (int(round(sx)), int(round(sy))), re, c_int(CHILD_HAIR, 0.8), -1, cv2.LINE_AA)
            if ppm_c > 90:
                cv2.circle(target, (int(round(sx - 1)), int(round(sy - 1))), max(1, re // 2), (255, 240, 200), -1, cv2.LINE_AA)
    # Subtle nose & mouth on child
    cn_p = np.array([head_c + H_basis @ np.array([0.0, 0.006, 0.072]), head_c + H_basis @ np.array([0.0, -0.010, 0.078])])
    cm_p = np.array([head_c + H_basis @ np.array([-0.013, -0.028, 0.066]), head_c + H_basis @ np.array([0.013, -0.028, 0.066])])
    xy_cn, zcn = cam.project(cn_p)
    xy_cm, zcm = cam.project(cm_p)
    if zcn.min() > 0.08:
        draw_line(target, xy_cn, c_int(CHILD_SKIN_SHAD, 0.85), thickness=max(1.0, 0.003 * ppm_c))
    if zcm.min() > 0.08:
        draw_line(target, xy_cm, c_int(CHILD_SKIN_SHAD, 0.80), thickness=max(1.0, 0.003 * ppm_c))

    cap_top = head_c + H_basis @ np.array([0.0, 0.056, -0.01])
    cap_back = head_c + H_basis @ np.array([0.0, 0.010, -0.038])
    pts_chc, _ = _capsule_ring_pts(cap_back, cap_top, 0.068, 0.076, n_Sides=16)
    xy_chc, z_chc = cam.project(pts_chc)
    if z_chc.min() > 0.08:
        fill_poly(target, _hull_2d(xy_chc), c_int(CHILD_HAIR, 0.98))

    child_locks = [
        ([0.0, 0.068, -0.01], [-0.055, 0.025, -0.05], [0.055, 0.025, -0.05]),
        ([-0.05, 0.058, 0.02], [-0.072, 0.005, 0.01], [-0.03, 0.035, 0.068]),
        ([0.05, 0.058, 0.02], [0.072, 0.005, 0.01], [0.03, 0.035, 0.068]),
        ([-0.02, 0.065, 0.04], [-0.032, 0.022, 0.078], [0.005, 0.038, 0.076]),
        ([0.02, 0.065, 0.04], [0.035, 0.024, 0.078], [0.005, 0.042, 0.076]),
    ]
    for lk in child_locks:
        xy_l, zl = cam.project(np.array([head_c + H_basis @ np.asarray(p, float) for p in lk]))
        if zl.min() > 0.08:
            fill_poly(target, xy_l, c_int(CHILD_HAIR, 1.02))

    draw_paper_boat_3d(
        target,
        cam,
        boat_pos,
        yaw=-0.45,
        pitch=0.0,
        roll=0.0,
        scale=0.14,
        warm_light=0.85,
        t=t,
    )

    if dissolve_amt > 0.01:
        alpha = float(clamp(1.0 - dissolve_amt, 0.0, 1.0))
        canvas[:] = np.clip(canvas.astype(np.float32) * (1.0 - alpha) + target.astype(np.float32) * alpha, 0, 255).astype(np.uint8)
