"""camera.py - perspective projection (down-track shots) and side/parallax camera (tracking shots)."""
import math
import numpy as np
import cv2
from core import W, H


class Persp:
    """pinhole camera for the one-point-perspective station views. x right, y up, z forward (metres)."""

    def __init__(self, pos, f, yaw=0.0, horizon=540.0, shake=(0, 0)):
        self.px, self.py, self.pz = pos
        self.f = f
        self.cy, self.sy_ = math.cos(yaw), math.sin(yaw)
        self.hy = horizon + shake[1]
        self.cx0 = 960.0 + shake[0]

    def cam(self, x, y, z):
        dx, dz = x - self.px, z - self.pz
        return dx * self.cy - dz * self.sy_, y - self.py, dx * self.sy_ + dz * self.cy

    def proj(self, x, y, z):
        xc, yc, zc = self.cam(x, y, z)
        zc = max(zc, 0.05)
        return self.cx0 + self.f * xc / zc, self.hy - self.f * yc / zc

    def poly(self, pts3):
        return [self.proj(*p) for p in pts3]

    def depth(self, x, y, z):
        return self.cam(x, y, z)[2]

    def scale_at(self, z):
        return self.f / max(0.05, z - self.pz)


class SideCam:
    """screen = focus + zoom * (unzoomed - focus); unzoomed x = world - parallax*cx + 960"""

    def __init__(self, cx=0.0, cy=0.0, zoom=1.0, fx=960.0, fy=540.0):
        self.cx, self.cy, self.z, self.fx, self.fy = cx, cy, zoom, fx, fy

    def X(self, wx, par=1.0):
        return self.fx + self.z * (wx - par * self.cx + 960 - self.fx)

    def Y(self, wy, par=1.0):
        return self.fy + self.z * (wy - par * self.cy - self.fy)

    def S(self, v):
        return v * self.z

    def inv_x(self, sx, par=1.0):
        return (sx - self.fx) / self.z + self.fx - 960 + par * self.cx


def blit_rgba(dst, pre, alpha, x0, y0, extra_a=1.0):
    """premultiplied-rgb + alpha composite of an already-warped patch onto dst at (x0,y0)."""
    h, w = pre.shape[:2]
    X0, Y0 = max(0, x0), max(0, y0)
    X1, Y1 = min(W, x0 + w), min(H, y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    p = pre[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    a = alpha[Y0 - y0:Y1 - y0, X0 - x0:X1 - x0]
    roi = dst[Y0:Y1, X0:X1]
    if extra_a < 0.999:
        a = (a.astype(np.float32) * extra_a).astype(np.uint8)
        p = (p.astype(np.float32) * extra_a).astype(np.uint8)
    inv = cv2.merge([255 - a] * 3)
    roi[:] = cv2.add(cv2.multiply(roi, inv, scale=1 / 255.0), p)


class Layer:
    """cached, periodic, premultiplied RGBA tile drawn with parallax (static layer)"""

    def __init__(self, rgb, alpha, period, ox=0, oy=0):
        self.pre = (rgb.astype(np.float32) * (alpha[..., None] / 255.0)).astype(np.uint8)
        self.a = alpha
        self.period, self.ox, self.oy = period, ox, oy

    def draw(self, dst, cam, par=1.0, extra_a=1.0, ypar=None):
        ypar = par if ypar is None else ypar
        z = cam.z
        th, tw = self.pre.shape[:2]
        p = self.period
        # world x of tile start for n-th repetition
        n0 = int(math.floor((cam.inv_x(0, par) - self.ox - tw) / p))
        n1 = int(math.ceil((cam.inv_x(W, par) - self.ox) / p))
        sy = cam.fy + z * (self.oy - ypar * cam.cy - cam.fy)
        for n in range(n0, n1 + 1):
            sx = cam.X(self.ox + n * p, par)
            ex = sx + tw * z
            if ex < 0 or sx > W:
                continue
            X0, X1 = int(max(0, math.floor(sx))), int(min(W, math.ceil(ex)))
            Y0, Y1 = int(max(0, math.floor(sy))), int(min(H, math.ceil(sy + th * z)))
            if X1 <= X0 or Y1 <= Y0:
                continue
            M = np.float32([[z, 0, sx - X0], [0, z, sy - Y0]])
            sz = (X1 - X0, Y1 - Y0)
            pw = cv2.warpAffine(self.pre, M, sz, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            aw = cv2.warpAffine(self.a, M, sz, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
            blit_rgba(dst, pw, aw, X0, Y0, extra_a)
