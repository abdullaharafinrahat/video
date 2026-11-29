"""shadow.py - the independent procedural shadow.

The shadow owns a complete rig (see shots.shadow_pose) with its own animation clock.  Its geometry is
projected onto the ground plane from the streetlight (true point-light projection of every 3D sample of
every body part).  A `lift` parameter morphs each projected vertex towards its upright 3D position while
the feet stay planted on the ground - the shadow *stands up* without ever being detached from the floor."""
import math
import numpy as np
import cv2
from core import LAMP, W, H, smooth, clamp


def ground_proj(P):
    k = LAMP[1] / np.maximum(LAMP[1] - P[:, 1], 0.25)
    G = LAMP + (P - LAMP) * k[:, None]
    G[:, 1] = 0.0
    return G


def shadow_geometry(rig, lift):
    """list of (N,3) point sets, blended between ground projection and upright body"""
    out = []
    for pr in rig.prims:
        G = ground_proj(pr.pts)
        out.append(G + (pr.pts - G) * lift)
    return out


def _poly(m, hull):
    cv2.fillPoly(m, [np.round(hull.reshape(-1, 2) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)


def shadow_mask(cam, rig, lift, t=0.0):
    m = np.zeros((H, W), np.uint8)
    for P in shadow_geometry(rig, lift):
        xy, z = cam.project(P)
        if z.max() < 0.1:
            continue
        if lift > 0.4:                      # living edge: tiny deterministic tremor on the silhouette
            j = np.sin(xy[:, ::-1] * 0.21 + t * 3.1) * 0.9 * smooth((lift - 0.4) / 0.6)
            xy = xy + j.astype(np.float32)
        _poly(m, cv2.convexHull(xy))
    return m


def mask_bounds(m):
    ys, xs = np.where(m[::4, ::4] > 0)
    if len(xs) == 0:
        return None
    return xs.min() * 4, ys.min() * 4, xs.max() * 4 + 4, ys.max() * 4 + 4


def eyes_alpha(rig, cam, t):
    """pale eye-slits fade in only when the head has fully turned to the lens"""
    face = rig.Hb @ np.array([0, 0, 1.0])
    v = cam.eye - rig.hc
    v /= np.linalg.norm(v)
    facing = float(face @ v)
    return 0.62 * float(smooth((t - 19.0) / 0.45)) * float(clamp((facing - 0.82) / 0.12))


def draw_eyes(canvas, cam, rig, a):
    if a <= 0.01:
        return
    layer = np.zeros(canvas.shape, np.float32)
    dist = np.linalg.norm(rig.hc - cam.eye)
    ppm = cam.px_per_m(dist)
    for s in (1, -1):
        c = rig.local([s * 0.032, 0.010, 0.080])
        xy, _ = cam.project(np.array([c]))
        cx, cy = float(xy[0, 0]), float(xy[0, 1])
        cv2.ellipse(layer, (int(cx * 16), int(cy * 16)), (int(0.0165 * ppm * 16), int(0.0052 * ppm * 16)), -4 * s, 0, 360,
                    (225, 205, 165), -1, cv2.LINE_AA, 4)
    glow = cv2.GaussianBlur(layer, (0, 0), max(1.0, 0.012 * ppm))
    layer = cv2.GaussianBlur(layer, (0, 0), max(0.6, 0.0016 * ppm)) + glow * 0.9
    canvas[:] = np.clip(canvas.astype(np.float32) * (1 - 0.0) + layer * a, 0, 255).astype(np.uint8)
