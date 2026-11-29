"""render.py - frame compositor + multiprocess rendering + FFmpeg encode."""
import os, sys, time, subprocess, math
import numpy as np
import cv2
from core import W, H, FPS, NFRAMES, film_grade, AMBER, smooth
import shots
from shots import camera_at, pose_at, shadow_pose, shadow_lift, lamp_flicker, BLACK_AT
import figures as F
from shadow import shadow_mask, mask_bounds, draw_eyes, eyes_alpha
from world import World, BOX_DATA, FOG_D

_WORLD = None
GRASS_BANDS = [(0, 3), (3, 6), (6, 10), (10, 16), (16, 26), (26, 40)]
SHELTER = [n for n in BOX_DATA if n.startswith(("roof", "p1", "p2", "p3", "p4", "back", "end", "poster", "bench", "bback", "leg"))]
SHELTER = ["end", "back", "poster", "poster2", "leg4", "leg5", "leg6", "bench_c", "bench_b", "bench_a", "bback_a", "bback_b",
           "bback_c", "leg1", "leg2", "leg3", "p2", "p4", "roof", "p1", "p3"]
LAMP_SET = ["poleb", "pole", "arm", "arm2", "head"]
SIGN_SET = ["sign_pole", "sign", "sign_i", "sign_i2"]


def init_worker():
    global _WORLD
    _WORLD = World()


def render_frame(i):
    world = _WORLD
    t = i / FPS
    if t >= BLACK_AT:
        return np.zeros((H, W, 3), np.uint8)
    cam = camera_at(t)
    flick = lamp_flicker(t)
    sky = world.sky(cam, t, flick)
    canvas = np.clip(cv2.resize(sky, (W, H), interpolation=cv2.INTER_LINEAR), 0, 255).astype(np.uint8)

    sp = shadow_pose(t, cam.eye)
    srig = F.build(sp)
    lift = shadow_lift(t)
    mask = shadow_mask(cam, srig, lift, t)
    smask = world.static_shadow_mask(cam)
    ground, r_h = world.ground(cam, t, flick, mask, lift, sp["root"], smask)
    if ground is not None:
        canvas[r_h:] = ground

    mp = pose_at(t)
    mrig = F.build(mp)
    dz = lambda P: float(cam.to_cam(np.array(P, float))[2])
    items = []
    for tr in world.trees:
        items.append((dz([tr["x"], tr["ch"], tr["z"]]), lambda tr=tr: world.draw_tree(canvas, cam, tr, t, flick)))
    for lo, hi in GRASS_BANDS:
        items.append(((lo + hi) / 2, lambda lo=lo, hi=hi: world.draw_grass(canvas, cam, t, flick, lo, hi)))
    items.append((dz([2.25, 1.2, -3.9]), lambda: [world.draw_box(canvas, cam, n, flick) for n in SHELTER]))
    items.append((dz([1.25, 2.0, 0.0]), lambda: ([world.draw_box(canvas, cam, n, flick) for n in LAMP_SET], world.draw_lamp_emitter(canvas, cam, flick))))
    items.append((dz([0.95, 1.5, 3.6]), lambda: [world.draw_box(canvas, cam, n, flick) for n in SIGN_SET]))
    items.append((dz([1.75, 0.4, 0.9]), lambda: world.draw_box(canvas, cam, "bin", flick)))
    items.append((dz([mp["root"][0], 1.0, mp["root"][1]]), lambda: F.draw_figure(canvas, cam, mrig, flick, FOG_D, expr=mp["expr"])))
    items.sort(key=lambda a: -a[0])
    for _, fn in items:
        fn()

    # the shadow once it has stood up: a flat, light-absorbing silhouette
    su = float(smooth(lift))
    if su > 0.01:
        bb = mask_bounds(mask)
        if bb:
            x0, y0, x1, y1 = max(0, bb[0] - 4), max(0, bb[1] - 4), min(W, bb[2] + 4), min(H, bb[3] + 4)
            m = mask[y0:y1, x0:x1].astype(np.float32)[..., None] * (0.955 * su / 255.0)
            roi = canvas[y0:y1, x0:x1].astype(np.float32)
            canvas[y0:y1, x0:x1] = (roi * (1 - m)).astype(np.uint8)
        draw_eyes(canvas, cam, srig, eyes_alpha(srig, cam, t))

    img = canvas.astype(np.float32)
    g = world.glow(cam, t, flick)
    img += g[..., None] * np.array([255, 168, 84], np.float32) * 0.85
    return film_grade(img, i)
