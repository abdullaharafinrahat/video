"""station.py - the railway station. (A) true-perspective 3D scene for the down-track shots,
(B) cached parallax layers + dynamic architecture for the side/tracking shots. Abandoned + 'alive' variants."""
import math
import numpy as np
import cv2
from core import *
from camera import Persp, Layer
import figures as fg

FOG = (70, 84, 82)
RAIL_Y = 862.0
PLAT_EDGE_Y = 905.0
FOGC_WARM = (120, 104, 84)


class Cv:
    """draws simultaneously into rgb + mask so layers get an alpha channel"""

    def __init__(self, w, h, bg=(0, 0, 0)):
        self.rgb = np.zeros((h, w, 3), np.uint8)
        self.rgb[:] = bg
        self.m = np.zeros((h, w, 3), np.uint8)

    def fill(self, pts, col, a=1.0):
        fill(self.rgb, pts, col, a)
        fill(self.m, pts, (255, 255, 255), a)

    def rect(self, x0, y0, x1, y1, col, a=1.0):
        rect(self.rgb, x0, y0, x1, y1, col, a)
        rect(self.m, x0, y0, x1, y1, (255, 255, 255), a)

    def circle(self, x, y, r, col, a=1.0):
        circle(self.rgb, x, y, r, col, a)
        circle(self.m, x, y, r, (255, 255, 255), a)

    def ellipse(self, x, y, rx, ry, col, a=1.0):
        ellipse(self.rgb, x, y, rx, ry, col, a)
        ellipse(self.m, x, y, rx, ry, (255, 255, 255), a)

    def line(self, p1, p2, col, th=1.0, a=1.0):
        line(self.rgb, p1, p2, col, th, a)
        line(self.m, p1, p2, (255, 255, 255), th, a)

    def polyline(self, pts, col, th=1.0):
        polyline(self.rgb, pts, col, th)
        polyline(self.m, pts, (255, 255, 255), th)

    def haze(self, col, g0, g1, y0=0, y1=None):
        h = self.rgb.shape[0]
        y1 = h if y1 is None else y1
        g = np.zeros(h, np.float32)
        g[:] = g0
        ys = np.arange(h)
        g = np.clip(g0 + (g1 - g0) * (ys - y0) / max(1, (y1 - y0)), min(g0, g1), max(g0, g1))
        g = g[:, None, None]
        self.rgb = np.clip(self.rgb * (1 - g) + np.array(col, np.float32) * g, 0, 255).astype(np.uint8)

    def layer(self, period, ox, oy):
        return Layer(self.rgb, self.m[..., 0], period, ox, oy)


def per_sin(x, P, terms):
    return sum(a * math.sin(2 * math.pi * n * x / P + ph) for a, n, ph in terms)


# ====================================================================================== (B) side layers
class StationB:
    HILL_P, FAR_P, MID_P, TRK_P, PLAT_P = 3840, 2400, 3000, 2400, 2400

    def __init__(self):
        self.sky = None
        self.layers = {}
        self.build()

    # ------------------------------------------------------------ static layers
    def build(self):
        self.sky_img = self._sky()
        self.layers['hills'] = self._hills()
        for alive in (False, True):
            self.layers[('far', alive)] = self._far(alive)
        self.layers['mid'] = self._mid()
        self.layers['track'] = self._track()
        for alive in (False, True):
            self.layers[('plat', alive)] = self._platform(alive)

    def _sky(self):
        top, hz = (8, 13, 18), (82, 98, 94)
        g = vgrad(H, W, top, hz, 0.8)
        # horizon glow + moon behind fog
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.sqrt(((xx - 1400) / 520) ** 2 + ((yy - 300) / 340) ** 2)
        g += (np.clip(1 - d, 0, 1) ** 2)[..., None] * np.array([46, 58, 62], np.float32)
        dm = np.sqrt((xx - 1400) ** 2 + (yy - 300) ** 2)
        g += (np.clip(1 - dm / 46, 0, 1) ** 0.5)[..., None] * np.array([120, 130, 120], np.float32)
        n = fbm(H // 4, W // 4, 40, 4, 5)
        g *= (0.9 + 0.2 * cv2.resize(n, (W, H)))[..., None]
        return np.clip(g, 0, 255).astype(np.uint8)

    def _hills(self):
        P, hh = self.HILL_P, 700
        c = Cv(P, hh)
        terms = [(34, 3, 0.4), (22, 7, 1.7), (12, 13, 2.6), (6, 29, 0.3)]
        for pass_, (col, base) in enumerate([((34, 46, 46), 280), ((24, 34, 34), 340)]):
            pts = [(0, hh)]
            for x in range(0, P + 1, 8):
                pts.append((x, base + per_sin(x + pass_ * 700, P, terms) + (14 if pass_ else 0)))
            pts.append((P, hh))
            c.fill(pts, col)
            for x in range(0, P, 15):
                hy = base + per_sin(x + pass_ * 700, P, terms) + (14 if pass_ else 0)
                th = 22 + 60 * hash01(x, 7 + pass_)
                w_ = 9 + 9 * hash01(x, 11)
                c.fill([(x - w_, hy + 6), (x + w_, hy + 6), (x + w_ * 0.2, hy - th), (x - w_ * 0.2, hy - th)] if False else
                       [(x - w_, hy + 8), (x, hy - th), (x + w_, hy + 8)], col)
        c.haze(FOG, 0.42, 0.92, 240, 640)
        return c.layer(P, -1920, 330)

    def _far(self, alive):
        P, hh = self.FAR_P, 420
        c = Cv(P, hh)
        wall = (36, 42, 40) if not alive else (116, 96, 76)
        roof = (22, 28, 28) if not alive else (86, 66, 56)
        # platform slab
        slab_y = 330
        c.rect(0, slab_y, P, slab_y + 30, (44, 50, 48) if not alive else (130, 112, 90))
        c.rect(0, slab_y + 30, P, hh, (26, 30, 30) if not alive else (80, 66, 54))
        # canopy
        for x in range(60, P, 300):
            c.rect(x - 7, slab_y - 150, x + 7, slab_y, roof)
            c.fill([(x - 30, slab_y - 150), (x + 30, slab_y - 150), (x + 7, slab_y - 120)], roof)
        c.fill([(0, slab_y - 162), (P, slab_y - 162), (P, slab_y - 146), (0, slab_y - 146)], roof)
        c.fill([(0, slab_y - 146), (P, slab_y - 146), (P, slab_y - 138), (0, slab_y - 138)], (14, 18, 18) if not alive else (60, 44, 36))
        # waiting shed
        sx0 = 1500
        c.rect(sx0, slab_y - 120, sx0 + 420, slab_y, wall)
        c.fill([(sx0 - 20, slab_y - 120), (sx0 + 440, slab_y - 120), (sx0 + 400, slab_y - 160), (sx0 + 20, slab_y - 160)], roof)
        for i in range(4):
            wx = sx0 + 30 + i * 100
            lit = alive or i == 2
            col = (250, 190, 100) if alive else ((120, 98, 56) if lit else (14, 18, 20))
            c.rect(wx, slab_y - 92, wx + 58, slab_y - 30, col)
            c.rect(wx + 28, slab_y - 92, wx + 31, slab_y - 30, wall)
        # distant lamp posts
        for lx in (620, 1200, 2200):
            c.rect(lx - 3, slab_y - 130, lx + 3, slab_y, (16, 20, 20) if not alive else (60, 46, 36))
            c.rect(lx - 14, slab_y - 134, lx + 14, slab_y - 128, (16, 20, 20))
            c.circle(lx, slab_y - 120, 7, (255, 210, 140) if alive else (150, 120, 70), 1.0)
        # benches / sign
        c.rect(300, slab_y - 20, 380, slab_y - 14, (30, 28, 24))
        # alive: bunting
        if alive:
            for x in range(60, P - 300, 300):
                pts = [(x + i * 10, slab_y - 128 + 10 * math.sin(i / 30.0 * math.pi)) for i in range(31)]
                c.polyline(pts, (240, 220, 180), 1)
                for i in range(0, 30, 3):
                    c.fill([(pts[i][0], pts[i][1]), (pts[i][0] + 9, pts[i][1] + 1), (pts[i][0] + 4, pts[i][1] + 14)], [(220, 120, 110), (240, 200, 120), (130, 180, 170)][i // 3 % 3])
        c.haze(FOG if not alive else FOGC_WARM, 0.45 if not alive else 0.25, 0.55 if not alive else 0.3)
        self.far_lamps = [620, 1200, 2200]
        return c.layer(P, -600, 560 - 60)

    def _mid(self):
        P, hh = self.MID_P, 320
        c = Cv(P, hh)
        base = 250
        # bushes / saplings
        for x in range(0, P, 70):
            r = 30 + 40 * hash01(x, 3)
            col = mix((30, 40, 34), (44, 58, 44), hash01(x, 4))
            for j in range(3):
                c.ellipse(x + (j - 1) * r * 0.6, base - r * 0.3 * j % 18, r, r * 0.7, col)
        c.rect(0, base + 10, P, hh, (30, 36, 32))
        # telegraph poles + sagging wires
        poles = [700, 2200]
        for px in poles:
            c.rect(px - 5, base - 250, px + 5, base + 10, (24, 20, 18))
            c.rect(px - 40, base - 240, px + 40, base - 232, (24, 20, 18))
            c.rect(px - 30, base - 214, px + 30, base - 208, (24, 20, 18))
        for (a, b) in ((700, 2200), (2200, 3700)):
            for dy in (-236, -211):
                for off in (0, -P):
                    pts = [(x + off, base + dy + 48 * (1 - ((x - (a + b) / 2) / ((b - a) / 2)) ** 2) * -1 + 48) for x in range(a, b + 1, 30)]
                    pts = [(x, y) for x, y in pts]
                    c.polyline([p for p in pts if -50 < p[0] < P + 50], (20, 26, 26), 1)
        # signal post
        sx = 1400
        c.rect(sx - 4, base - 190, sx + 4, base + 10, (22, 22, 22))
        c.rect(sx - 28, base - 200, sx + 28, base - 160, (18, 18, 18))
        c.circle(sx, base - 180, 10, (120, 30, 26))
        c.haze(FOG, 0.28, 0.5)
        self.signal_x = 1400
        return c.layer(P, -1500, 520)

    def _track(self):
        P, hh = self.TRK_P, 80
        c = Cv(P, hh)
        y0 = 862 - 855  # rail top inside tile
        # ballast
        c.rect(0, y0 + 8, P, hh, (58, 54, 46))
        n = fbm(hh, P // 2, 6, 3, 21)
        nn = cv2.resize(n, (P, hh))
        # sleepers
        for x in range(10, P, 130):
            c.fill([(x, y0 + 10), (x + 96, y0 + 10), (x + 100, y0 + 30), (x - 4, y0 + 30)], (46, 36, 30))
            c.fill([(x, y0 + 10), (x + 96, y0 + 10), (x + 97, y0 + 14), (x, y0 + 14)], (84, 70, 56))
        # rails (side-on: head + web)
        c.rect(0, y0, P, y0 + 7, (116, 112, 106))
        c.rect(0, y0, P, y0 + 2, (186, 182, 170))
        c.rect(0, y0 + 7, P, y0 + 12, (50, 40, 34))
        # chairs
        for x in range(20, P, 130):
            c.rect(x + 40, y0 + 6, x + 56, y0 + 14, (60, 50, 44))
        # gravel speckle
        rgb = c.rgb.astype(np.float32)
        rgb[y0 + 12:] *= (0.7 + 0.6 * nn[y0 + 12:])[..., None]
        c.rgb = np.clip(rgb, 0, 255).astype(np.uint8)
        for i in range(500):
            gx, gy = hash01(i, 1) * P, y0 + 12 + hash01(i, 2) * (hh - y0 - 14)
            c.circle(gx, gy, 1 + 2 * hash01(i, 3), mix((40, 38, 34), (110, 104, 92), hash01(i, 4)), 0.8)
        # weeds
        for x in range(40, P, 190):
            for j in range(4):
                bx = x + j * 5
                c.fill([(bx - 1.5, y0 + 12), (bx + 1.5, y0 + 12), (bx + (j - 1.5) * 4, y0 - 12 - 10 * hash01(x + j, 5))], (60, 78, 44), 0.9)
        return c.layer(P, -600, 855)

    def _platform(self, alive):
        P, hh = self.PLAT_P, 520
        c = Cv(P, hh)
        top = (88, 88, 80) if not alive else (160, 140, 112)
        bot = (36, 36, 34) if not alive else (84, 66, 52)
        g = vgrad(hh - 5, P, top, bot, 0.7).astype(np.uint8)
        c.rgb[5:] = g
        c.m[5:] = 255
        nz = cv2.resize(fbm(hh // 4, P // 4, 12, 4, 31 + alive), (P, hh))
        rgb = c.rgb.astype(np.float32)
        rgb *= (0.78 + 0.4 * nz)[..., None] if not alive else (0.92 + 0.15 * nz)[..., None]
        c.rgb = np.clip(rgb, 0, 255).astype(np.uint8)
        # coping lip + safety line
        c.rect(0, 0, P, 12, (150, 148, 138) if not alive else (210, 196, 170))
        c.rect(0, 12, P, 20, (50, 48, 44) if not alive else (110, 92, 70))
        c.rect(0, 28, P, 40, (170, 156, 96) if not alive else (232, 206, 120), 0.45 if not alive else 0.9)
        # paving seams with perspective
        for i, y in enumerate([60, 105, 170, 260, 390]):
            c.line((0, y), (P, y), (24, 24, 22) if not alive else (110, 90, 70), 1 + i * 0.5, 0.5)
        for row, (ya, yb) in enumerate([(40, 60), (60, 105), (105, 170), (170, 260), (260, 390), (390, hh)]):
            step = 90 + row * 60
            for x in range(int(hash01(row, 3) * step), P, step):
                c.line((x, ya), (x + (x - 1200) * 0.0 + (x % 7) * 0.5 - 40 * (row + 1) * 0 , yb), (24, 24, 22) if not alive else (110, 90, 70), 1, 0.4)
        if not alive:
            # cracks + weeds
            for i in range(26):
                x = hash01(i, 9) * P
                y = 50 + hash01(i, 10) * 400
                pts = [(x, y)]
                for j in range(6):
                    pts.append((pts[-1][0] + (hash01(i * 7 + j, 1) - 0.4) * 60, pts[-1][1] + (hash01(i * 7 + j, 2) - 0.5) * 20))
                c.polyline(pts, (16, 16, 14), 1 + (y > 200))
                if hash01(i, 12) > 0.4:
                    for b in range(5):
                        bx = x + b * 3 - 6
                        c.fill([(bx - 2, y + 2), (bx + 2, y + 2), (bx + (b - 2) * 5, y - 14 - 22 * hash01(i + b, 4) * (1 + y / 300))], mix((50, 70, 40), (96, 120, 62), hash01(b, i)), 0.95)
            # puddles
            for i in range(9):
                x = hash01(i, 40) * P
                y = 100 + hash01(i, 41) * 360
                rx = 60 + 130 * hash01(i, 42) * (1 + y / 400)
                c.ellipse(x, y, rx, rx * 0.11, (72, 86, 90), 0.8)
                c.ellipse(x, y - 1, rx * 0.9, rx * 0.07, (110, 126, 128), 0.5)
            # leaves & debris
            for i in range(60):
                x, y = hash01(i, 50) * P, 40 + hash01(i, 51) * 460
                c.ellipse(x, y, 5 + 4 * hash01(i, 52), 2 + hash01(i, 53), mix((84, 70, 40), (60, 50, 30), hash01(i, 6)), 0.9)
        else:
            for i in range(30):
                x, y = hash01(i, 50) * P, 60 + hash01(i, 51) * 420
                c.ellipse(x, y, 40, 4, (255, 220, 160), 0.1)
        return c.layer(P, -600, 900)

    # ------------------------------------------------------------ draw
    def draw_back(self, img, cam, t, T, light, fogtex):
        """sky, hills, far platform, mid ground, tracks. T = 0 abandoned .. 1 alive"""
        img[:] = self.sky_img
        if T > 0:
            warm = np.array([40, 24, 8], np.float32) * T
            img[:] = np.clip(img.astype(np.float32) + warm * (np.linspace(0.1, 1.0, H)[:, None, None]), 0, 255).astype(np.uint8)
        self.layers['hills'].draw(img, cam, 0.12, ypar=0.15)
        ground_fog(img, fogtex, t, 540, 150, 0.55, FOG, 0.5)
        self.layers[('far', False)].draw(img, cam, 0.40, ypar=0.5)
        if T > 0.01:
            self.layers[('far', True)].draw(img, cam, 0.40, ypar=0.5, extra_a=T)
        ground_fog(img, fogtex, t * 0.8, 700, 150, 0.35, FOG, 0.6, 1)
        self.layers['mid'].draw(img, cam, 0.70, ypar=0.75)
        ground_fog(img, fogtex, t * 1.1, 800, 120, 0.22, FOG, 0.6, 2)
        self.layers['track'].draw(img, cam, 1.0)
        # lights on far lamps / signal
        for n in range(-4, 8):
            for lx in self.far_lamps:
                wx = -600 + n * self.FAR_P + lx + 600
                sx = cam.X(wx - 600 + 600, 0.40)
                sx = cam.X(-600 + n * self.FAR_P + lx, 0.40)
                if -200 < sx < W + 200:
                    sy = cam.Y(560 - 60 + 330 - 120, 0.5)
                    fl = 1.0 + 0.08 * math.sin(t * 7 + lx)
                    k = (0.22 + 0.9 * T) * fl
                    if int(lx / 600) % 2 == 1 and T < 0.5:
                        k *= 0.35 + 0.65 * (math.sin(t * 2.1 + lx) > 0.2)
                    light.glow(sx, sy, cam.S(110 + 150 * T), cam.S(110 + 150 * T), (255, 200, 130), k)
        for n in range(-2, 5):
            sx = cam.X(-1500 + n * self.MID_P + self.signal_x, 0.70)
            if -100 < sx < W + 100:
                light.glow(sx, cam.Y(520 + 250 - 180, 0.75), cam.S(40), cam.S(40), (255, 40, 30), 0.4 * (1 - T))

    def draw_platform(self, img, cam, T):
        self.layers[('plat', False)].draw(img, cam, 1.0)
        if T > 0.01:
            self.layers[('plat', True)].draw(img, cam, 1.0, extra_a=T)

    def draw_front(self, img, cam, t, T, light, clock_t, cols=True):
        """roof band, columns, lamps, clock, signs - dynamic architecture (parallax 1.35 / 1.0)"""
        z = cam.z
        # roof band
        P = 1.35
        top = cam.Y(-400, P)
        bot = cam.Y(42, P)
        col_roof = mix((20, 24, 22), (96, 70, 52), T)
        vgrad_rect(img, 0, top, W, bot, scale_col(col_roof, 0.7), col_roof)
        # rafters
        base_k = int(math.floor(cam.inv_x(-300, P) / 300.0))
        for k in range(base_k, base_k + int(W / (300 * z)) + 5):
            x = cam.X(k * 300 + 40, P)
            fill(img, [(x - 7 * z, top), (x + 7 * z, top), (x + 5 * z, bot), (x - 5 * z, bot)], scale_col(col_roof, 0.55))
        # facia board (ragged when abandoned)
        fb0, fb1 = cam.Y(42, P), cam.Y(80, P)
        facia = mix((46, 40, 34), (150, 100, 70), T)
        rect(img, 0, fb0, W, fb1, facia)
        rect(img, 0, fb0, W, fb0 + 3 * z, scale_col(facia, 1.5))
        if T < 1:
            for k in range(base_k * 3, base_k * 3 + int(W / (100 * z)) + 8):
                x = cam.X(k * 100 + hash01(k, 3) * 50, P)
                if hash01(k, 5) > 0.55:
                    w_ = (14 + 30 * hash01(k, 6)) * z
                    fill(img, [(x, fb1 - 1), (x + w_, fb1 - 1), (x + w_ * 0.5, fb1 + (10 + 30 * hash01(k, 7)) * z * (1 - T))], facia, 1 - T)
        # columns
        if cols:
            c0 = int(math.floor((cam.inv_x(-200, P) - 530) / 1500.0))
            c1 = int(math.ceil((cam.inv_x(W + 200, P) - 530) / 1500.0))
            colc = mix((54, 62, 52), (110, 84, 62), T)
            for k in range(c0, c1 + 1):
                x = cam.X(530 + k * 1500, P)
                yb = cam.Y(1040, P)
                w_ = 32 * z
                fill(img, [(x - w_, yb), (x - w_ * 0.8, fb1), (x + w_ * 0.8, fb1), (x + w_, yb)], colc)
                fill(img, [(x + w_ * 0.1, yb), (x + w_ * 0.1, fb1), (x + w_ * 0.8, fb1), (x + w_, yb)], scale_col(colc, 0.6), 0.7)
                rect(img, x - w_ * 1.5, yb - 50 * z, x + w_ * 1.5, yb, scale_col(colc, 0.6))
                rect(img, x - w_ * 1.3, yb - 62 * z, x + w_ * 1.3, yb - 50 * z, scale_col(colc, 0.85))
                # bracket
                fill(img, [(x - w_ * 0.8, fb1), (x - w_ * 3.6, fb1), (x - w_ * 0.8, fb1 + 130 * z)], scale_col(colc, 0.8))
                fill(img, [(x + w_ * 0.8, fb1), (x + w_ * 3.6, fb1), (x + w_ * 0.8, fb1 + 130 * z)], scale_col(colc, 0.8))
                # rust streaks / peeling
                if T < 1:
                    for j in range(6):
                        yy = fb1 + (yb - fb1) * (0.15 + 0.7 * hash01(k * 9 + j, 3))
                        rect(img, x - w_ * 0.6 + w_ * 1.2 * hash01(k + j, 8), yy, x - w_ * 0.4 + w_ * 1.2 * hash01(k + j, 8), yy + 70 * z, (92, 58, 36), 0.45 * (1 - T))
        # hanging lamps (parallax 1.2)
        Pl = 1.2
        l0 = int(math.floor((cam.inv_x(-200, Pl) - 150) / 1500.0))
        l1 = int(math.ceil((cam.inv_x(W + 200, Pl) - 150) / 1500.0))
        for k in range(l0 - 1, l1 + 1):
            for dx in (0, 750):
                kk = k * 2 + (1 if dx else 0)
                x = cam.X(150 + k * 1500 + dx, Pl)
                y0 = cam.Y(60, Pl)
                y1 = cam.Y(300 + 20 * math.sin(t * 0.6 + kk), Pl)
                dead = hash01(kk, 77) > 0.62 and T < 0.5
                line(img, (x, y0), (x, y1), (14, 14, 14), max(1.0, 2 * z))
                fill(img, [(x - 10 * z, y1), (x + 10 * z, y1), (x + 34 * z, y1 + 30 * z), (x - 34 * z, y1 + 30 * z)], mix((30, 40, 34), (110, 80, 50), T))
                fl = 1 + 0.12 * math.sin(t * 9 + kk * 3) + (0.25 * math.sin(t * 31 + kk) if hash01(kk, 8) > 0.5 else 0)
                if dead:
                    k_ = 0.0
                else:
                    k_ = (0.5 + 0.9 * T) * fl
                    if T < 0.5 and hash01(kk, 9) > 0.6:
                        k_ *= 0.5 + 0.5 * (math.sin(t * 3 + kk * 5) > -0.3)
                if k_ > 0:
                    circle(img, x, y1 + 30 * z, 7 * z, (255, 226, 170))
                    light.glow(x, y1 + 36 * z, 360 * z, 260 * z, (255, 200, 130), 0.5 * k_)
                    light.glow(x, y1 + 36 * z, 80 * z, 80 * z, (255, 230, 190), 0.6 * k_)
                    light.glow(x, cam.Y(1010, 1.0), 300 * z, 46 * z, (255, 200, 130), 0.55 * k_)
                    # wet-floor reflection streak
                    light.glow(x, cam.Y(1040, 1.0), 40 * z, 90 * z, (255, 210, 150), 0.25 * k_)
        # clock (parallax 1.0) hanging from the roof beam
        for cxw in self.clock_xs:
            self.draw_clock_assembly(img, cam, t, T, clock_t, light, cxw)

    clock_xs = [60]
    clock_y = 300

    def draw_clock_assembly(self, img, cam, t, T, clock_t, light, cxw):
        z = cam.z
        x, y = cam.X(cxw, 1.0), cam.Y(self.clock_y, 1.0)
        top = cam.Y(42, 1.35)
        sway = math.sin(t * 0.8) * 1.4 * (1 - T * 0.7) * z
        line(img, (x - 16 * z, top), (x - 16 * z, y - 70 * z), (20, 22, 20), max(1.0, 4 * z))
        line(img, (x + 16 * z, top), (x + 16 * z, y - 70 * z), (20, 22, 20), max(1.0, 4 * z))
        rect(img, x - 40 * z, y - 96 * z, x + 40 * z, y - 82 * z, (22, 24, 22))
        draw_clock(img, x + sway, y, 78 * z, clock_t, T, t)
        light.glow(x, y, 160 * z, 160 * z, (255, 214, 150), 0.12 + 0.35 * T)
        # hanging sign (abandoned, swaying) to the right
        sx = cam.X(cxw + 480, 1.0)
        sy = cam.Y(330, 1.0)
        a = math.sin(t * 1.1) * 0.05 * (1 - T)
        pts = [(sx - 100 * z, sy - 40 * z), (sx + 100 * z, sy - 40 * z), (sx + 100 * z, sy + 40 * z), (sx - 100 * z, sy + 40 * z)]
        c, s_ = math.cos(a), math.sin(a)
        top2 = cam.Y(42, 1.35)
        pts = [(sx + (px - sx) * c - (py - sy) * s_, sy + (px - sx) * s_ + (py - sy) * c) for px, py in pts]
        line(img, (sx - 80 * z, top2), pts[0], (18, 18, 18), max(1.0, 3 * z))
        line(img, (sx + 80 * z, top2), pts[1], (18, 18, 18), max(1.0, 3 * z))
        fill(img, pts, mix((38, 58, 48), (60, 100, 78), T))
        fill(img, [(p[0] + 0, p[1]) for p in pts], (20, 24, 22), 0.0)
        for i in range(4):
            line(img, ((pts[0][0] * (1 - 0.05 * i)), pts[0][1] + (10 + i * 0) * z), pts[1], (0, 0, 0), 0, 0) if False else None
        cv2.putText(img, "HOLLOWMERE", (int(sx - 86 * z), int(sy + 8 * z)), cv2.FONT_HERSHEY_DUPLEX, 0.0125 * 100 * z * 0.64 / 1.0, scale_col(mix((140, 150, 130), (240, 230, 200), T), 1.0), max(1, int(2 * z)), cv2.LINE_AA)
        polyline(img, pts + [pts[0]], (150, 130, 80), max(1.0, 2 * z))


def clock_state(t):
    """returns (hour_angle, minute_angle, second_angle or None, tick) in radians clockwise from 12"""
    if t < 51:
        mm = 59.0 + 0.0
        ss = None
    elif t < 53:
        mm = 59.0 + 0.6 * smooth(seg(t, 51, 53))
        ss = None
    else:
        mm = 60.0 if t >= 53.0 else 59.0
        ss = None
    return mm


def draw_clock(img, x, y, R, clock_t, T, t):
    """clock_t = minutes past 11:00 as float (59 -> 11:59, 60 -> 12:00). Second hand ticks when alive."""
    if R < 3:
        return
    circle(img, x, y, R * 1.12, (20, 22, 20))
    ring(img, x, y, R * 1.12, (126, 100, 52), max(1, R * 0.07))
    circle(img, x, y, R, mix((178, 170, 144), (232, 224, 196), T))
    circle(img, x, y, R * 0.94, mix((150, 142, 120), (222, 214, 184), T), 0.6)
    # stains
    if T < 1:
        ellipse(img, x + R * 0.3, y + R * 0.4, R * 0.5, R * 0.3, (100, 90, 70), 0.25 * (1 - T))
    for i in range(12):
        a = i * math.pi / 6
        r0, r1 = R * (0.8 if i % 3 else 0.72), R * 0.92
        line(img, (x + math.sin(a) * r0, y - math.cos(a) * r0), (x + math.sin(a) * r1, y - math.cos(a) * r1), (30, 26, 22), max(1.0, R * (0.045 if i % 3 else 0.07)))
    tot = 11 * 60 + clock_t
    ma = (clock_t % 60) / 60.0 * 2 * math.pi
    ha = (tot % 720) / 720.0 * 2 * math.pi
    shake = math.sin(t * 40) * 0.002 if T < 0.1 else 0
    line(img, (x, y), (x + math.sin(ha) * R * 0.5, y - math.cos(ha) * R * 0.5), (24, 20, 18), max(1.5, R * 0.09))
    line(img, (x, y), (x + math.sin(ma + shake) * R * 0.78, y - math.cos(ma + shake) * R * 0.78), (24, 20, 18), max(1.0, R * 0.06))
    if T > 0.3:
        sa = (math.floor(t * 1.0) % 60) / 60.0 * 2 * math.pi + math.sin(max(0, (t % 1.0)) * 40) * 0.01 * (1 - smooth(seg(t % 1.0, 0, 0.2)))
        line(img, (x, y), (x + math.sin(sa) * R * 0.86, y - math.cos(sa) * R * 0.86), (150, 40, 36), max(1.0, R * 0.025))
    circle(img, x, y, R * 0.06, (126, 100, 52))
    # glass glint
    ellipse(img, x - R * 0.35, y - R * 0.4, R * 0.3, R * 0.12, (255, 255, 255), 0.12, -35)


_FT = {}


def ground_fog(img, tex, t, ybase, spread, dens, col, noise, layer=0):
    a, b = tex.sample(t * 0.6 + layer * 40, 10 + layer * 3, -17)
    n = (a * 0.6 + b * 0.4) if layer % 2 == 0 else (b * 0.6 + a * 0.4)
    ys = (np.arange(tex.h, dtype=np.float32) * 4.0)
    prof = np.exp(-((ys - ybase) / spread) ** 2)[:, None]
    al = prof * dens * (1 - noise + noise * 2 * n)
    apply_fog(img, np.clip(al, 0, 0.95), col)
