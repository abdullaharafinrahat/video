"""shots.py - the nine cinematic shot implementations. Film.render(n) returns frame n as an RGB uint8 array."""
import math
import numpy as np
import cv2
from core import *
from camera import Persp, SideCam
import figures as fg
import windows as wd
import train as tr
import world as wl
from station import StationB, ground_fog, FOG, RAIL_Y
from station_a import StationA, BED_Y, TRK, FOGD
import transitions as tx

FEET_Y = 985.0
MAN_S = 210.0


def ticket_small(img, hand, s, t, blank=False, ang=0.3):
    """small paper ticket held between thumb and fingers"""
    x, y = hand
    w, h = 0.105 * s, 0.065 * s
    cs, sn = math.cos(ang), math.sin(ang)
    pts = [(x + px * cs - py * sn, y + px * sn + py * cs) for px, py in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    fill(img, pts, (232, 220, 190))
    if not blank:
        for i in range(3):
            a = (x - w * 0.35, y - h * 0.25 + i * h * 0.25)
            line(img, (a[0], a[1]), (a[0] + w * (0.7 - 0.15 * i), a[1]), (96, 70, 60), max(1.0, s * 0.006), 0.8)


class Film:
    def __init__(self):
        self.sb = StationB()
        self.sa = StationA()
        self.fog = FogTex(7)
        self.sb.clock_xs = [60, wl.X_STOP + 40]

    # ============================================================ public
    def render(self, n):
        t = n / float(FPS)
        sh = tx.shot_of(t)
        fn = getattr(self, 'shot%d' % sh)
        img, grade = fn(t)
        img = finish(img, n, grade.get('vig', 0.5), grade.get('grain', 4.5), grade.get('gain', (1, 1, 1)), grade.get('lift', (0, 0, 0)),
                     tx.fade_out(t) * tx.fade_in(t))
        return img

    # ============================================================ helpers
    def man_pose(self, t):
        sp = abs(wl.man_x(t + 0.03) - wl.man_x(t - 0.03)) / 0.06
        p = {'yaw': 0.85, 'blink': 1.0 if (t * 1.0 % 4.6) < 0.13 else 0.0}
        if sp > 8:
            p['phase'] = wl.man_phase(t)
            p['amp'] = clamp(sp / 150.0, 0.25, 1.25)
            p['head_pitch'] = 0.04
            p['lean'] = 0.05 + 0.03 * min(1, sp / 150)
            p['expr'] = {'brow': 0.3, 'mouth': -0.1, 'gx': 0.8}
            return p
        # standing
        look_up = smooth(seg(t, 7.5, 8.4)) * (1 - smooth(seg(t, 9.3, 10.0)))
        look_down = smooth(seg(t, 9.6, 10.6))
        tick = smooth(seg(t, 9.7, 10.9))
        if 7 <= t < 12:
            p['head_pitch'] = -0.22 * look_up + 0.30 * look_down
            p['arm_n'] = (lerp(0.06, 0.62, tick), lerp(0.2, 1.7, tick))
            p['expr'] = {'brow': 0.4 * look_down, 'mouth': -0.2, 'gx': 0.3, 'gy': -0.8 * look_up + 0.7 * look_down}
            p['lean'] = 0.03 + 0.03 * look_down
        elif t >= 55.8:
            up = smooth(seg(t, 56.2, 57.6))
            p['arm_n'] = (lerp(0.06, 0.62, up), lerp(0.2, 1.7, up))
            p['head_pitch'] = 0.3 * up + 0.05 * math.sin(t)
            p['expr'] = {'brow': 0.45 * up, 'mouth': -0.25 * up, 'gy': 0.8 * up}
            p['lean'] = 0.03 + 0.03 * up
        else:
            ph = smooth(seg(t, 31.0, 34.0))
            p['head_pitch'] = 0.0
            p['yaw'] = 0.85 - 0.25 * ph
            p['arm_n'] = (0.14 + 0.12 * ph, 0.35 + 0.3 * ph)
            p['expr'] = {'brow': 0.5 * ph, 'mouth': -0.2, 'gx': 0.7}
        return p

    def warm_amb(self, t, T):
        w = 0.0
        if 19 <= t < 51:
            w = 0.25 + 0.5 * tx.door_open(t) + 0.2 * smooth(seg(t, 19, 26))
        w = clamp(w + T * 0.6)
        amb = (0.58 + 0.45 * w, 0.64 + 0.28 * w, 0.72 + 0.0 * w)
        return amb, w

    def people(self, img, cam, t, T, light):
        if T < 0.02:
            return
        base = wl.X_STOP
        spec = [(-1050, 0, 1.0, 0.0, 215), (-820, 3, 1.0, 1.0, 205), (-560, 1, 1.0, 0.0, 212), (-330, 4, 1.0, 1.0, 200),
                (330, 2, 1.0, 0.0, 208), (560, 5, 1.0, 1.0, 214), (820, 0, 1.0, 0.0, 200), (1080, 3, 1.0, 1.0, 190),
                (-1300, 1, 1.0, 1.0, 206), (1320, 4, 1.0, 0.0, 204)]
        for i, (dx, kind, _, walk, s) in enumerate(spec):
            a = clamp((T - 0.08 * (i % 5)) * 1.3) * 0.92
            if a < 0.02:
                continue
            drift = (t - 50) * 14 * (1 if i % 2 else -1) * walk
            wx = base + dx + drift
            sx, sy = cam.X(wx), cam.Y(FEET_Y - (i % 3) * 14)
            if not (-200 < sx < W + 200):
                continue
            amb = (1.05, 0.95, 0.82)
            fg.bg_person(img, sx, sy, s * cam.z, kind, t, a, amb, walk, 1 if i % 2 else -1, i)
            light.glow(sx, sy - 100 * cam.z, 90 * cam.z, 140 * cam.z, (255, 190, 120), 0.12 * a)

    # --------------------------------------------------------------- side-view scene
    def sideview(self, t, cam, T=None, man=True, ot_man=None, hide_train=False):
        img = np.zeros((H, W, 3), np.uint8)
        light = Light()
        T = tx.alive_T(t) if T is None else T
        sb = self.sb
        sb.draw_back(img, cam, t, T, light, self.fog)
        door = tx.door_open(t)
        if t >= 19 and not hide_train:
            xf = wl.train_front(t)
            child = {'look': smooth(seg(t, 32.3, 34.8)), 'smile': smooth(seg(t, 47.4, 49.0)), 'cx': 62}
            child['away'] = smooth(seg(t, 38.4, 39.6)) * (1 - smooth(seg(t, 51.4, 52.6)))
            c = tr.Ctx(img, cam, light, t, xf, xf, door, child, tx.steam_amount(t))
            c.world_front = wl.train_front
            tr.draw_train(c)
            tr.smoke_puffs(c, 6.0, -30.0, 70.0, 1.0)
            # train fades into the fog bank as it leaves
            if t > 51:
                a = smooth(seg(t, 52.5, 57.0)) * 0.9
                xs = np.linspace(0, 1, 480, dtype=np.float32)
                prof = (smooth_arr((xs - 0.5) / 0.35) * a)[None, :] * np.ones((270, 1), np.float32)
                apply_fog(img, prof, FOG)
        sb.draw_platform(img, cam, T)
        ground_fog(img, self.fog, t, 880, 90, 0.18, FOG, 0.6, 3)
        self.people(img, cam, t, T, light)
        amb, w = self.warm_amb(t, T)
        if man:
            self.draw_man(img, cam, t, amb, w, light)
        sb.draw_front(img, cam, t, T, light, tx.clock_minutes(t))
        return img, light, T

    def draw_man(self, img, cam, t, amb, w, light):
        z = cam.z
        sx, sy = cam.X(wl.man_x(t)), cam.Y(FEET_Y)
        s = MAN_S * z
        if sx < -250 or sx > W + 250:
            return
        pose = self.man_pose(t)
        rim = (255, 196, 120) if w > 0.3 else (120, 150, 160)
        ellipse(img, sx, sy + 6 * z, 70 * z, 9 * z, (14, 16, 16), 0.45)
        info = fg.man_side(img, sx, sy, s, pose, t, 1, amb, rim, wl.wind(t))
        if 'arm_n' in pose and (7 <= t < 12 or t >= 55.8):
            ticket_small(img, info['hand'], s, t, blank=(t >= 50), ang=0.5)
        elif 'phase' not in pose and 12 <= t < 50:
            ticket_small(img, info['hand'], s, t, blank=False, ang=0.6)
        light.glow(sx, sy - 180 * z, 150 * z, 250 * z, (255, 200, 140), 0.03 + 0.1 * w)

    # ============================================================ SHOT 1 — the abandoned station
    def shot1(self, t):
        img = np.zeros((H, W, 3), np.uint8)
        light = Light()
        pz = 5.0 * smoother(t / 7.0) * 0.6 + 0.45 * t
        cam = Persp((-0.5 + 0.06 * math.sin(t * 0.35), 1.65 + 0.02 * math.sin(t * 0.8), pz), 1000, 0.0, 520 + 6 * math.sin(t * 0.3))
        p = smooth(seg(t, 0.9, 6.4))
        mx, mz = -5.55 + 4.05 * p, 15.9 + 6.2 * p
        dist = 7.4 * p
        walking = 0.0 < p < 1.0 and seg(t, 0.9, 6.4) < 0.995
        amb_k = lerp(0.25, 1.35, smooth(seg(t, 0.9, 2.4)))
        amb = (0.62 * amb_k, 0.70 * amb_k, 0.74 * amb_k)

        def man_cb():
            s = cam.scale_at(mz)
            sx, sy = cam.proj(mx, 0, mz)
            ph = dist * 2 * math.pi / 1.5
            fg.man_back(img, sx, sy, s, t, ph if walking else None, 0.8, amb, None, wl.wind(t) * 0.8)
        self.sa.draw(img, cam, t, light, self.fog, 59.0, mz, man_cb, 0.0, 0.5)
        ground_fog(img, self.fog, t, cam.hy + 30, 200, 0.85, FOG, 0.5, 0)
        ground_fog(img, self.fog, t * 1.2, cam.hy + 160, 220, 0.20, FOG, 0.6, 1)
        light.apply(img)
        return img, {'vig': 0.55, 'gain': (0.97, 1.0, 1.0)}

    # ============================================================ SHOT 2 — the ticket
    def shot2(self, t):
        u = seg(t, 7, 12)
        zoom = lerp(1.0, 1.5, smoother(u))
        cam = SideCam(wl.CAM0, lerp(-50, -80, u), zoom, 420, 760)
        img, light, T = self.sideview(t, cam, 0.0)
        light.apply(img)
        ground_fog(img, self.fog, t, 760, 220, 0.18, FOG, 0.6, 4)
        return img, {'vig': 0.6, 'gain': (0.97, 1.0, 1.0)}

    # ============================================================ SHOT 3 — the arrival
    def shot3(self, t):
        img = np.zeros((H, W, 3), np.uint8)
        light = Light()
        u = seg(t, 12.3, 19.0)
        yaw = lerp(-0.05, 0.0, smoother(seg(t, 12, 19)))
        cam = Persp((1.0, 1.65, 0.0), 2600, yaw, 520)
        zt = 42.0 + 175.0 * (1 - u) ** 1.8
        lamp = smooth(seg(t, 12.3, 14.8))
        extra = []
        mz, mxw = 22.0, -2.0
        turn = smooth(seg(t, 14.8, 16.8))

        def man_cb():
            s = cam.scale_at(mz)
            sx, sy = cam.proj(mxw, 0, mz)
            # long shadow cast away from the oncoming light
            L = 14.0 * lamp * (1 - u * 0.4)
            sh = [cam.proj(mxw - 0.2, 0, mz), cam.proj(mxw + 0.2, 0, mz), cam.proj(mxw + 0.45, 0, mz - L), cam.proj(mxw - 0.45, 0, mz - L)]
            if min(cam.depth(mxw, 0, mz - L), 1) > 0.2:
                fill(img, sh, (8, 10, 10), 0.5 * lamp)
            amb = (0.5 + 0.3 * lamp, 0.55 + 0.25 * lamp, 0.62)
            fg.man_back(img, sx, sy, s, t, None, 0.8, amb, (255, 214, 150) if lamp > 0.3 else None, wl.wind(t),
                        head_turn=-0.9 + 0.9 * turn)
        if t >= 12.3:
            def train_cb():
                px, py = cam.proj(TRK, BED_Y + 0.28, zt)
                s = cam.f / (zt - cam.pz)
                fogk = clamp(1 - math.exp(-zt / 120.0)) * (1.0 - 0.5 * lamp * (zt < 90))
                tr.loco_front(img, light, px, py, s, t, lamp, math.sin(t * 30) * 0.5, FOG, clamp(fogk * 1.1))
                # smoke drifting up and back
                for j in range(14):
                    age = (t * 0.9 + j / 14.0) % 1.0
                    rr = s * (0.35 + age * 2.2)
                    sx_ = px + s * (math.sin(j * 3.7) * 0.2 + age * 0.9 + 0.1 * math.sin(t + j))
                    sy_ = py - 4.3 * s - age * 5.0 * s
                    circle(img, sx_, sy_, rr, (138, 144, 144), 0.30 * (1 - age) * (1 - fogk * 0.5))
                # headlight beam through the fog
                lx, ly = px, py - 3.15 * s
                beam = [(lx - 0.25 * s, ly), (lx + 0.25 * s, ly), (lx + 14 * s, H + 100), (lx - 14 * s, H + 100)]
                light.poly(beam, (255, 226, 170), 0.20 * lamp, blur=16)
                light.glow(lx, ly, 6 * s, 3 * s, (255, 232, 180), 0.35 * lamp)
            extra.append((zt, train_cb))
        self.sa.draw(img, cam, t, light, self.fog, 59.0, mz, man_cb, 0.0, 0.5, extra=extra, near=14.0)
        ground_fog(img, self.fog, t, cam.hy + 40, 170, 0.78 - 0.25 * u, FOG, 0.5, 0)
        # lamplit fog near the horizon
        light.glow(cam.proj(TRK, 0, 300)[0], cam.hy - 10, 520, 140, (255, 224, 170), 0.5 * lamp * (1 - 0.6 * u))
        light.apply(img)
        return img, {'vig': 0.6, 'gain': (0.98, 1.0, 1.0)}

    # ============================================================ SHOT 4 — the windows (tracking shot)
    def shot4(self, t):
        cam = SideCam(wl.cam_cx(t), 0, 1.0 + 0.04 * seg(t, 19, 29), 960, 600)
        img, light, T = self.sideview(t, cam)
        light.apply(img)
        return img, {'vig': 0.5, 'gain': (1.0, 1.0, 0.99)}

    # ============================================================ SHOT 5 — the child
    def shot5(self, t):
        u = seg(t, 29, 37)
        xf = wl.train_front(t)
        base = SideCam(wl.cam_cx(t), 0, 1.0)
        child_sx = base.X(xf - tr.CHILD_U)
        e = smoother(u)
        zoom = lerp(1.04, 2.05, e)
        tgt = lerp(child_sx, 1090, smooth(seg(t, 29, 35)))
        fx = (tgt - zoom * child_sx) / (1 - zoom) if zoom > 1.03 else 960
        fy = lerp(600, 520, e)
        cam = SideCam(wl.cam_cx(t), lerp(0, -10, e), zoom, fx, fy)
        img, light, T = self.sideview(t, cam)
        light.apply(img)
        return img, {'vig': 0.6, 'gain': (1.02, 1.0, 0.97)}

    # ============================================================ SHOT 6 — the open door
    def shot6(self, t):
        if t < 41.0:
            u = seg(t, 37, 41)
            cam = SideCam(wl.CAM0 + wl.XM_END, 0, lerp(1.1, 1.35, smoother(u)), 1130, 600)
            img, light, T = self.sideview(t, cam)
            light.apply(img)
            return img, {'vig': 0.55, 'gain': (1.03, 1.0, 0.96)}
        # over-the-shoulder framing
        u = seg(t, 41, 45)
        z = lerp(2.0, 2.3, smoother(u))
        fx = (1130 * z - 1250) / (z - 1)
        fy = (552 * z - 470) / (z - 1)
        cam = SideCam(wl.CAM0 + wl.XM_END, 0, z, fx, fy)
        img, light, T = self.sideview(t, cam, 0.0, man=False)
        amb = (0.55, 0.52, 0.5)
        s = lerp(520, 560, smoother(u))
        step = smooth(seg(t, 43.2, 44.6)) * 0.02
        sx = 520 + 20 * smooth(seg(t, 41, 45)) + 0 * step
        sy = 1260
        # warm rim from the door
        arm_hand = (sx + 0.24 * s, sy - 0.92 * s + 0.58 * s + 0.0)
        info = fg.man_back(img, sx, sy, s, t, None, 0.8, amb, (255, 196, 120), wl.wind(t) * 0.6, head_turn=0.0 + 0.0 * u)
        ticket_small(img, (sx + 0.27 * s, sy - 0.92 * s + 0.6 * s + 0.12 * s), s, t, False, 0.2)
        light.glow(sx + 0.3 * s, 400, 700, 700, (255, 190, 110), 0.12)
        light.apply(img)
        return img, {'vig': 0.7, 'gain': (1.04, 1.0, 0.94)}

    # ============================================================ SHOT 7 — the blank ticket
    def macro_bg(self, t, warm_x=1500, k=1.0):
        img = vgrad(H, W, (24, 20, 20), (12, 10, 10)).astype(np.uint8)
        light = Light()
        light.glow(warm_x, 540, 1100, 900, (255, 176, 96), 0.75 * k)
        light.glow(warm_x + 200, 300, 520, 420, (255, 210, 150), 0.5 * k)
        for i in range(7):
            x = warm_x - 700 + 220 * i + 40 * math.sin(t * 0.3 + i)
            y = 200 + 130 * (i % 4)
            light.glow(x, y, 90 + 25 * (i % 3), 90 + 25 * (i % 3), (255, 190, 120), 0.35)
        light.apply(img, screen=False)
        return img

    def shot7(self, t):
        if t < 47.7 or t >= 49.65:
            img = self.macro_bg(t)
            u = seg(t, 45, 47.7)
            ink = 1 - smooth(seg(t, 46.1, 47.7)) if t < 49.65 else 0.0
            if t >= 49.65:
                ink = 0.0
            s = lerp(470, 560, smoother(seg(t, 45, 50)))
            lift = 0.0
            if t >= 49.65:
                lift = -0.1 * smooth(seg(t, 49.65, 50))
            fg.hand_ticket(img, 880, 600 + 60 * (1 - smooth(seg(t, 45, 46))), s, t, ink, (1.0, 0.92, 0.82), 1.0, lift)
            ticketbl = ink
            return img, {'vig': 0.75, 'gain': (1.05, 1.0, 0.93), 'grain': 5}
        if t < 48.8:  # his face
            u = seg(t, 47.7, 48.8)
            img = self.macro_bg(t, 1700, 0.9)
            r = lerp(300, 330, u)
            cx, cy = 900, 520
            sk = (1.0, 0.82, 0.68)
            # coat + neck
            fill(img, [(cx - 500, H), (cx - 330, cy + 520), (cx + 120, cy + 560), (cx + 520, H)], fg.tone(fg.COAT_D, (0.8, 0.7, 0.6)))
            fill(img, [(cx - 260, cy + 400), (cx - 60, cy + 360), (cx + 140, cy + 420), (cx + 260, H), (cx - 400, H)], fg.tone(fg.COAT, (0.9, 0.8, 0.7)))
            capsule(img, (cx - 60, cy + 460), (cx - 20, cy + 200), r * 0.34, r * 0.32, fg.tone(fg.SKIN_SH, sk))
            fg.draw_head(img, cx, cy, r, 1, 0.62, 0.05, {'brow': 0.6, 'mouth': -0.3, 'gx': 0.7, 'gy': lerp(0.9, 0.0, smooth(seg(t, 47.8, 48.4))), 'open': 0.9},
                         sk, t, wl.wind(t) * 0.5, 'man', 1.0, (255, 196, 120), 0.0)
            # a glint of moisture in the eye (restrained, no crying)
            ex, ey = cx + r * 0.45, cy - r * 0.1
            circle(img, ex + r * 0.05, ey - r * 0.04, max(2, r * 0.025), (255, 255, 255), 0.6)
            return img, {'vig': 0.78, 'gain': (1.05, 1.0, 0.93), 'grain': 5}
        # the child
        u = seg(t, 48.8, 49.65)
        kk = lerp(5.8, 6.5, u)
        sc = wd.child_compartment(t, int(300 * kk), int(240 * kk), 0.0, {'look': 1.0, 'smile': smooth(seg(t, 48.85, 49.5)), 'cx': 62})
        hx, hy = 62 * kk, 106 * kk
        x0 = int(clamp(hx - 1000, 0, sc.shape[1] - W))
        y0 = int(clamp(hy - 520, 0, sc.shape[0] - H))
        img = sc[y0:y0 + H, x0:x0 + W].copy()
        if img.shape[0] != H or img.shape[1] != W:
            img = cv2.resize(sc, (W, H))
        return img, {'vig': 0.75, 'gain': (1.04, 1.0, 0.95), 'grain': 5}

    # ============================================================ SHOT 8 — the departure
    def shot8(self, t):
        u = seg(t, 50, 55)
        zoom = lerp(1.2, 0.9, smoother(u))
        cx = wl.CAM0 + wl.XM_END + lerp(150, 330, smoother(u))
        cam = SideCam(cx, lerp(-20, 0, u), zoom, 900, 600)
        img, light, T = self.sideview(t, cam)
        # warm bloom when the station is alive
        light.glow(900, 500, 1600, 700, (255, 190, 110), 0.12 * T)
        light.apply(img)
        return img, {'vig': 0.5, 'gain': (1.0 + 0.04 * T, 1.0, 1.0 - 0.05 * T)}

    # ============================================================ SHOT 9 — midnight
    def shot9(self, t):
        u = seg(t, 55, 60)
        zoom = lerp(0.9, 0.82, smoother(u))
        cx = wl.CAM0 + wl.XM_END + 330
        cam = SideCam(cx, lerp(0, 0, u), zoom, 900, 600)
        img, light, T = self.sideview(t, cam)
        light.apply(img)
        return img, {'vig': 0.6, 'gain': (0.98, 1.0, 1.0)}


def smooth_arr(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)
