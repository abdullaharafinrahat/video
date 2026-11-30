"""windows.py - reusable procedural miniature-scene system for the carriage windows.
Every scene is an independent animated mini-world drawn in a 300x240 design space and scaled by k."""
import math
import numpy as np
import cv2
from core import *
from core import _sprite
import figures as fg

DW, DH = 300, 240


def Q(pts, k, ox=0.0, oy=0.0):
    return [(x * k + ox, y * k + oy) for x, y in pts]


def radial(img, cx, cy, r, col, st=1.0, ry=None):
    ry = r if ry is None else ry
    h, w = img.shape[:2]
    x0, x1 = int(max(0, cx - r)), int(min(w, cx + r))
    y0, y1 = int(max(0, cy - ry)), int(min(h, cy + ry))
    if x1 <= x0 or y1 <= y0:
        return
    spr = cv2.resize(_sprite(64, 1.8), (max(2, int(2 * r)), max(2, int(2 * ry))), interpolation=cv2.INTER_LINEAR)
    ox, oy = int(cx - r), int(cy - ry)
    part = spr[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    part = part[:y1 - y0, :x1 - x0]
    roi = img[y0:y0 + part.shape[0], x0:x0 + part.shape[1]].astype(np.float32)
    roi += part[..., None] * np.array(col, np.float32) * st
    img[y0:y0 + part.shape[0], x0:x0 + part.shape[1]] = np.clip(roi, 0, 255).astype(np.uint8)


def new_canvas(w, h, top, bot):
    return vgrad(h, w, top, bot).astype(np.uint8)


# ================================================================= 1. SUMMER GARDEN
def summer(t, w, h, par=0.0, ctx=None):
    k = w / DW
    img = new_canvas(w, h, (122, 170, 206), (252, 226, 168))
    radial(img, 232 * k + par * 2 * k, 46 * k, 90 * k, (255, 230, 150), 0.9)
    circle(img, 232 * k + par * 2 * k, 46 * k, 15 * k, (255, 246, 214))
    # clouds
    for i in range(3):
        cx = ((t * (2.0 + i) + i * 110) % 380) - 40
        ellipse(img, cx * k, (30 + i * 16) * k, 34 * k, 8 * k, (255, 244, 226), 0.55)
        ellipse(img, (cx + 14) * k, (26 + i * 16) * k, 22 * k, 7 * k, (255, 250, 238), 0.5)
    # hills
    for j, (col, base, amp) in enumerate([((150, 176, 140), 120, 16), ((118, 154, 96), 138, 12)]):
        pts = [(0, DH)]
        for x in range(0, DW + 10, 10):
            pts.append((x + par * (3 - j) * 1.0, base + amp * math.sin(x * 0.03 + j * 2) + 6 * math.sin(x * 0.011)))
        pts.append((DW + 10, DH))
        fill(img, Q(pts, k), col)
    # farmhouse
    hx, hy = 60 + par * 3, 136
    fill(img, Q([(hx, hy), (hx + 36, hy), (hx + 36, hy - 22), (hx, hy - 22)], k), (236, 214, 176))
    fill(img, Q([(hx - 5, hy - 22), (hx + 18, hy - 40), (hx + 41, hy - 22)], k), (166, 88, 66))
    fill(img, Q([(hx + 6, hy), (hx + 14, hy), (hx + 14, hy - 12), (hx + 6, hy - 12)], k), (110, 76, 56))
    fill(img, Q([(hx + 22, hy - 8), (hx + 30, hy - 8), (hx + 30, hy - 16), (hx + 22, hy - 16)], k), (250, 226, 150))
    # meadow
    img[int(150 * k):] = vgrad(h - int(150 * k), w, (138, 176, 84), (84, 126, 56)).astype(np.uint8)
    # fence
    for x in range(-10, 330, 22):
        xx = x + par * 2
        rect(img, xx * k, 146 * k, (xx + 3) * k, 166 * k, (240, 230, 206))
    rect(img, 0, 151 * k, w, 154 * k, (240, 230, 206))
    rect(img, 0, 159 * k, w, 162 * k, (232, 222, 198))
    # big tree (left) swaying
    sway = math.sin(t * 1.1) * 2.5
    tx = 238 + par * 4
    fill(img, Q([(tx - 5, 176), (tx + 5, 176), (tx + 3, 104), (tx - 3, 104)], k), (92, 66, 44))
    for i, (ox, oy, rr, col) in enumerate([(-16, 92, 22, (84, 134, 70)), (14, 90, 24, (96, 148, 76)), (0, 72, 26, (108, 160, 84)),
                                           (-6, 98, 20, (72, 120, 62)), (20, 74, 16, (120, 170, 92))]):
        s_ = sway * (0.4 + (1 - oy / 100.0)) + math.sin(t * 2.3 + i) * 0.8
        circle(img, (tx + ox + s_) * k, oy * k, rr * k, col)
    for i in range(10):
        a = hash01(i, 5) * 6.28
        circle(img, (tx + math.cos(a) * 24 + sway * 0.8 + math.sin(t * 2 + i)) * k, (84 + math.sin(a) * 14) * k, 3 * k, (150, 196, 108), 0.6)
    # dappled light
    for i in range(8):
        dx = 150 + 20 * math.sin(t * 0.8 + i) + i * 12
        ellipse(img, dx * k, (182 + (i % 3) * 8) * k, 9 * k, 3 * k, (255, 240, 170), 0.18)
    # foreground grass blades (wind)
    for i in range(46):
        bx = (i * 7.3) % 310 - 5
        bh = 10 + 10 * hash01(i, 2)
        sw = math.sin(t * 2.2 + i * 0.7) * 3
        fill(img, Q([(bx - 1.4, 240), (bx + 1.4, 240), (bx + sw, 240 - bh - 8 - 10 * hash01(i, 3))], k),
             mix((70, 120, 52), (140, 178, 80), hash01(i, 9)))
    # running child
    cx = ((t * 38 + 10) % 420) - 60
    cy = 206
    ph = t * 11
    sc = 1.0
    ellipse(img, cx * k, (cy + 3) * k, 15 * k, 3 * k, (50, 90, 40), 0.4)
    bob = abs(math.sin(ph)) * 2.0
    for i in (0, 1):
        sw = math.sin(ph + math.pi * i)
        fill(img, Q([(cx - 2 + sw * 8 - 1.5, cy - 14 - bob), (cx - 2 + sw * 8 + 1.5, cy - 14 - bob), (cx + sw * 10 + 1.5, cy), (cx + sw * 10 - 2, cy)], k), (236, 190, 160))
        fill(img, Q([(cx + sw * 10 - 2.5, cy - 1), (cx + sw * 10 + 4, cy - 1), (cx + sw * 10 + 4, cy + 2), (cx + sw * 10 - 2.5, cy + 2)], k), (110, 76, 56))
    fill(img, Q([(cx - 6, cy - 14 - bob), (cx + 6, cy - 14 - bob), (cx + 4, cy - 24 - bob), (cx - 4, cy - 24 - bob)], k), (86, 116, 164))
    fill(img, Q([(cx - 5, cy - 24 - bob), (cx + 5, cy - 24 - bob), (cx + 6, cy - 36 - bob), (cx - 6, cy - 36 - bob)], k), (252, 244, 226))
    for i in (0, 1):
        sw = math.sin(ph + math.pi * i + 1.5)
        fill(img, Q([(cx - 1, cy - 34 - bob), (cx + 1, cy - 34 - bob), (cx + sw * 9 + 1, cy - 24 - bob - abs(sw) * 3), (cx + sw * 9 - 1, cy - 24 - bob - abs(sw) * 3)], k), (236, 190, 160))
    circle(img, (cx + 1) * k, (cy - 42 - bob) * k, 6 * k, (236, 190, 160))
    ellipse(img, (cx + 0) * k, (cy - 46 - bob) * k, 6.6 * k, 4.2 * k, (74, 52, 36))
    fill(img, Q([(cx - 6, cy - 44 - bob), (cx - 11 - math.sin(ph) * 2, cy - 42 - bob), (cx - 6, cy - 41 - bob)], k), (74, 52, 36))
    # butterfly
    bx = 130 + 60 * math.sin(t * 0.5)
    by = 130 + 18 * math.sin(t * 1.3)
    fl = abs(math.sin(t * 14))
    ellipse(img, (bx - 2.5) * k, by * k, 3 * k * (0.3 + fl), 2.2 * k, (255, 236, 200))
    ellipse(img, (bx + 2.5) * k, by * k, 3 * k * (0.3 + fl), 2.2 * k, (255, 236, 200))
    return img


# ================================================================= 2. FAMILY DINNER
def _seated(img, x, yt, sc, kind, t, k, ph):
    cols = {'dad': ((92, 112, 144), (60, 44, 34), 1.05), 'mum': ((176, 104, 76), (92, 54, 38), 0.98),
            'gran': ((146, 124, 152), (190, 186, 190), 0.92), 'kid': ((214, 180, 88), (80, 54, 36), 0.7)}
    body, hair, size = cols[kind]
    sc = sc * size
    nod = math.sin(t * 1.3 + ph) * 0.8
    talk = max(0, math.sin(t * 2.1 + ph * 3)) ** 2
    sx = x + math.sin(t * 0.9 + ph) * 1.0
    hy = yt - 62 * sc + nod
    # torso
    fill(img, Q([(sx - 21 * sc, yt - 4), (sx - 17 * sc, yt - 40 * sc), (sx + 17 * sc, yt - 40 * sc), (sx + 21 * sc, yt - 4)], k), body)
    fill(img, Q([(sx - 3 * sc, yt - 40 * sc), (sx + 17 * sc, yt - 40 * sc), (sx + 21 * sc, yt - 4), (sx + 6 * sc, yt - 4)], k), tuple(int(c * 0.78) for c in body))
    # neck, head
    rect(img, (sx - 3.5 * sc) * k, (hy + 8 * sc) * k, (sx + 3.5 * sc) * k, (yt - 38 * sc) * k, (222, 176, 144))
    ellipse(img, sx * k, hy * k, 11 * sc * k, 12.5 * sc * k, (232, 188, 154))
    if kind == 'gran':
        ellipse(img, sx * k, (hy - 5 * sc) * k, 12 * sc * k, 9 * sc * k, hair)
        circle(img, sx * k, (hy - 15 * sc) * k, 5 * sc * k, hair)
    elif kind == 'mum':
        ellipse(img, sx * k, (hy - 4 * sc) * k, 12.5 * sc * k, 10 * sc * k, hair)
        fill(img, Q([(sx - 12 * sc, hy - 2 * sc), (sx - 14 * sc, hy + 16 * sc), (sx - 8 * sc, hy + 14 * sc)], k), hair)
    elif kind == 'dad':
        ellipse(img, sx * k, (hy - 6 * sc) * k, 11.5 * sc * k, 7 * sc * k, hair)
    else:
        ellipse(img, sx * k, (hy - 6 * sc) * k, 11.5 * sc * k, 7.5 * sc * k, hair)
        fill(img, Q([(sx - 10 * sc, hy - 8 * sc), (sx - 14 * sc, hy - 4 * sc), (sx - 8 * sc, hy - 2 * sc)], k), hair)
    for ex in (-4.5, 4.5):
        circle(img, (sx + ex * sc) * k, (hy + 0.5 * sc) * k, max(1, 1.1 * sc * k), (50, 34, 30))
    ellipse(img, sx * k, (hy + 6.5 * sc) * k, (2.2 + talk * 1.4) * sc * k, (0.9 + talk * 1.6) * sc * k, (150, 80, 74))
    # arms/hands on the table
    lift = max(0, math.sin(t * 0.8 + ph * 2)) ** 2
    for sg in (-1, 1):
        hx_ = sx + sg * (15 * sc - (lift * 9 * sc if sg == 1 else 0))
        hy_ = yt + 2 - (lift * 36 * sc if sg == 1 else 0)
        capsule(img, (sx + sg * 17 * sc * k / k, yt - 36 * sc), (hx_, hy_), 4.2 * sc * k / k * 1.0, 3.4 * sc, body) if False else None
        p1 = ((sx + sg * 17 * sc) * k, (yt - 36 * sc) * k)
        p2 = (hx_ * k, hy_ * k)
        fg.capsule(img, p1, p2, 4.4 * sc * k, 3.4 * sc * k, body)
        circle(img, hx_ * k, hy_ * k, 3.2 * sc * k, (232, 188, 154))


def dinner(t, w, h, par=0.0, ctx=None):
    k = w / DW
    img = new_canvas(w, h, (150, 100, 84), (96, 62, 52))
    # wallpaper stripes
    for x in range(0, DW, 14):
        rect(img, (x + par * 2) * k, 0, (x + 5 + par * 2) * k, 160 * k, (158, 108, 90), 0.5)
    rect(img, 0, 132 * k, w, 142 * k, (92, 58, 44))  # rail
    rect(img, 0, 142 * k, w, 170 * k, (110, 70, 52))  # wainscot
    # window with dusk
    wx = 28 + par * 4
    rect(img, wx * k, 30 * k, (wx + 50) * k, 108 * k, (70, 90, 130))
    img[int(30 * k):int(70 * k), int(wx * k):int((wx + 50) * k)] = vgrad(int(70 * k) - int(30 * k), int((wx + 50) * k) - int(wx * k), (52, 66, 108), (214, 150, 108)).astype(np.uint8)
    for i in range(3):
        circle(img, (wx + 12 + i * 15) * k, (88 + 3 * math.sin(t + i)) * k, 9 * k, (50, 62, 60))
    rect(img, (wx + 24) * k, 30 * k, (wx + 26) * k, 108 * k, (214, 190, 150))
    rect(img, wx * k, 68 * k, (wx + 50) * k, 70 * k, (214, 190, 150))
    fill(img, Q([(wx - 8, 24), (wx + 8, 24), (wx + 10, 112), (wx - 10, 112)], k), (150, 70, 70))
    fill(img, Q([(wx + 42, 24), (wx + 58, 24), (wx + 60, 112), (wx + 40, 112)], k), (150, 70, 70))
    # picture frame
    rect(img, 190 * k, 40 * k, 232 * k, 74 * k, (88, 60, 36))
    rect(img, 194 * k, 44 * k, 228 * k, 70 * k, (176, 150, 112))
    ellipse(img, 211 * k, 58 * k, 8 * k, 10 * k, (110, 90, 70))
    # lamp glow
    fl = 1 + 0.03 * math.sin(t * 9) + 0.02 * math.sin(t * 23)
    radial(img, 150 * k, 74 * k, 190 * k, (255, 190, 104), 0.5 * fl, 150 * k)
    # people (back row)
    for x, kind, ph in [(62, 'gran', 0.3), (124, 'mum', 1.7), (184, 'dad', 3.1), (240, 'kid', 4.4)]:
        _seated(img, x + par * 2, 150, 1.0, kind, t, k, ph)
    # table + cloth
    fill(img, Q([(10, 150), (290, 150), (302, 178), (-2, 178)], k), (226, 210, 178))
    fill(img, Q([(-2, 178), (302, 178), (306, 240), (-6, 240)], k), (196, 176, 146))
    for i in range(0, 300, 22):
        line(img, ((i + 5) * k, 178 * k), ((i + 1) * k, 240 * k), (178, 156, 126), max(1, k * 0.8), 0.5)
    # dishes
    for i, px in enumerate([50, 112, 170, 230]):
        ellipse(img, px * k, 164 * k, 17 * k, 5 * k, (240, 236, 224))
        ellipse(img, px * k, 163.5 * k, 11 * k, 3 * k, (222, 214, 196))
    ellipse(img, 150 * k, 162 * k, 14 * k, 4.5 * k, (104, 76, 52))
    fill(img, Q([(138, 162), (162, 162), (158, 148), (142, 148)], k), (200, 130, 70))
    for i in range(4):
        sx = 150 + 4 * math.sin(t * 1.5 + i * 1.7) * (0.3 + (t * 0.7 + i * 0.25) % 1.0)
        yy = 146 - ((t * 9 + i * 7) % 28)
        circle(img, sx * k, yy * k, (3 + (146 - yy) * 0.12) * k, (255, 240, 220), 0.12 * (1 - (146 - yy) / 28))
    # glasses
    for gx in (84, 200):
        fill(img, Q([(gx - 3, 158), (gx + 3, 158), (gx + 2, 168), (gx - 2, 168)], k), (230, 232, 236), 0.6)
    # lamp
    line(img, (150 * k, 0), (150 * k, 46 * k), (40, 30, 24), max(1, 1.2 * k))
    fill(img, Q([(138, 58), (162, 58), (154, 44), (146, 44)], k), (80, 90, 62))
    ellipse(img, 150 * k, 58 * k, 13 * k, 3 * k, (255, 224, 150))
    radial(img, 150 * k, 150 * k, 130 * k, (255, 200, 120), 0.18 * fl, 40 * k)
    return img


# ================================================================= 3. BIRTHDAY
def birthday(t, w, h, par=0.0, ctx=None):
    k = w / DW
    img = new_canvas(w, h, (62, 44, 58), (92, 62, 58))
    fl = 1 + 0.08 * math.sin(t * 13) + 0.05 * math.sin(t * 31 + 1)
    # bunting
    for row, (y0, amp) in enumerate([(14, 10), (34, 8)]):
        pts = [(x, y0 + amp * math.sin(x / 300.0 * math.pi) + math.sin(t * 1.2 + x * 0.05) * 1.2) for x in range(-10, 320, 8)]
        polyline(img, Q(pts, k), (200, 180, 150), max(1, k))
        for i in range(0, len(pts) - 1, 2):
            x0_, y0_ = pts[i]
            fill(img, Q([(x0_, y0_), (x0_ + 12, y0_ + 1), (x0_ + 6, y0_ + 14)], k),
                 [(214, 120, 120), (232, 196, 110), (130, 176, 170), (170, 140, 190)][(i + row) % 4])
    # balloons
    for i, (bx, col) in enumerate([(26, (200, 100, 100)), (270, (110, 160, 190)), (250, (226, 190, 100))]):
        by = 74 + 6 * math.sin(t * 0.9 + i * 2)
        line(img, ((bx + par) * k, (by + 18) * k), ((bx + par + math.sin(t + i) * 3) * k, 200 * k), (190, 180, 160), max(1, 0.7 * k))
        ellipse(img, (bx + par) * k, by * k, 14 * k, 18 * k, col)
        ellipse(img, (bx + par - 4) * k, (by - 7) * k, 3 * k, 5 * k, (255, 250, 240), 0.5)
    # table
    fill(img, Q([(-4, 170), (304, 170), (304, 240), (-4, 240)], k), (140, 102, 88))
    fill(img, Q([(-4, 170), (304, 170), (304, 178), (-4, 178)], k), (226, 204, 176))
    # child leaning in toward the candles
    cyc = (t / 6.0) % 1.0
    lean = smooth(seg(cyc, 0.1, 0.45)) * (1 - smooth(seg(cyc, 0.7, 0.95)))
    cx = 150 + par * 2
    hy = 96 + lean * 22
    hx = cx - lean * 4
    fill(img, Q([(cx - 40, 190), (cx - 32, 138 + lean * 12), (cx + 32, 138 + lean * 12), (cx + 40, 190)], k), (196, 148, 112))
    fill(img, Q([(cx - 2, 138 + lean * 12), (cx + 32, 138 + lean * 12), (cx + 40, 190), (cx + 4, 190)], k), (160, 114, 86))
    rect(img, (hx - 5) * k, (hy + 20) * k, (hx + 5) * k, (142 + lean * 12) * k, (230, 184, 150))
    ellipse(img, hx * k, hy * k, 24 * k, 27 * k, (238, 192, 158))
    ellipse(img, hx * k, (hy - 12) * k, 25 * k, 17 * k, (84, 56, 36))
    fill(img, Q([(hx - 22, hy - 10), (hx - 28, hy + 8), (hx - 20, hy + 2)], k), (84, 56, 36))
    for sg in (-1, 1):
        circle(img, (hx + sg * 9) * k, (hy + 2) * k, 3 * k, (46, 32, 28))
        circle(img, (hx + sg * 9 + 1) * k, (hy + 1) * k, 1 * k, (255, 255, 255), 0.7)
        ellipse(img, (hx + sg * 15) * k, (hy + 11) * k, 5 * k, 3 * k, (232, 136, 120), 0.45)
    ellipse(img, hx * k, (hy + 14) * k, (4 + lean * -1.5) * k, (2.2 + lean * 2.2) * k, (160, 80, 72))
    # party hat
    fill(img, Q([(hx - 12, hy - 22), (hx + 12, hy - 22), (hx + 2, hy - 56)], k), (110, 160, 180))
    for i in range(3):
        fill(img, Q([(hx - 9 + i * 5, hy - 26 - i * 9), (hx - 5 + i * 5, hy - 26 - i * 9), (hx + 1, hy - 34 - i * 9)], k), (240, 214, 120), 0.8)
    circle(img, (hx + 2) * k, (hy - 57) * k, 3 * k, (240, 130, 130))
    # parent clapping (left, back)
    clap = abs(math.sin(t * 5.5)) if int(t / 1.8) % 2 == 0 else 0.1
    fill(img, Q([(36, 190), (44, 130), (80, 130), (88, 190)], k), (112, 140, 150))
    ellipse(img, 62 * k, 108 * k, 15 * k, 17 * k, (222, 176, 144))
    ellipse(img, 62 * k, 98 * k, 16 * k, 11 * k, (58, 42, 36))
    for ex in (-5, 5):
        circle(img, (62 + ex) * k, 108 * k, 1.5 * k, (50, 34, 30))
    ellipse(img, 62 * k, 116 * k, 3 * k, 1.6 * k, (150, 80, 74))
    circle(img, (62 - 8 + clap * 8) * k, 150 * k, 4 * k, (222, 176, 144))
    circle(img, (62 + 8 - clap * 8) * k, 150 * k, 4 * k, (222, 176, 144))
    # cake (front)
    ellipse(img, 150 * k, 188 * k, 52 * k, 10 * k, (214, 196, 170))
    fill(img, Q([(112, 160), (188, 160), (192, 188), (108, 188)], k), (240, 214, 196))
    ellipse(img, 150 * k, 160 * k, 38 * k, 8 * k, (250, 230, 216))
    fill(img, Q([(124, 140), (176, 140), (180, 160), (120, 160)], k), (244, 190, 190))
    ellipse(img, 150 * k, 140 * k, 26 * k, 6 * k, (252, 238, 226))
    for i in range(7):
        circle(img, (116 + i * 11.5) * k, 168 * k, 3.2 * k, (206, 80, 84))
    for i in range(5):
        cx_ = 132 + i * 9
        rect(img, (cx_ - 1) * k, 124 * k, (cx_ + 1) * k, 140 * k, (240, 220, 160) if i % 2 else (160, 190, 220))
        fh = 7 + 1.8 * math.sin(t * 17 + i * 2.1) + 1.2 * math.sin(t * 29 + i)
        sw = math.sin(t * 11 + i * 1.3) * 1.2
        fill(img, Q([(cx_ - 2, 124), (cx_ + 2, 124), (cx_ + sw, 124 - fh)], k), (255, 200, 90))
        fill(img, Q([(cx_ - 1, 124), (cx_ + 1, 124), (cx_ + sw * 0.6, 124 - fh * 0.6)], k), (255, 244, 190))
    radial(img, 150 * k, 126 * k, 120 * k, (255, 170, 80), 0.32 * fl, 80 * k)
    return img


# ================================================================= 4. RAIN STREET
def rain(t, w, h, par=0.0, ctx=None):
    k = w / DW
    img = new_canvas(w, h, (58, 70, 92), (112, 120, 128))
    vpx, vpy = 150 + par * 3, 104
    # buildings both sides
    for side in (-1, 1):
        for i in range(4):
            xa = side * (30 + i * 52)
            xb = side * (30 + (i + 1) * 52)
            def pr(x, y, z):
                return vpx + (x) * (1.0 / (1 + z)) , vpy + y * (1.0 / (1 + z))
            z0, z1 = 0.15 + i * 0.55, 0.15 + (i + 1) * 0.55
            hh = 150 - i * 6
            x0 = vpx + side * 150 / (1 + z0 * 0.9) * 0.9
            x1 = vpx + side * 150 / (1 + z1 * 0.9) * 0.9
            ty0, ty1 = vpy - hh / (1 + z0), vpy - hh / (1 + z1)
            by0, by1 = vpy + 100 / (1 + z0), vpy + 100 / (1 + z1)
            col = [(72, 78, 92), (84, 80, 86), (66, 74, 84), (78, 72, 78)][i]
            fill(img, Q([(x0, ty0), (x1, ty1), (x1, by1), (x0, by0)], k), col)
            for r_ in range(3):
                for c_ in range(2):
                    u0, u1 = 0.15 + c_ * 0.45, 0.45 + c_ * 0.45
                    v0, v1 = 0.12 + r_ * 0.26, 0.28 + r_ * 0.26
                    X = lambda u: x0 + (x1 - x0) * u
                    Ytop = lambda u: ty0 + (ty1 - ty0) * u
                    Ybot = lambda u: by0 + (by1 - by0) * u
                    def pt(u, v):
                        return X(u), Ytop(u) + (Ybot(u) - Ytop(u)) * v
                    lit = hash01(i * 17 + r_ * 5 + c_ + (side + 2) * 11, 3) > 0.55
                    c = (240, 190, 110) if lit else (48, 56, 70)
                    fill(img, Q([pt(u0, v0), pt(u1, v0), pt(u1, v1), pt(u0, v1)], k), c)
                    if lit:
                        radial(img, *[v_ * k for v_ in pt((u0 + u1) / 2, (v0 + v1) / 2)], 14 * k / (1 + z0), (255, 190, 100), 0.25)
    # road
    fill(img, Q([(vpx - 5, vpy + 20), (vpx + 5, vpy + 20), (360, 240), (-60, 240)], k), (66, 72, 82))
    # reflections on wet road
    for i in range(18):
        u = hash01(i, 8)
        xx = vpx + (u - 0.5) * 260 * 0.9
        yy0 = vpy + 22
        col = (240, 190, 110) if hash01(i, 4) > 0.5 else (140, 160, 190)
        line(img, (((vpx + (xx - vpx) * 0.06)) * k, yy0 * k), (xx * k, 240 * k), col, max(1, k * 1.5), 0.10)
    # water running along the road (dashes flowing toward viewer)
    for i in range(14):
        u = hash01(i, 21)
        sp = 0.35 + hash01(i, 2) * 0.3
        v = (t * sp + hash01(i, 6)) % 1.0
        yy = vpy + 20 + 120 * v * v
        xx = vpx + (u - 0.5) * (30 + 330 * v * v)
        ln = 4 + 20 * v * v
        line(img, (xx * k, yy * k), ((xx + (xx - vpx) * 0.01 * ln) * k, (yy + ln) * k), (176, 194, 214), max(1, k * (0.5 + v * 1.5)), 0.3)
    # street lamp
    lx = 236 + par * 3
    line(img, (lx * k, 240 * k), (lx * k, 60 * k), (30, 34, 40), max(1, 3 * k))
    line(img, (lx * k, 60 * k), ((lx - 22) * k, 58 * k), (30, 34, 40), max(1, 2.4 * k))
    fl = 1 + 0.05 * math.sin(t * 7.3)
    circle(img, (lx - 22) * k, 62 * k, 5 * k, (255, 224, 160))
    radial(img, (lx - 22) * k, 64 * k, 90 * k, (255, 200, 130), 0.7 * fl)
    radial(img, (lx - 22) * k, 230 * k, 60 * k, (255, 200, 130), 0.3 * fl, 14 * k)
    # puddle ripples
    for i in range(7):
        ph = (t * 0.9 + hash01(i, 12) * 3) % 1.0
        px = 40 + hash01(i, 30) * 220
        py = 150 + hash01(i, 31) * 80
        rr = 3 + ph * 11
        for m in (1.0, 0.6):
            cv2.ellipse(img, (int(px * k), int(py * k)), (max(1, int(rr * k * m)), max(1, int(rr * k * m * 0.35))), 0, 0, 360,
                        (190, 205, 225), 1, cv2.LINE_AA)
    # person with umbrella walking
    px = 330 - ((t * 24 + 60) % 460)
    py = 214
    ph = t * 8
    # reflection
    ellipse(img, px * k, (py + 4) * k, 18 * k, 4 * k, (30, 36, 50), 0.4)
    for i in (0, 1):
        sw = math.sin(ph + math.pi * i) * 7
        fill(img, Q([(px - 2 + sw * 0.2, py - 30), (px + 2 + sw * 0.2, py - 30), (px + sw + 2, py), (px + sw - 2, py)], k), (40, 40, 48))
    fill(img, Q([(px - 9, py - 70), (px + 9, py - 70), (px + 12, py - 28), (px - 12, py - 28)], k), (116, 84, 70))
    fill(img, Q([(px - 3, py - 70), (px + 9, py - 70), (px + 12, py - 28), (px + 2, py - 28)], k), (86, 62, 52))
    circle(img, px * k, (py - 77) * k, 6 * k, (214, 170, 140))
    ellipse(img, px * k, (py - 80) * k, 6.5 * k, 4.5 * k, (50, 36, 30))
    line(img, (px * k, (py - 62) * k), ((px + 6) * k, (py - 98) * k), (40, 36, 36), max(1, 1.2 * k))
    pts = [((px + 6 + 28 * math.cos(a)), (py - 96 - 16 * math.sin(a))) for a in np.linspace(0, math.pi, 14)]
    fill(img, Q(pts, k), (130, 54, 60))
    for a in np.linspace(0.3, 2.8, 4):
        line(img, ((px + 6) * k, (py - 96) * k), ((px + 6 + 28 * math.cos(a)) * k, (py - 96 - 16 * math.sin(a)) * k), (90, 36, 42), max(1, 0.6 * k))
    # rain streaks (stateless)
    for i in range(110):
        sp = 1.4 + hash01(i, 1) * 1.1
        v = (t * sp + hash01(i, 2)) % 1.0
        x0 = hash01(i, 3) * 340 - 20
        y0 = -20 + v * 280
        a = 0.2 + 0.25 * hash01(i, 4)
        L = 9 + 9 * hash01(i, 5)
        line(img, (x0 * k, y0 * k), ((x0 - 2.2) * k, (y0 + L) * k), (200, 214, 232), max(1, 0.8 * k), a)
    return img


# ================================================================= 5. CHILDHOOD (the child in the compartment)
def child_compartment(t, w, h, par=0.0, ctx=None):
    """interior view: the younger version sits beside the window with a paper ticket, an empty seat next to him"""
    ctx = ctx or {}
    look = ctx.get('look', 0.0)
    smile = ctx.get('smile', 0.0)
    k = w / DW
    img = new_canvas(w, h, (120, 78, 46), (92, 56, 36))
    # wooden panels
    for x in range(0, DW, 30):
        rect(img, x * k, 0, (x + 1.5) * k, h, (70, 42, 26), 0.6)
    rect(img, 0, 150 * k, w, 156 * k, (170, 128, 74))
    # opposite window with streaking lights (the train moves through the night)
    wx0, wx1, wy0, wy1 = 164, 284, 28, 112
    rect(img, wx0 * k, wy0 * k, wx1 * k, wy1 * k, (30, 36, 54))
    sub = vgrad(int(wy1 * k) - int(wy0 * k), int(wx1 * k) - int(wx0 * k), (36, 44, 70), (96, 84, 84)).astype(np.uint8)
    img[int(wy0 * k):int(wy1 * k), int(wx0 * k):int(wx1 * k)] = sub
    for i in range(7):
        sp = 0.6 + hash01(i, 3) * 0.8
        x = wx1 - ((t * 60 * sp + i * 53) % 190)
        y = 50 + hash01(i, 9) * 55
        if wx0 < x < wx1 - 20:
            line(img, (x * k, y * k), ((x + 16) * k, y * k), (255, 214, 140), max(1, 1.5 * k), 0.8)
            radial(img, (x + 6) * k, y * k, 12 * k, (255, 200, 120), 0.35)
    rect(img, wx0 * k, wy0 * k, wx1 * k, (wy0 + 4) * k, (150, 110, 60))
    rect(img, wx0 * k, (wy1 - 4) * k, wx1 * k, (wy1 + 2) * k, (150, 110, 60))
    rect(img, wx0 * k, wy0 * k, (wx0 + 4) * k, wy1 * k, (150, 110, 60))
    rect(img, (wx1 - 4) * k, wy0 * k, wx1 * k, wy1 * k, (150, 110, 60))
    # luggage rack
    rect(img, 8 * k, 18 * k, 142 * k, 22 * k, (190, 150, 80))
    fill(img, Q([(40, 18), (86, 18), (86, 2), (40, 2)], k), (92, 62, 44))
    rect(img, 40 * k, 8 * k, 86 * k, 10 * k, (180, 140, 80))
    # lamp (brass) with glow
    fl = 1 + 0.02 * math.sin(t * 6)
    fill(img, Q([(112, 46), (130, 46), (126, 60), (116, 60)], k), (200, 160, 80))
    radial(img, 121 * k, 62 * k, 120 * k, (255, 196, 110), 0.5 * fl, 110 * k)
    # seats: burgundy velvet bench (left occupied, right empty)
    fill(img, Q([(-4, 238), (-4, 120), (118, 120), (118, 238)], k), (110, 40, 46))
    fill(img, Q([(-4, 170), (118, 170), (118, 240), (-4, 240)], k), (136, 52, 58))
    for sx in range(12, 118, 26):
        circle(img, sx * k, 144 * k, 1.8 * k, (210, 170, 90))
    # right seat (empty, beside the child)
    fill(img, Q([(128, 238), (128, 124), (292, 124), (292, 238)], k), (110, 40, 46))
    fill(img, Q([(128, 176), (292, 176), (292, 240), (128, 240)], k), (140, 54, 60))
    # seat cushion hollow (as if recently sat)
    ellipse(img, 200 * k, 184 * k, 44 * k, 6 * k, (100, 36, 42), 0.5)
    # child
    away = ctx.get('away', 0.0)
    if away > 0.001:
        base_img = img.copy()
    cx = ctx.get('cx', 62) + par * 2
    sit = 188
    bob = math.sin(t * 1.7) * 0.6
    # legs dangling
    for i in (0, 1):
        sw = math.sin(t * 1.4 + i * 2.2) * 2.5
        fill(img, Q([(cx - 14 + i * 16, sit - 2), (cx - 5 + i * 16, sit - 2), (cx - 5 + i * 16 + sw, sit + 40), (cx - 13 + i * 16 + sw, sit + 40)], k), (104, 106, 108))
        ellipse(img, (cx - 9 + i * 16 + sw) * k, (sit + 42) * k, 8 * k, 4 * k, (36, 30, 28))
    # torso with small coat
    fill(img, Q([(cx - 28, sit - 2), (cx - 22, sit - 60 + bob), (cx + 22, sit - 60 + bob), (cx + 28, sit - 2)], k), (88, 60, 42))
    fill(img, Q([(cx - 9, sit - 58 + bob), (cx + 9, sit - 58 + bob), (cx + 6, sit - 4), (cx - 6, sit - 4)], k), (150, 164, 126))
    fill(img, Q([(cx - 9, sit - 58 + bob), (cx - 2, sit - 56 + bob), (cx - 6, sit - 4), (cx - 11, sit - 4)], k), (60, 40, 28))
    fill(img, Q([(cx + 9, sit - 58 + bob), (cx + 2, sit - 56 + bob), (cx + 6, sit - 4), (cx + 11, sit - 4)], k), (60, 40, 28))
    # head (same facial system as the adult)
    yaw = lerp(0.12, 0.0, look)
    head_c = (cx + lerp(-1, 3, look), sit - 82 + bob)
    fg.draw_head(img, head_c[0] * k, head_c[1] * k, 21 * k, 1, yaw, lerp(0.22, 0.0, look),
                 {'brow': 0.1 * (1 - smile), 'mouth': -0.3 + smile * 1.5, 'gx': lerp(-0.3, 0.6, look), 'gy': lerp(0.7, 0.0, look)},
                 (1.0, 0.94, 0.86), t, 0.0, 'child', 1.0, None, blink=1.0 if (t % 3.7) < 0.12 else 0.0)
    # arms + ticket held in front of chest
    tkx, tky = cx + 2, sit - 34 + bob - (1 - look) * 0
    for sg in (-1, 1):
        fg.capsule(img, ((cx + sg * 20) * k, (sit - 54 + bob) * k), ((tkx + sg * 9) * k, (tky + 4) * k), 6 * k, 5 * k, (88, 60, 42))
    ang = math.radians(-6 + math.sin(t * 1.1) * 1.2)
    corners = [(-15, -8), (15, -8), (15, 8), (-15, 8)]
    pts = [(tkx + x * math.cos(ang) - y * math.sin(ang), tky + x * math.sin(ang) + y * math.cos(ang)) for x, y in corners]
    fill(img, Q(pts, k), (238, 226, 196))
    for i in range(3):
        a0 = (tkx - 10 + i * 0.0, tky - 3 + i * 4)
        line(img, (a0[0] * k, a0[1] * k), ((a0[0] + 16 - i * 4) * k, (a0[1] - 0.5) * k), (110, 80, 70), max(1, 0.9 * k), 0.8)
    for sg in (-1, 1):
        circle(img, (tkx + sg * 14) * k, (tky + 1) * k, 4 * k, (226, 180, 148))
    if away > 0.001:
        img = cv2.addWeighted(base_img, away, img, 1 - away, 0)
    # warm light vignette
    radial(img, 70 * k, 120 * k, 120 * k, (255, 190, 110), 0.18)
    return img


SCENES = {'summer': summer, 'dinner': dinner, 'birthday': birthday, 'rain': rain, 'child': child_compartment}
_cache = {}


def render_window(kind, t, w, h, par=0.0, ctx=None):
    w, h = int(max(8, w)), int(max(8, h))
    fnc = SCENES[kind]
    # design is 300x240; windows have a different aspect -> draw at design aspect then crop/fit
    dw = w
    dh = int(round(w * DH / DW))
    img = fnc(t, dw, dh, par, ctx)
    if dh != h:
        y0 = max(0, (dh - h) // 2)
        if dh > h:
            img = img[y0:y0 + h]
        else:
            img = cv2.resize(img, (w, h))
    return img


def glass(sub, t, par=0.0, strength=0.5):
    """glass reflection + inner shadow so windows read as portals rather than screens"""
    h, w = sub.shape[:2]
    f = sub.astype(np.float32)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    # diagonal reflective band drifting with camera parallax
    d = (x / w * 0.9 + y / h * 0.55) - (0.35 + par * 0.18)
    band = np.exp(-(d / 0.07) ** 2) * 0.16 + np.exp(-((d - 0.2) / 0.03) ** 2) * 0.08
    f += band[..., None] * 255 * strength
    # edge darkening
    ex = np.minimum(x, w - 1 - x) / (w * 0.5)
    ey = np.minimum(y, h - 1 - y) / (h * 0.5)
    e = np.clip(np.minimum(ex, ey) * 4.0, 0, 1)
    f *= (0.55 + 0.45 * e)[..., None]
    f += np.array([6, 10, 14], np.float32)
    return np.clip(f, 0, 255).astype(np.uint8)
