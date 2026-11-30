"""station_a.py - fully 3D-projected abandoned station seen down the platform/tracks (shots 1, 3).
x right, y up, z along the tracks. All geometry is polygons projected by camera.Persp."""
import math
import numpy as np
import cv2
from core import *
from camera import Persp
import figures as fg
from station import draw_clock, ground_fog, FOG

WALL_X, EDGE_X, ROOF_Y0, ROOF_Y1, ROOF_EDGE = -6.0, 0.9, 5.4, 4.5, 1.5
TRK = 3.4
GAUGE = 0.72
BED_Y = -1.1
FOGD = 85.0


def fz(col, z, k=1.0):
    f = 1 - math.exp(-max(z, 0) / FOGD)
    f = clamp(f * 1.0, 0, 0.97)
    return tuple(int(col[i] * k * (1 - f) + FOG[i] * f) for i in range(3))


_SKY = {}


def sky_img(hy):
    hy = int(hy) // 8 * 8
    if hy not in _SKY:
        top, hz = (6, 10, 14), (80, 96, 92)
        g = np.zeros((H, W, 3), np.float32)
        t = np.clip((np.arange(H) - 0) / max(1, hy + 40), 0, 1) ** 0.9
        g[:] = (np.array(top, np.float32)[None] + (np.array(hz, np.float32) - np.array(top, np.float32))[None] * t[:, None])[:, None, :]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - 1380) / 460) ** 2 + ((yy - (hy - 280)) / 300) ** 2)
        g += (np.clip(1 - d, 0, 1) ** 2)[..., None] * np.array([40, 52, 56], np.float32)
        dm = np.sqrt((xx - 1380) ** 2 + (yy - (hy - 280)) ** 2)
        g += (np.clip(1 - dm / 40, 0, 1) ** 0.5)[..., None] * np.array([110, 120, 112], np.float32)
        below = np.arange(H) > hy
        g[below] = np.array(FOG, np.float32) * 0.9
        _SKY[hy] = np.clip(g, 0, 255).astype(np.uint8)
    return _SKY[hy]


class StationA:
    def __init__(self):
        self.trees = [(14 + 30 * hash01(i, 1), 25 + 330 * hash01(i, 2) ** 1.3, 6 + 9 * hash01(i, 3)) for i in range(70)]
        self.trees += [(-9 - 20 * hash01(i, 5), 40 + 300 * hash01(i, 6), 8 + 8 * hash01(i, 7)) for i in range(30)]

    # ------------------------------------------------------------------ helpers
    def quad(self, cam, img, p3, col, zref=None, a=1.0):
        zs = [cam.depth(*p) for p in p3]
        if min(zs) < 0.35:
            return
        zr = sum(zs) / len(zs) if zref is None else zref
        fill(img, cam.poly(p3), fz(col, zr), a)

    def box(self, cam, img, x0, x1, y0, y1, z0, z1, col, zref=None):
        zr = cam.depth((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        if zr < 0.6:
            return
        c = fz(col, zr)
        if cam.px < x0:
            fill(img, cam.poly([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)]), tuple(int(v * 0.7) for v in c))
        if cam.px > x1:
            fill(img, cam.poly([(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)]), tuple(int(v * 0.7) for v in c))
        if cam.py > y1:
            fill(img, cam.poly([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)]), tuple(min(255, int(v * 1.2)) for v in c))
        if cam.pz < z0:
            fill(img, cam.poly([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)]), c)

    def bands(self, cam, n=26):
        z0 = cam.pz + 0.8
        zs = [z0 * (320.0 / z0) ** (i / n) for i in range(n + 1)]
        return zs

    # ------------------------------------------------------------------ main draw
    def draw(self, img, cam, t, light, fogtex, clock_t=59.0, man_z=None, man_cb=None, alive=0.0, wind=0.5, hy_ref=None, extra=None, near=0.0):
        pz = cam.pz
        img[:] = sky_img(cam.hy)
        f = cam.f
        hy = cam.hy
        # distant ridge and trees (screen-space)
        sc = f / 1100.0
        pts = [(0, hy + 4)]
        for x in range(0, W + 41, 40):
            pts.append((x, hy - (24 + 20 * math.sin(x * 0.006 + 1) + 12 * math.sin(x * 0.019)) * sc))
        pts.append((W, hy + 4))
        fill(img, pts, fz((22, 32, 32), 260))
        # ground bands
        zb = self.bands(cam)
        for i in range(len(zb) - 1):
            za, zc = zb[i], zb[i + 1]
            zm = (za + zc) / 2
            # track bed
            self.quad(cam, img, [(EDGE_X, BED_Y, za), (30, BED_Y, za), (30, BED_Y, zc), (EDGE_X, BED_Y, zc)], (52, 48, 40), zm)
            # platform top
            self.quad(cam, img, [(WALL_X, 0, za), (EDGE_X, 0, za), (EDGE_X, 0, zc), (WALL_X, 0, zc)], (92, 92, 84), zm)
            # safety line
            self.quad(cam, img, [(0.35, 0.002, za), (0.55, 0.002, za), (0.55, 0.002, zc), (0.35, 0.002, zc)], (150, 138, 84), zm, 0.5)
            # wall
            wc = (68, 74, 56) if (i % 2) else (64, 70, 54)
            self.quad(cam, img, [(WALL_X, 0, za), (WALL_X, ROOF_Y0, za), (WALL_X, ROOF_Y0, zc), (WALL_X, 0, zc)], wc, zm)
            # wainscot
            self.quad(cam, img, [(WALL_X, 0, za), (WALL_X, 1.0, za), (WALL_X, 1.0, zc), (WALL_X, 0, zc)], (40, 42, 36), zm)
            # roof underside
            self.quad(cam, img, [(WALL_X, ROOF_Y0, za), (ROOF_EDGE, ROOF_Y1, za), (ROOF_EDGE, ROOF_Y1, zc), (WALL_X, ROOF_Y0, zc)], (20, 24, 22), zm)
        # second track bed + embankment
        for i in range(len(zb) - 1):
            za, zc = zb[i], zb[i + 1]
            zm = (za + zc) / 2
            self.quad(cam, img, [(30, BED_Y, za), (60, 4, za), (60, 4, zc), (30, BED_Y, zc)], (30, 40, 36), zm)
        # sleepers + rails
        for trk in (TRK, 8.6):
            z_s = pz + 1.0
            zz = math.ceil(z_s / 0.65) * 0.65
            while zz < pz + 95:
                a = zz
                b = zz + 0.24
                self.quad(cam, img, [(trk - 1.3, BED_Y + 0.12, a), (trk + 1.3, BED_Y + 0.12, a), (trk + 1.3, BED_Y + 0.12, b), (trk - 1.3, BED_Y + 0.12, b)], (44, 34, 28))
                zz += 0.65
            for sg in (-1, 1):
                x0 = trk + sg * GAUGE
                zn, zf = pz + 0.8, pz + 330
                self.quad(cam, img, [(x0 - 0.04, BED_Y + 0.28, zn), (x0 + 0.04, BED_Y + 0.28, zn), (x0 + 0.04, BED_Y + 0.28, zf), (x0 - 0.04, BED_Y + 0.28, zf)], (120, 118, 112))
        # moonlight shafts
        for k, (za, zb_) in enumerate([(pz + 7, pz + 11), (pz + 22, pz + 26), (pz + 38, pz + 41)]):
            pts3 = [(1.5, 4.5, za), (1.5, 4.5, zb_), (-2.6, 0.0, zb_ - 3), (-2.6, 0.0, za - 3)]
            if min(cam.depth(*p) for p in pts3) > 0.5:
                light.poly(cam.poly(pts3), (110, 128, 130), 0.10 * (1 - alive) * (0.8 + 0.2 * math.sin(t * 0.5 + k)), blur=10)

        items = []
        # wall bays: windows, door, signs
        k0 = int((pz - 4) // 5)
        for k in range(max(0, k0), k0 + 40):
            zk = 4 + 5 * k
            if zk + 4 < pz + 1 or zk - pz > 220:
                continue
            items.append((zk + 5, lambda zk=zk, k=k: self.bay(cam, img, zk, k, t, light, alive)))
        # roof rafters + columns + lamps
        kz = int((pz) // 3)
        for k in range(max(0, kz), kz + 70):
            zr = 3 + 3 * k
            if zr - pz > 200 or zr < pz + 0.7:
                continue
            items.append((zr + 0.2, lambda zr=zr: self.rafter(cam, img, zr)))
        for k in range(int(pz // 6) - 1, int(pz // 6) + 34):
            zc = 3 + 6 * k
            if zc < pz + 0.7 or zc - pz > 220:
                continue
            items.append((zc + 0.3, lambda zc=zc, k=k: self.column(cam, img, zc, k)))
        for k in range(int(pz // 12) - 1, int(pz // 12) + 18):
            zl = 9 + 12 * k
            if zl < pz + 0.7 or zl - pz > 230:
                continue
            items.append((zl, lambda zl=zl, k=k: self.lamp(cam, img, zl, k, t, light, alive)))
        # clock
        items.append((22.0, lambda: self.clock(cam, img, 22.0, t, clock_t, alive, light)))
        # benches
        for zb0 in (13.0, 27.5, 46.0, 71.0):
            if zb0 > pz + 1:
                items.append((zb0 + 1.5, lambda zb0=zb0: self.bench(cam, img, zb0)))
        # trees and telegraph poles on the far side
        for (x, z, h) in self.trees:
            if z > pz + 4:
                items.append((z, lambda x=x, z=z, h=h: self.tree(cam, img, x, z, h, t)))
        for k in range(8):
            zt = 50 + 45 * k
            if zt > pz + 3:
                items.append((zt, lambda zt=zt: self.pole(cam, img, 5.6, zt)))
        items.append((70.0, lambda: self.signal(cam, img, 5.4, 70.0, light, alive)))
        # weeds on platform
        for i in range(60):
            zw = 4 + 90 * hash01(i, 1)
            xw = 0.2 + 0.6 * hash01(i, 2) if hash01(i, 3) > 0.4 else -5.8 + 0.5 * hash01(i, 4)
            if zw > pz + 1.5:
                items.append((zw, lambda xw=xw, zw=zw, i=i: self.weed(cam, img, xw, zw, i, t)))
        if man_z is not None and man_cb is not None:
            items.append((man_z, man_cb))
        items = [it for it in items if it[0] - pz >= near]
        if extra:
            items += extra
        items.sort(key=lambda it: -it[0])
        for z, fn in items:
            fn()

    # ------------------------------------------------------------------ elements
    def bay(self, cam, img, zk, k, t, light, alive):
        # pilaster
        self.quad(cam, img, [(WALL_X + 0.01, 0, zk - 0.2), (WALL_X + 0.01, ROOF_Y0, zk - 0.2), (WALL_X + 0.01, ROOF_Y0, zk + 0.25), (WALL_X + 0.01, 0, zk + 0.25)], (84, 88, 70))
        # peeling patches
        for j in range(3):
            if hash01(k * 5 + j, 2) > 0.3:
                za = zk + 0.5 + 3.5 * hash01(k * 3 + j, 4)
                ya = 1.2 + 3.0 * hash01(k * 3 + j, 6)
                self.quad(cam, img, [(WALL_X + 0.01, ya, za), (WALL_X + 0.01, ya + 0.9, za), (WALL_X + 0.01, ya + 0.9, za + 0.7), (WALL_X + 0.01, ya, za + 0.7)], (92, 92, 74) if j % 2 else (50, 52, 44), None, 0.55)
        if k == 2:  # the door the traveller came through
            self.quad(cam, img, [(WALL_X + 0.02, 0, zk + 0.8), (WALL_X + 0.02, 2.9, zk + 0.8), (WALL_X + 0.02, 2.9, zk + 3.4), (WALL_X + 0.02, 0, zk + 3.4)], (18, 16, 14))
            self.quad(cam, img, [(WALL_X + 0.03, 0, zk + 1.0), (WALL_X + 0.03, 2.7, zk + 1.0), (WALL_X + 0.03, 2.7, zk + 3.2), (WALL_X + 0.03, 0, zk + 3.2)], (34, 28, 22), None, 0.9)
            return
        za, zc = zk + 1.1, zk + 3.9
        y0, y1 = 1.3, 3.9
        kind = hash01(k, 31)
        zm = cam.depth(WALL_X, 2.5, (za + zc) / 2)
        if zm < 0.5:
            return
        self.quad(cam, img, [(WALL_X + 0.02, y0 - 0.12, za - 0.12), (WALL_X + 0.02, y1 + 0.12, za - 0.12), (WALL_X + 0.02, y1 + 0.12, zc + 0.12), (WALL_X + 0.02, y0 - 0.12, zc + 0.12)], (30, 32, 26))
        glass = (18, 24, 28)
        if k % 5 == 2:
            glass = (150, 110, 60) if alive > 0.5 else (46, 36, 24)
        self.quad(cam, img, [(WALL_X + 0.03, y0, za), (WALL_X + 0.03, y1, za), (WALL_X + 0.03, y1, zc), (WALL_X + 0.03, y0, zc)], glass)
        if kind > 0.55:  # boarded
            for j in range(5):
                ya = y0 + j * (y1 - y0) / 5
                self.quad(cam, img, [(WALL_X + 0.05, ya + 0.05, za), (WALL_X + 0.05, ya + 0.45, za), (WALL_X + 0.05, ya + 0.45, zc), (WALL_X + 0.05, ya + 0.05, zc)], (62, 48, 36) if j % 2 else (54, 42, 32), None, 0.95)
        else:
            self.quad(cam, img, [(WALL_X + 0.04, y0, za), (WALL_X + 0.04, y1, za), (WALL_X + 0.04, y1, (za + zc) / 2 - 0.5), (WALL_X + 0.04, y0, (za + zc) / 2 - 0.5)], (70, 86, 92), None, 0.22)
            self.quad(cam, img, [(WALL_X + 0.05, y0, (za + zc) / 2 - 0.05), (WALL_X + 0.05, y1, (za + zc) / 2 - 0.05), (WALL_X + 0.05, y1, (za + zc) / 2 + 0.05), (WALL_X + 0.05, y0, (za + zc) / 2 + 0.05)], (30, 32, 26))
        # sill
        self.quad(cam, img, [(WALL_X + 0.0, y0 - 0.12, za - 0.2), (WALL_X + 0.25, y0 - 0.12, za - 0.2), (WALL_X + 0.25, y0 - 0.12, zc + 0.2), (WALL_X + 0.0, y0 - 0.12, zc + 0.2)], (84, 86, 74))
        # hanging sign every few bays
        if k % 4 == 1:
            zs = zk + 2.5
            sway = math.sin(t * 1.2 + k) * 0.18
            sx0, sx1 = -5.9, -4.3
            pts3 = [(sx0, 4.3, zs), (sx1, 4.3, zs + sway), (sx1, 3.5, zs + sway), (sx0, 3.5, zs)]
            if min(cam.depth(*p) for p in pts3) > 0.6:
                self.quad(cam, img, pts3, (52, 70, 58))
                for j in range(2):
                    yy = 4.1 - j * 0.28
                    p1 = cam.proj(sx0 + 0.15, yy, zs)
                    p2 = cam.proj(sx1 - 0.2 - j * 0.35, yy, zs + sway)
                    line(img, p1, p2, fz((150, 150, 124), cam.depth(sx0, yy, zs)), max(1.0, cam.f / max(1, cam.depth(sx0, yy, zs)) * 0.06))
                for xx in (sx0 + 0.2, sx1 - 0.2):
                    line(img, cam.proj(xx, 5.1, zs), cam.proj(xx, 4.3, zs), fz((16, 16, 14), cam.depth(xx, 4.3, zs)), 1.0)

    def rafter(self, cam, img, zr):
        z_ = cam.depth(-2, 5.0, zr)
        if z_ < 0.5:
            return
        th = max(1.0, 0.18 * cam.f / z_)
        p1, p2 = cam.proj(WALL_X, ROOF_Y0, zr), cam.proj(ROOF_EDGE, ROOF_Y1, zr)
        line(img, p1, p2, fz((14, 16, 14), z_), th)

    def column(self, cam, img, zc, k):
        x0, x1 = 0.46, 0.76
        zr = cam.depth(0.6, 2, zc)
        if zr < 0.6:
            return
        col = (62, 72, 58)
        # base
        self.box(cam, img, x0 - 0.08, x1 + 0.08, 0, 0.3, zc - 0.04, zc + 0.34, (70, 74, 66))
        self.box(cam, img, x0, x1, 0.3, 4.55, zc, zc + 0.3, col)
        # rust streak
        a = cam.proj(x0 + 0.1, 0.6, zc)
        b = cam.proj(x0 + 0.12, 2.6, zc)
        line(img, a, b, fz((96, 60, 38), zr), max(1.0, 0.07 * cam.f / zr), 0.7)
        # brackets
        for sg, xe in ((-1, -1.2), (1, 2.0)):
            xs = x0 if sg < 0 else x1
            self.quad(cam, img, [(xs, 4.5, zc), (xe, 4.52, zc), (xs, 3.7, zc)], (46, 54, 44))

    def lamp(self, cam, img, zl, k, t, light, alive):
        x = -1.6
        zr = cam.depth(x, 4.0, zl)
        if zr < 0.6:
            return
        dead = hash01(k, 77) > 0.62 and alive < 0.5
        sc = cam.f / zr
        top = cam.proj(x, 4.85, zl)
        mid = cam.proj(x, 3.95, zl)
        line(img, top, mid, fz((12, 12, 12), zr), max(1.0, 0.03 * sc))
        shade = [(mid[0] - 0.07 * sc, mid[1]), (mid[0] + 0.07 * sc, mid[1]), (mid[0] + 0.3 * sc, mid[1] + 0.2 * sc), (mid[0] - 0.3 * sc, mid[1] + 0.2 * sc)]
        fill(img, shade, fz((46, 58, 48), zr))
        if dead:
            return
        fl = 1 + 0.10 * math.sin(t * 9 + k * 3) + (0.2 * math.sin(t * 31 + k) if hash01(k, 8) > 0.5 else 0)
        kk = (0.5 + 0.9 * alive) * fl
        if alive < 0.5 and hash01(k, 9) > 0.6:
            kk *= 0.5 + 0.5 * (math.sin(t * 3 + k * 5) > -0.3)
        fade = math.exp(-zr / 120.0)
        bx, by = mid[0], mid[1] + 0.22 * sc
        circle(img, bx, by, max(1.0, 0.06 * sc), (255, 226, 170))
        light.glow(bx, by, 1.8 * sc + 10, 1.8 * sc + 10, (255, 200, 130), 0.65 * kk * (0.4 + fade))
        light.glow(bx, by, 0.5 * sc + 4, 0.5 * sc + 4, (255, 236, 200), 0.7 * kk)
        # floor pool + wet reflection
        p0 = cam.proj(x, 0, zl)
        pa, pb = cam.proj(x + 3, 0, zl), cam.proj(x, 0, zl + 3)
        pc = cam.proj(x, 0, zl - 2.4)
        rx = abs(pa[0] - p0[0])
        ry = max(abs(pb[1] - p0[1]), abs(pc[1] - p0[1]), 4)
        light.glow(p0[0], p0[1], rx * 1.1, ry * 1.3, (255, 200, 130), 0.55 * kk)
        light.glow(p0[0], p0[1] + ry * 0.8, 0.5 * sc * 0.4 + 6, ry * 2.2, (255, 214, 160), 0.30 * kk)

    def clock(self, cam, img, zc, t, clock_t, alive, light):
        x, y = -1.3, 3.75
        z_ = cam.depth(x, y, zc)
        if z_ < 0.6:
            return
        sc = cam.f / z_
        cx_, cy_ = cam.proj(x, y, zc)
        # hanging bracket
        t1 = cam.proj(x, ROOF_Y0 - 0.5, zc)
        line(img, t1, (cx_, cy_ - 0.5 * sc), fz((14, 16, 14), z_), max(1.0, 0.05 * sc))
        draw_clock(img, cx_, cy_, 0.5 * sc, clock_t, alive, t)
        light.glow(cx_, cy_, 1.0 * sc + 8, 1.0 * sc + 8, (255, 214, 150), 0.18 + 0.3 * alive)

    def bench(self, cam, img, z0):
        self.box(cam, img, -5.7, -4.9, 0.0, 0.42, z0, z0 + 0.1, (36, 30, 24))
        self.box(cam, img, -5.7, -4.9, 0.0, 0.42, z0 + 1.7, z0 + 1.8, (36, 30, 24))
        self.box(cam, img, -5.75, -4.85, 0.42, 0.48, z0 - 0.05, z0 + 1.85, (74, 58, 42))
        self.box(cam, img, -5.9, -5.8, 0.48, 1.1, z0 - 0.05, z0 + 1.85, (64, 50, 38))

    def tree(self, cam, img, x, z, h, t):
        zr = cam.depth(x, 0, z)
        if zr < 3:
            return
        sc = cam.f / zr
        bx, by = cam.proj(x, BED_Y if x < 0 else 0, z)
        if bx < -300 or bx > W + 300:
            return
        sway = math.sin(t * 0.8 + x) * 0.03 * h * sc
        col = fz((20, 30, 28), zr)
        w_ = h * 0.28 * sc
        fill(img, [(bx - w_, by), (bx + sway, by - h * sc), (bx + w_, by)], col)
        fill(img, [(bx - w_ * 0.8, by - h * 0.35 * sc), (bx + sway * 0.7, by - h * 0.95 * sc), (bx + w_ * 0.8, by - h * 0.35 * sc)], col)

    def pole(self, cam, img, x, z):
        zr = cam.depth(x, 0, z)
        if zr < 1:
            return
        sc = cam.f / zr
        a, b = cam.proj(x, BED_Y, z), cam.proj(x, 7.5, z)
        line(img, a, b, fz((20, 16, 14), zr), max(1.0, 0.18 * sc))
        for dy, w_ in ((7.3, 1.0), (6.5, 0.7)):
            p1, p2 = cam.proj(x - w_, dy, z), cam.proj(x + w_, dy, z)
            line(img, p1, p2, fz((20, 16, 14), zr), max(1.0, 0.1 * sc))
        # wires to next pole (sag)
        z2 = z + 45
        for dy in (7.3, 6.5):
            pts = []
            for i in range(9):
                u = i / 8.0
                zz = z + 45 * u
                if cam.depth(x, 0, zz) < 0.6:
                    continue
                pts.append(cam.proj(x, dy - 0.9 * 4 * u * (1 - u), zz))
            if len(pts) > 1:
                polyline(img, pts, fz((16, 18, 18), zr), 1)

    def signal(self, cam, img, x, z, light, alive):
        zr = cam.depth(x, 0, z)
        if zr < 1:
            return
        sc = cam.f / zr
        a, b = cam.proj(x, BED_Y, z), cam.proj(x, 5.0, z)
        line(img, a, b, fz((20, 20, 20), zr), max(1.0, 0.16 * sc))
        px, py = cam.proj(x, 4.7, z)
        rect(img, px - 0.25 * sc, py - 0.4 * sc, px + 0.25 * sc, py + 0.4 * sc, fz((16, 16, 16), zr))
        circle(img, px, py, max(1.0, 0.13 * sc), (150, 30, 26))
        light.glow(px, py, 0.9 * sc + 6, 0.9 * sc + 6, (255, 40, 30), 0.45)

    def weed(self, cam, img, x, z, i, t):
        zr = cam.depth(x, 0, z)
        if zr < 1.0 or zr > 90:
            return
        sc = cam.f / zr
        bx, by = cam.proj(x, 0, z)
        for j in range(4):
            sw = math.sin(t * 2.2 + i + j) * 0.05 * sc
            hh = (0.2 + 0.25 * hash01(i * 4 + j, 9)) * sc
            xo = (j - 1.5) * 0.04 * sc
            fill(img, [(bx + xo - 0.015 * sc, by), (bx + xo + 0.015 * sc, by), (bx + xo * 2 + sw * (1 + j * 0.3), by - hh)], fz((62, 84, 44), zr))
