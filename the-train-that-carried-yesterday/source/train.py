"""train.py - vintage steam locomotive, tender and carriages (side view) + front view for the approach.
Local train coordinates: u = distance back from the front of the locomotive (px at zoom 1), heights above rail."""
import math
import numpy as np
import cv2
from core import *
import windows as wd
import figures as fg

RAIL_Y = 862.0
BURG = (104, 36, 44)
BURG_D = (70, 22, 30)
BURG_L = (146, 58, 62)
BRASS = (176, 140, 66)
BRASS_D = (112, 88, 40)
IRON = (38, 38, 42)
IRON_L = (84, 84, 90)

# ---- layout (u measured from loco front)
LOCO_LEN = 1300
TENDER = (1330, 1900)
CARS = [dict(u0=1960, u1=4060, wins=[(2300, 'summer'), (2780, 'dinner'), (3260, 'birthday'), (3740, 'rain')], doors=[(3990, 'rear')]),
        dict(u0=4120, u1=6220, wins=[(4680, 'child'), (5160, 'dinner'), (5640, 'summer')], doors=[(4250, 'front')])]
DOOR_U = 4250
CHILD_U = 4680
TRAIN_LEN = 6220
WIN_W, WIN_H = 250, 200
WIN_Y0 = 290  # bottom of the window above the rail is WIN_Y0, top = WIN_Y0 + WIN_H


class Ctx:
    def __init__(self, img, cam, light, t, xf, dist, door_open=0.0, child=None, steam=0.0, smoke_fn=None,
                 interior=1.0, tail=True, lamp=1.0, fog_fade=None):
        self.img, self.cam, self.light, self.t = img, cam, light, t
        self.xf, self.dist = xf, dist
        self.door_open = door_open
        self.child = child or {}
        self.steam = steam
        self.smoke_fn = smoke_fn
        self.interior = interior
        self.lamp = lamp

    def X(self, u):
        return self.cam.X(self.xf - u)

    def Y(self, h):
        return self.cam.Y(RAIL_Y - h)

    def S(self, v):
        return v * self.cam.z

    def pt(self, u, h):
        return self.X(u), self.Y(h)

    def visible(self, u0, u1, margin=60):
        a, b = self.X(u1), self.X(u0)
        return b > -margin and a < W + margin


def wheel(c, u, h, r, ang, spokes=10, rim=IRON_L, hub=BRASS, counter=False):
    img = c.img
    x, y = c.pt(u, h)
    R = c.S(r)
    if x + R < 0 or x - R > W:
        return (x, y)
    circle(img, x, y, R, (22, 22, 26))
    circle(img, x, y, R * 0.93, (44, 42, 46))
    ring(img, x, y, R * 0.93, rim, max(1, R * 0.07))
    circle(img, x, y, R * 0.80, (30, 30, 34))
    for i in range(spokes):
        a = ang + i * 2 * math.pi / spokes
        line(img, (x + math.cos(a) * R * 0.14, y + math.sin(a) * R * 0.14), (x + math.cos(a) * R * 0.82, y + math.sin(a) * R * 0.82),
             (70, 68, 72), max(1.0, R * 0.075))
    if counter:
        a = ang + math.pi
        fill(img, [(x + math.cos(a - 0.5) * R * 0.3, y + math.sin(a - 0.5) * R * 0.3), (x + math.cos(a - 0.5) * R * 0.85, y + math.sin(a - 0.5) * R * 0.85),
                   (x + math.cos(a + 0.5) * R * 0.85, y + math.sin(a + 0.5) * R * 0.85), (x + math.cos(a + 0.5) * R * 0.3, y + math.sin(a + 0.5) * R * 0.3)], (50, 48, 52))
    circle(img, x, y, R * 0.16, hub)
    circle(img, x, y, R * 0.07, BRASS_D)
    return (x, y)


def draw_loco(c):
    img, z, t = c.img, c.cam.z, c.t
    if not c.visible(0, TENDER[1]):
        return
    vib = math.sin(t * 38) * 0.6 * min(1.0, c.steam + 0.2) * z
    # ---- tender + cab + boiler (back to front)
    # tender
    u0, u1 = TENDER
    if c.visible(u0, u1):
        x0, x1 = c.X(u1), c.X(u0)
        y0, y1 = c.Y(330), c.Y(120)
        fill(img, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], BURG_D)
        fill(img, [(x0, y0), (x1, y0), (x1, y0 + (y1 - y0) * 0.18), (x0, y0 + (y1 - y0) * 0.18)], BURG_L, 0.35)
        fill(img, [(x0, y1 - (y1 - y0) * 0.25), (x1, y1 - (y1 - y0) * 0.25), (x1, y1), (x0, y1)], (30, 14, 18), 0.5)
        # coal heap
        pts = [(x0 + 12 * z, y0)]
        for i in range(14):
            fx = i / 13.0
            pts.append((x0 + 12 * z + (x1 - x0 - 24 * z) * fx, y0 - c.S(60 * math.sin(fx * math.pi) ** 0.7 + 12 * hash01(i, 4))))
        pts.append((x1 - 12 * z, y0))
        fill(img, pts, (24, 24, 26))
        for i in range(10):
            fx = hash01(i, 11)
            circle(img, x0 + (x1 - x0) * (0.1 + 0.8 * fx), y0 - c.S(18 + 22 * hash01(i, 12)), c.S(5), (56, 56, 60), 0.6)
        # brass plate and bands
        xm = (x0 + x1) / 2
        rect(img, xm - c.S(70), y0 + c.S(40), xm + c.S(70), y0 + c.S(80), BRASS_D)
        rect(img, xm - c.S(66), y0 + c.S(44), xm + c.S(66), y0 + c.S(76), (40, 24, 24))
        line(img, (x0, y0 + c.S(4)), (x1, y0 + c.S(4)), BRASS, max(1.0, c.S(3)))
        line(img, (x0, y1 - c.S(10)), (x1, y1 - c.S(10)), BRASS_D, max(1.0, c.S(3)))
        # tender bogies
    for uu in (1450, 1535, 1700, 1785):
        wheel(c, uu, 52, 52, c.dist / 52.0, 8)
    # cab
    ua, ub = 1000, 1340
    if c.visible(ua, ub):
        x0, x1 = c.X(ub), c.X(ua)
        fill(img, [(x0, c.Y(580)), (x1 + c.S(20), c.Y(580)), (x1 + c.S(20), c.Y(560)), (x1, c.Y(556)), (x1, c.Y(120)), (x0, c.Y(120))], BURG)
        fill(img, [(x0, c.Y(580)), (x1 + c.S(20), c.Y(580)), (x1 + c.S(20), c.Y(560)), (x0, c.Y(560))], (52, 50, 52))
        fill(img, [(x0, c.Y(556)), (x1, c.Y(556)), (x1, c.Y(520)), (x0, c.Y(520))], BURG_D, 0.5)
        # cab window w/ firebox glow
        wx0, wx1 = x0 + c.S(60), x1 - c.S(60)
        rect(img, wx0, c.Y(470), wx1, c.Y(300), BRASS)
        rect(img, wx0 + c.S(8), c.Y(462), wx1 - c.S(8), c.Y(308), (46, 24, 14))
        fl = 0.8 + 0.2 * math.sin(t * 17) + 0.1 * math.sin(t * 29)
        ellipse(img, (wx0 + wx1) / 2, c.Y(330), (wx1 - wx0) * 0.38, c.S(60), (230, 120, 50), 0.8 * fl)
        # driver silhouette
        fill(img, [((wx0 + wx1) / 2 - c.S(20), c.Y(310)), ((wx0 + wx1) / 2 - c.S(16), c.Y(400)), ((wx0 + wx1) / 2 + c.S(16), c.Y(400)), ((wx0 + wx1) / 2 + c.S(24), c.Y(310))], (28, 18, 16))
        circle(img, (wx0 + wx1) / 2, c.Y(420), c.S(17), (28, 18, 16))
        c.light.glow((wx0 + wx1) / 2, c.Y(330), c.S(180), c.S(120), (255, 130, 50), 0.35 * fl)
        line(img, (x0, c.Y(250)), (x1, c.Y(250)), BRASS_D, max(1.0, c.S(3)))
        rect(img, x0 + c.S(10), c.Y(200), x1 - c.S(10), c.Y(190), (20, 12, 12), 0.5)
        # nameplate
        rect(img, x0 + c.S(40), c.Y(240), x0 + c.S(190), c.Y(205), BRASS_D)
    # boiler
    ub0, ub1 = 130, 1010
    if c.visible(ub0, ub1):
        x0, x1 = c.X(ub1), c.X(ub0)
        yt, yb = c.Y(480), c.Y(180)
        fill(img, [(x0, yt), (x1, yt), (x1, yb), (x0, yb)], (40, 44, 42))
        fill(img, [(x0, yt), (x1, yt), (x1, yt + (yb - yt) * 0.22), (x0, yt + (yb - yt) * 0.22)], (88, 94, 90), 0.5)
        fill(img, [(x0, yt + (yb - yt) * 0.22), (x1, yt + (yb - yt) * 0.22), (x1, yt + (yb - yt) * 0.38), (x0, yt + (yb - yt) * 0.38)], (70, 76, 72), 0.25)
        fill(img, [(x0, yb - (yb - yt) * 0.3), (x1, yb - (yb - yt) * 0.3), (x1, yb), (x0, yb)], (14, 16, 16), 0.5)
        for um in (330, 560, 800):
            xb = c.X(um)
            rect(img, xb - c.S(9), yt, xb + c.S(9), yb, BRASS_D)
            rect(img, xb - c.S(9), yt, xb - c.S(5), yb, BRASS, 0.8)
        # domes
        xd = c.X(620)
        fill(img, [(xd - c.S(60), yt), (xd - c.S(44), yt - c.S(50)), (xd - c.S(10), yt - c.S(72)), (xd + c.S(10), yt - c.S(72)), (xd + c.S(44), yt - c.S(50)), (xd + c.S(60), yt)], BRASS)
        fill(img, [(xd - c.S(50), yt), (xd - c.S(38), yt - c.S(44)), (xd - c.S(8), yt - c.S(64)), (xd - c.S(8), yt)], (214, 178, 96), 0.45)
        xs = c.X(880)
        ellipse(img, xs, yt, c.S(38), c.S(46), BRASS_D)
        rect(img, xs - c.S(38), yt, xs + c.S(38), yt + 4, BRASS_D)
        # whistle
        xw = c.X(740)
        rect(img, xw - c.S(6), yt - c.S(40), xw + c.S(6), yt, BRASS)
        # handrail
        line(img, (c.X(930), c.Y(400)), (c.X(240), c.Y(400)), BRASS, max(1.0, c.S(3)), 0.9)
    # smokebox + stack + lamp
    sb0, sb1 = 10, 140
    if c.visible(sb0, sb1):
        x0, x1 = c.X(sb1), c.X(sb0)
        yt, yb = c.Y(490), c.Y(170)
        fill(img, [(x0, yt), (x1, yt), (x1 + c.S(4), c.Y(330)), (x1, yb), (x0, yb)], (26, 26, 28))
        fill(img, [(x0, yt), (x1, yt), (x1, yt + (yb - yt) * 0.2), (x0, yt + (yb - yt) * 0.2)], (80, 80, 86), 0.4)
        rect(img, x1 - c.S(10), yt, x1, yb, BRASS_D)
        xs = c.X(75)
        fill(img, [(xs - c.S(28), yt), (xs - c.S(34), yt - c.S(120)), (xs - c.S(52), yt - c.S(170)), (xs + c.S(52), yt - c.S(170)), (xs + c.S(34), yt - c.S(120)), (xs + c.S(28), yt)], (28, 26, 28))
        fill(img, [(xs - c.S(24), yt), (xs - c.S(30), yt - c.S(118)), (xs - c.S(12), yt - c.S(170)), (xs - c.S(12), yt)], (86, 84, 88), 0.35)
        rect(img, xs - c.S(56), yt - c.S(180), xs + c.S(56), yt - c.S(166), BRASS)
        # headlamp (large circular light housing)
        xl, yl = c.X(30), c.Y(560)
        fill(img, [(xl - c.S(22), yl + c.S(70)), (xl + c.S(8), yl + c.S(70)), (xl + c.S(8), yl - c.S(48) + c.S(0)), (xl - c.S(30), yl - c.S(48))], (22, 22, 24))
        ellipse(img, xl + c.S(6), yl + c.S(10), c.S(10), c.S(52), (255, 244, 210), 0.95 * c.lamp)
        ellipse(img, xl - c.S(6), yl + c.S(10), c.S(20), c.S(56), BRASS_D)
        ellipse(img, xl + c.S(4), yl + c.S(10), c.S(12), c.S(50), (255, 240, 200))
        c.light.glow(xl + c.S(30), yl + c.S(10), c.S(420), c.S(280), (255, 224, 160), 0.7 * c.lamp)
        c.light.glow(xl + c.S(30), yl + c.S(10), c.S(120), c.S(90), (255, 240, 200), 0.8 * c.lamp)
        # beam along the fog ahead
        c.light.poly([(xl + c.S(10), yl), (xl + c.S(900), yl - c.S(230)), (xl + c.S(900), yl + c.S(380)), (xl + c.S(10), yl + c.S(60))],
                     (255, 224, 160), 0.25 * c.lamp, blur=14)
    # pilot (cow catcher)
    xp = c.X(0)
    fill(img, [(xp, c.Y(30)), (xp - c.S(90), c.Y(170)), (xp - c.S(10), c.Y(170))], (34, 20, 24))
    for i in range(6):
        line(img, (xp - c.S(i * 14), c.Y(32 + i * 20)), (xp - c.S(i * 13 + 8), c.Y(168)), (110, 90, 70), max(1.0, c.S(3)))
    # buffer beam
    rect(img, c.X(60), c.Y(150), c.X(-6), c.Y(120), BURG)
    rect(img, c.X(-6), c.Y(150), c.X(-26), c.Y(138), BRASS)
    # running board + frame
    rect(img, c.X(1020), c.Y(195), c.X(8), c.Y(172), BURG_D)
    rect(img, c.X(1020), c.Y(176), c.X(8), c.Y(172), (14, 8, 10))
    # drivers
    th = c.dist / 105.0
    drivers = [(430, 105), (640, 105), (850, 105)]
    # splashers (arcs above wheels)
    for uu, hh in drivers:
        xs, ys = c.pt(uu, hh)
        R = c.S(105)
        if -200 < xs < W + 200:
            pts = [(xs + math.cos(a) * R * 1.14, ys + math.sin(a) * R * 1.14) for a in np.linspace(math.pi, 2 * math.pi, 14)]
            fill(img, pts + [(xs + R * 1.14, ys), (xs - R * 1.14, ys)], BURG_D)
            polyline(img, pts, BRASS, max(1.0, c.S(2.5)))
    # cylinder block
    rect(img, c.X(330), c.Y(165), c.X(120), c.Y(70), (30, 30, 34))
    rect(img, c.X(330), c.Y(165), c.X(120), c.Y(150), (80, 80, 86), 0.4)
    rect(img, c.X(120), c.Y(150), c.X(104), c.Y(86), BRASS_D)
    for uu, hh in drivers:
        wheel(c, uu, hh, 105, th, 12, counter=True)
    for uu in (125, 215):
        wheel(c, uu + 0, 52, 52, c.dist / 52.0, 8)
    # rods
    R = c.S(105) * 0.42
    pins = []
    for uu, hh in drivers:
        xs, ys = c.pt(uu, hh)
        pins.append((xs + math.cos(th) * R, ys + math.sin(th) * R, xs, ys))
    if pins[0][0] > -400 and pins[-1][0] < W + 600 or True:
        line(img, (pins[0][0], pins[0][1]), (pins[2][0], pins[2][1]), (150, 146, 138), max(2.0, c.S(9)))
        line(img, (pins[0][0], pins[0][1] - 1), (pins[2][0], pins[2][1] - 1), (210, 204, 190), max(1.0, c.S(2)), 0.8)
        # main rod to crosshead
        p = pins[2]
        yc = p[3]
        Lr = c.S(440)
        dy = p[1] - yc
        cxh = p[0] - math.sqrt(max(1.0, Lr * Lr - dy * dy)) * (-1)  # crosshead ahead (screen right)
        line(img, (p[0], p[1]), (cxh, yc), (160, 156, 148), max(2.0, c.S(11)))
        line(img, (p[0], p[1] - 2), (cxh, yc - 2), (225, 220, 205), max(1.0, c.S(2.5)), 0.8)
        # piston rod + guide bars
        cyl_x = c.X(330)
        line(img, (cxh, yc), (cyl_x + c.S(4), yc), (190, 186, 176), max(1.0, c.S(7)))
        rect(img, cyl_x - c.S(140), yc - c.S(16), cyl_x - c.S(4), yc - c.S(11), (110, 108, 108))
        rect(img, cyl_x - c.S(140), yc + c.S(11), cyl_x - c.S(4), yc + c.S(16), (110, 108, 108))
        rect(img, cxh - c.S(14), yc - c.S(16), cxh + c.S(14), yc + c.S(16), (90, 88, 90))
        for q in pins:
            circle(img, q[0], q[1], c.S(9), BRASS)
            circle(img, q[0], q[1], c.S(4), BRASS_D)
        # valve gear hint
        eccx, eccy = pins[1][2] - math.cos(th + 1.5) * R * 0.45, pins[1][3] + math.sin(th + 1.5) * R * 0.45
        line(img, (eccx, eccy), (c.X(150), c.Y(190)), (92, 90, 94), max(1.0, c.S(5)))
    # steam from cylinder cocks
    if c.steam > 0.05:
        for i in range(8):
            age = ((t * 1.6 + i / 8.0) % 1.0)
            x = c.X(200) - c.S(30 + age * 60) + c.S(math.sin(i * 7) * 10)
            y = c.Y(70) + c.S(age * 40)
            circle(img, x, y, c.S(10 + age * 40), (226, 228, 226), 0.28 * (1 - age) * c.steam)
    # smoke (stateless puffs)
    if c.smoke_fn is not None:
        c.smoke_fn(c)


def smoke_puffs(c, rate=7.0, wind=-26.0, rise=75.0, power=1.0, stack_u=75, stack_h=670):
    t = c.t
    img = c.img
    n_now = int(math.floor(t * rate))
    for j in range(22):
        k = n_now - j
        te = k / rate
        age = t - te
        if age < 0 or age > 3.4:
            continue
        # world position of the stack at emission time
        xw = c.world_front(te) - stack_u
        x = c.cam.X(xw + wind * age * 1.0 - 12 * age * age * 0)
        wob = math.sin(te * 3.1 + age * 1.3) * 10
        y = c.cam.Y(RAIL_Y - stack_h - rise * age * (1 - 0.12 * age) * power) + wob * c.cam.z
        r = c.cam.z * (12 + age * 40)
        life = age / 3.4
        a = 0.40 * (1 - life) ** 1.5 * min(1.0, age * 4)
        g = int(clamp(132 - life * 12 + 26 * hash01(k, 3), 0, 255))
        col = (g - 12, g - 6, g)
        for q in range(4):
            ox = (hash01(k * 4 + q, 5) - 0.5) * r * 1.1
            oy = (hash01(k * 4 + q, 6) - 0.5) * r * 0.8
            circle(img, x + ox, y + oy, r * (0.45 + 0.35 * hash01(k * 4 + q, 7)), col, a * 0.8)
        circle(img, x - r * 0.2, y - r * 0.25, r * 0.4, (g + 22, g + 24, g + 26), a * 0.35)


# ----------------------------------------------------------------- carriages
def _mask(w, h, rad):
    key = (w, h, int(rad))
    if key not in _M:
        m = np.zeros((h, w), np.uint8)
        cv2.rectangle(m, (int(rad), 0), (w - int(rad) - 1, h - 1), 255, -1)
        cv2.rectangle(m, (0, int(rad)), (w - 1, h - 1), 255, -1)
        cv2.circle(m, (int(rad), int(rad)), int(rad), 255, -1)
        cv2.circle(m, (w - int(rad) - 1, int(rad)), int(rad), 255, -1)
        _M[key] = cv2.GaussianBlur(m, (0, 0), 0.8)[..., None].astype(np.float32) / 255.0
    return _M[key]


_M = {}


def paste_window(c, uc, kind, extra_ctx=None, w_px=WIN_W, h_px=WIN_H, yb=WIN_Y0, shift_y=0.0):
    z = c.cam.z
    xc = c.X(uc)
    w, h = int(round(w_px * z)), int(round(h_px * z))
    x0 = int(round(xc - w / 2))
    y0 = int(round(c.Y(yb + h_px) + shift_y))
    if x0 + w < 0 or x0 > W or w < 8:
        return
    par = clamp((xc - 960) / 960.0, -1, 1)
    sub = wd.render_window(kind, c.t + hash01(int(uc), 1) * 7, w, h, par, extra_ctx)
    sub = wd.glass(sub, c.t, par, 0.7)
    m = _mask(w, h, 10 * z)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    roi = c.img[Y0:Y1, X0:X1].astype(np.float32)
    s = sub[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0].astype(np.float32)
    mm = m[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    c.img[Y0:Y1, X0:X1] = (roi * (1 - mm) + s * mm).astype(np.uint8)
    # spill of warm window light on the ground / fog
    c.light.glow(xc, c.Y(40), c.S(260), c.S(110), (255, 170, 90), 0.20 * c.interior)
    c.light.glow(xc, c.Y(yb + h_px / 2), c.S(300), c.S(240), (255, 190, 110), 0.07 * c.interior)


def draw_carriage(c, car):
    img, z = c.img, c.cam.z
    u0, u1 = car['u0'], car['u1']
    if not c.visible(u0, u1):
        return
    xa, xb = c.X(u1), c.X(u0)
    ybot, ytop = c.Y(110), c.Y(535)
    # body
    fill(img, [(xa, ybot), (xb, ybot), (xb, ytop), (xa, ytop)], BURG)
    # lower panel / upper shade
    fill(img, [(xa, ybot), (xb, ybot), (xb, c.Y(250)), (xa, c.Y(250))], BURG_D, 0.55)
    fill(img, [(xa, ytop), (xb, ytop), (xb, c.Y(500)), (xa, c.Y(500))], BURG_L, 0.4)
    # roof (curved) + clerestory
    roof = []
    for i in range(0, 17):
        f_ = i / 16.0
        roof.append((xa - c.S(10) + (xb - xa + c.S(20)) * f_, ytop + c.S(2) - 0))
    top = [(xa - c.S(14), ytop + c.S(6))] + [(xa + (xb - xa) * f_, c.Y(535 + 52 * math.sin(f_ * math.pi) ** 0.35 * 0 + 38)) for f_ in np.linspace(0.0, 1.0, 2)] + [(xb + c.S(14), ytop + c.S(6))]
    fill(img, [(xa - c.S(14), ytop + c.S(6)), (xa + c.S(30), c.Y(585)), (xb - c.S(30), c.Y(585)), (xb + c.S(14), ytop + c.S(6))], (58, 54, 54))
    fill(img, [(xa + c.S(30), c.Y(585)), (xb - c.S(30), c.Y(585)), (xb - c.S(30), c.Y(572)), (xa + c.S(30), c.Y(572))], (110, 108, 106), 0.35)
    for vx in np.arange(u0 + 200, u1 - 100, 500):
        xv = c.X(vx)
        fill(img, [(xv - c.S(36), c.Y(585)), (xv + c.S(36), c.Y(585)), (xv + c.S(28), c.Y(612)), (xv - c.S(28), c.Y(612))], (46, 44, 46))
    # brass belt lines
    for yy, wdt in ((300 + WIN_H + 14, 4), (258, 3), (500, 3), (130, 4)):
        line(img, (xa, c.Y(yy)), (xb, c.Y(yy)), BRASS_D, max(1.0, c.S(wdt)))
        line(img, (xa, c.Y(yy) - c.S(2)), (xb, c.Y(yy) - c.S(2)), BRASS, max(1.0, c.S(1.5)), 0.7)
    # rivets
    for ux in np.arange(u0 + 20, u1, 60):
        xr = c.X(ux)
        if -10 < xr < W + 10:
            circle(img, xr, c.Y(272), max(1.0, c.S(2.2)), BRASS_D)
    # panel seams
    for ux in np.arange(u0, u1 + 1, 240):
        xr = c.X(ux)
        if -10 < xr < W + 10:
            line(img, (xr, c.Y(258)), (xr, c.Y(500)), BURG_D, max(1.0, c.S(2)), 0.5)
    # weathering streaks
    for i in range(int((u1 - u0) / 90)):
        ux = u0 + 20 + i * 90 + hash01(i, int(u0)) * 40
        xr = c.X(ux)
        if -20 < xr < W + 20:
            fill(img, [(xr, c.Y(300)), (xr + c.S(4), c.Y(300)), (xr + c.S(6), c.Y(300 - 60 - 90 * hash01(i, 5))), (xr - c.S(2), c.Y(300 - 60 - 90 * hash01(i, 5)))], (30, 14, 12), 0.22)
    # windows
    for uc, kind in car['wins']:
        xc = c.X(uc)
        if xc < -300 or xc > W + 300:
            continue
        fw, fh = WIN_W + 26, WIN_H + 26
        rect(img, xc - c.S(fw / 2), c.Y(WIN_Y0 + WIN_H + 13), xc + c.S(fw / 2), c.Y(WIN_Y0 - 13), BRASS_D)
        rect(img, xc - c.S(fw / 2 - 3), c.Y(WIN_Y0 + WIN_H + 10), xc + c.S(fw / 2 - 3), c.Y(WIN_Y0 - 10), (20, 14, 12))
        ctx = c.child if kind == 'child' else None
        paste_window(c, uc, kind, ctx)
        # sill + highlight
        rect(img, xc - c.S(fw / 2 + 6), c.Y(WIN_Y0 - 13), xc + c.S(fw / 2 + 6), c.Y(WIN_Y0 - 24), BRASS)
        line(img, (xc - c.S(fw / 2 + 6), c.Y(WIN_Y0 - 13)), (xc + c.S(fw / 2 + 6), c.Y(WIN_Y0 - 13)), (230, 200, 130), max(1.0, c.S(1.5)), 0.8)
        rect(img, xc - c.S(fw / 2), c.Y(WIN_Y0 + WIN_H + 13), xc + c.S(fw / 2), c.Y(WIN_Y0 + WIN_H + 8), BRASS, 0.9)
    # doors
    for ud, side in car['doors']:
        draw_door(c, ud, ud == DOOR_U)
    # end details: buffers + couplers
    for ue in (u0, u1):
        xe = c.X(ue)
        rect(img, xe - c.S(6), c.Y(200), xe + c.S(6), c.Y(120), (24, 20, 20))
    # underframe
    rect(img, xa, c.Y(110), xb, c.Y(78), (22, 20, 22))
    for ux in np.arange(u0 + 100, u1, 260):
        xr = c.X(ux)
        rect(img, xr - c.S(40), c.Y(96), xr + c.S(40), c.Y(66), (30, 28, 32))
    # bogies
    for ub in (u0 + 300, u0 + 470, u1 - 470, u1 - 300):
        wheel(c, ub, 62, 62, c.dist / 62.0, 10)
    for a_, b_ in ((u0 + 300, u0 + 470), (u1 - 470, u1 - 300)):
        rect(img, c.X(b_) - c.S(20), c.Y(86), c.X(a_) + c.S(20), c.Y(70), (24, 24, 28))
    if car is CARS[-1]:
        # tail lamp
        xt, yt = c.X(u1 + 6), c.Y(150)
        circle(img, xt, yt, c.S(9), (230, 40, 36))
        c.light.glow(xt, yt, c.S(90), c.S(90), (255, 50, 40), 0.55)


def door_geometry(c, ud):
    wdt, hgt = 190, 380
    x0, x1 = c.X(ud + wdt / 2), c.X(ud - wdt / 2)
    return x0, x1, c.Y(120 + hgt), c.Y(120)


def draw_door(c, ud, active):
    img, z = c.img, c.cam.z
    xa, xb, yt, yb = door_geometry(c, ud)
    if xb < -50 or xa > W + 50:
        return
    # frame
    rect(img, xa - c.S(8), yt - c.S(8), xb + c.S(8), yb, BRASS_D)
    op = c.door_open if active else 0.0
    # interior seen through the open doorway
    if op > 0.01:
        w, h = int(xb - xa), int(yb - yt)
        if w > 4 and h > 4:
            kk = h / 240.0
            sc = wd.child_compartment(c.t, int(300 * kk) + 1, h + 1, 0.0, dict(c.child, cx=62, away=0.0))
            sc = sc[:, int(10 * kk):int(10 * kk) + w + 1]
            if sc.shape[1] < w:
                sc = cv2.resize(sc, (w, h))
            sc = sc[:h, :w]
            X0, Y0 = int(xa), int(yt)
            roi = img[Y0:Y0 + sc.shape[0], max(0, X0):X0 + sc.shape[1]]
            if X0 >= 0 and roi.shape[:2] == sc.shape[:2]:
                img[Y0:Y0 + sc.shape[0], X0:X0 + sc.shape[1]] = sc
            else:
                fill(img, [(xa, yt), (xb, yt), (xb, yb), (xa, yb)], (120, 74, 40))
            vg = np.linspace(0.0, 0.5, sc.shape[1], dtype=np.float32)
        # light spilling onto platform
        c.light.glow((xa + xb) / 2, c.Y(10), c.S(330) * (0.4 + op), c.S(110), (255, 190, 110), 0.8 * op)
        c.light.glow((xa + xb) / 2, c.Y(250), c.S(280), c.S(260), (255, 190, 110), 0.25 * op)
        c.light.poly([(xa, yb), (xb, yb), (xb + c.S(220), yb + c.S(300)), (xa - c.S(220), yb + c.S(300))], (255, 190, 110), 0.35 * op, blur=9)
    # sliding door panel (moves back along the body when opening)
    shift = op * (xb - xa) * 0.92
    px0, px1 = xa - shift, xb - shift
    if op < 0.99:
        pa, pb = max(px0, xa - c.S(0)), px1
        # panel is clipped by drawing it at full size; it slides over the neighbouring wall
        fill(img, [(px0, yt), (px1, yt), (px1, yb), (px0, yb)], BURG_D if op > 0.01 else BURG)
        rect(img, px0 + c.S(10), yt + c.S(14), px1 - c.S(10), yt + c.S(160), (20, 14, 12))
        rect(img, px0 + c.S(14), yt + c.S(18), px1 - c.S(14), yt + c.S(156), (60, 66, 82), 0.9)
        rect(img, px0 + c.S(10), yt + c.S(14), px1 - c.S(10), yt + c.S(20), BRASS)
        line(img, ((px0 + px1) / 2, yt + c.S(170)), ((px0 + px1) / 2, yb - c.S(10)), BURG, max(1.0, c.S(2)), 0.6)
        # handle
        circle(img, px1 - c.S(22), yt + c.S(210), c.S(5), BRASS)
        rect(img, px1 - c.S(24), yt + c.S(210), px1 - c.S(20), yt + c.S(250), BRASS)
    # steps
    rect(img, xa, yb, xb, yb + c.S(10), (30, 26, 26))
    rect(img, xa + c.S(10), yb + c.S(10), xb - c.S(10), yb + c.S(20), (26, 22, 22))


def draw_train(c):
    """full train; call after setting c.world_front"""
    draw_loco(c)
    for car in CARS:
        draw_carriage(c, car)
    # couplings between loco/tender/carriages
    for ua, ub in ((1900, 1960), (4060, 4120)):
        xa, xb = c.X(ub), c.X(ua)
        if xb > -20 and xa < W + 20:
            line(img := c.img, (xa, c.Y(150)), (xb, c.Y(150)), (28, 26, 28), max(2.0, c.S(10)))
            line(img, (xa, c.Y(190)), (xb, c.Y(190)), (60, 56, 56), max(1.0, c.S(5)))


# ----------------------------------------------------------------- frontal view (approach)
def loco_front(img, light, cx, gy, s, t, lamp=1.0, vib=0.0, fogc=(90, 100, 98), fogk=0.0):
    """cx, gy = screen position of rail-centre/ground, s = px per metre"""
    def M(col):
        return tuple(int(col[i] + (fogc[i] - col[i]) * fogk) for i in range(3))
    x, y = cx + vib * s * 0.02, gy
    # body mass behind (cab, taller)
    fill(img, [(x - 1.35 * s, y - 3.3 * s), (x + 1.35 * s, y - 3.3 * s), (x + 1.35 * s, y - 0.9 * s), (x - 1.35 * s, y - 0.9 * s)], M((70, 24, 32)))
    fill(img, [(x - 1.5 * s, y - 3.55 * s), (x + 1.5 * s, y - 3.55 * s), (x + 1.4 * s, y - 3.3 * s), (x - 1.4 * s, y - 3.3 * s)], M((30, 30, 32)))
    # smokebox
    circle(img, x, y - 2.2 * s, 1.2 * s, M((20, 22, 24)))
    circle(img, x, y - 2.2 * s, 1.12 * s, M((34, 36, 38)))
    ring(img, x, y - 2.2 * s, 1.14 * s, M(BRASS_D), max(1, s * 0.05))
    circle(img, x, y - 2.0 * s, 0.82 * s, M((40, 42, 44)))
    ring(img, x, y - 2.0 * s, 0.8 * s, M((74, 76, 80)), max(1, s * 0.03))
    for i in range(8):
        a = i * math.pi / 4
        circle(img, x + math.cos(a) * 0.7 * s, y - 2.0 * s + math.sin(a) * 0.7 * s, max(1, s * 0.04), M(BRASS))
    # handwheel
    circle(img, x, y - 1.95 * s, 0.14 * s, M(BRASS_D))
    # stack
    fill(img, [(x - 0.22 * s, y - 3.3 * s), (x + 0.22 * s, y - 3.3 * s), (x + 0.36 * s, y - 4.1 * s), (x - 0.36 * s, y - 4.1 * s)], M((24, 24, 26)))
    rect(img, x - 0.42 * s, y - 4.18 * s, x + 0.42 * s, y - 4.06 * s, M(BRASS))
    # big lamp
    fl = lamp * (0.95 + 0.05 * math.sin(t * 20))
    circle(img, x, y - 3.15 * s, 0.46 * s, M((20, 20, 22)))
    ring(img, x, y - 3.15 * s, 0.46 * s, M(BRASS), max(1, s * 0.05))
    circle(img, x, y - 3.15 * s, 0.38 * s, (int(255 * fl), int(246 * fl), int(214 * fl)))
    # buffer beam, buffers, pilot
    fill(img, [(x - 1.55 * s, y - 1.25 * s), (x + 1.55 * s, y - 1.25 * s), (x + 1.55 * s, y - 0.85 * s), (x - 1.55 * s, y - 0.85 * s)], M(BURG))
    for sg in (-1, 1):
        circle(img, x + sg * 1.05 * s, y - 1.05 * s, 0.18 * s, M(BRASS))
        circle(img, x + sg * 1.05 * s, y - 1.05 * s, 0.11 * s, M(BRASS_D))
        # cylinders + running board
        rect(img, x + sg * 1.25 * s - 0.2 * s, y - 1.6 * s, x + sg * 1.25 * s + 0.2 * s, y - 1.0 * s, M((26, 26, 30)))
        rect(img, x + sg * 1.55 * s - 0.1 * s, y - 0.95 * s, x + sg * 1.55 * s + 0.1 * s, y - 0.05 * s, M((14, 14, 16)))
    fill(img, [(x - 0.7 * s, y - 0.3 * s), (x + 0.7 * s, y - 0.3 * s), (x + 0.9 * s, y - 0.85 * s), (x - 0.9 * s, y - 0.85 * s)], M((34, 22, 26)))
    for i in range(7):
        xx = x + (i - 3) * 0.2 * s
        line(img, (xx * 1, y - 0.32 * s), (x + (i - 3) * 0.26 * s, y - 0.85 * s), M((110, 90, 70)), max(1, s * 0.03))
    # coupling hook
    circle(img, x, y - 0.95 * s, 0.07 * s, M((24, 22, 22)))
    # lamp glow
    light.glow(x, y - 3.15 * s, 4.5 * s, 3.5 * s, (255, 232, 180), 0.9 * fl)
    light.glow(x, y - 3.15 * s, 1.4 * s, 1.4 * s, (255, 250, 230), 1.0 * fl)
