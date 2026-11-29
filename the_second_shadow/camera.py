"""camera.py - pinhole camera, projection, per-pixel ray generation."""
import math
import numpy as np
from core import W, H


class Camera:
    def __init__(self, eye, target, fov_deg, roll=0.0):
        self.eye = np.asarray(eye, np.float64)
        f = np.asarray(target, np.float64) - self.eye
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0, 1, 0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            self.r, self.u = self.r * c + self.u * s, -self.r * s + self.u * c
        self.fov = fov_deg
        self.fpx = (H / 2) / math.tan(math.radians(fov_deg) / 2)
        self.cx, self.cy = W / 2, H / 2

    def to_cam(self, P):
        d = np.asarray(P, np.float64) - self.eye
        return d @ self.r, d @ self.u, d @ self.f

    def project(self, P):
        """P (N,3) -> screen xy (N,2) float32, depth (N,)"""
        P = np.atleast_2d(P)
        x, y, z = self.to_cam(P)
        zc = np.maximum(z, 0.05)
        sx = self.cx + self.fpx * x / zc
        sy = self.cy - self.fpx * y / zc
        return np.stack([sx, sy], 1).astype(np.float32), z

    def px_per_m(self, depth):
        return self.fpx / max(depth, 0.05)

    def pixel_axes(self, scale=1):
        """normalised pixel offsets (xs per column, ys per row) for a grid downsampled by `scale`"""
        w, h = W // scale, H // scale
        xs = ((np.arange(w) + 0.5) * scale - self.cx) / self.fpx
        ys = (self.cy - (np.arange(h) + 0.5) * scale) / self.fpx
        return xs.astype(np.float32), ys.astype(np.float32)

    def dir_xyz(self, xs, ys):
        """direction components (unnormalised, z-depth == 1) as broadcastable arrays"""
        dx = (self.f[0] + self.u[0] * ys)[:, None] + (self.r[0] * xs)[None, :]
        dy = (self.f[1] + self.u[1] * ys)[:, None] + (self.r[1] * xs)[None, :]
        dz = (self.f[2] + self.u[2] * ys)[:, None] + (self.r[2] * xs)[None, :]
        return dx.astype(np.float32), dy.astype(np.float32), dz.astype(np.float32)


def cam_from_keys(t, keys, ease=None):
    """keys: list of (t, eye, target, fov); eased interpolation between neighbouring keys."""
    from core import smoother
    ease = ease or smoother
    if t <= keys[0][0]:
        k = keys[0]
        return Camera(k[1], k[2], k[3])
    for a, b in zip(keys[:-1], keys[1:]):
        if t <= b[0]:
            u = float(ease((t - a[0]) / (b[0] - a[0])))
            eye = np.asarray(a[1], float) * (1 - u) + np.asarray(b[1], float) * u
            tg = np.asarray(a[2], float) * (1 - u) + np.asarray(b[2], float) * u
            return Camera(eye, tg, a[3] * (1 - u) + b[3] * u)
    k = keys[-1]
    return Camera(k[1], k[2], k[3])
