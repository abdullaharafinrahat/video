"""
camera.py — 3D perspective camera projection, ray generation, and smooth camera motion
for THE DOOR AT THE END OF THE OCEAN.
"""
import math
import numpy as np
from core import W, H, smoother, lerp


class Camera:
    def __init__(self, eye, target, fov_deg=40.0, roll=0.0):
        self.eye = np.asarray(eye, dtype=np.float64)
        self.target = np.asarray(target, dtype=np.float64)
        fwd = self.target - self.eye
        fn = np.linalg.norm(fwd)
        self.f = fwd / max(fn, 1e-9)

        up_world = np.array([0.0, 1.0, 0.0], dtype=np.float64)
        right = np.cross(self.f, up_world)
        rn = np.linalg.norm(right)
        if rn < 1e-6:
            right = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        else:
            right = right / rn
        up = np.cross(right, self.f)

        if abs(roll) > 1e-6:
            c, s = math.cos(roll), math.sin(roll)
            right, up = right * c + up * s, -right * s + up * c

        self.r = right
        self.u = up
        self.fov = float(fov_deg)
        self.fpx = (H * 0.5) / math.tan(math.radians(self.fov) * 0.5)
        self.cx = W * 0.5
        self.cy = H * 0.5

    def to_cam(self, P):
        """Transform world points P (..., 3) into camera coordinates (x_right, y_up, z_fwd)."""
        d = np.asarray(P, dtype=np.float64) - self.eye
        return d @ self.r, d @ self.u, d @ self.f

    def project(self, P):
        """Project 3D world points P (N, 3) -> screen (N, 2) float32 and camera depth (N,)."""
        P = np.atleast_2d(P)
        x, y, z = self.to_cam(P)
        zc = np.maximum(z, 0.04)
        sx = self.cx + self.fpx * (x / zc)
        sy = self.cy - self.fpx * (y / zc)
        return np.stack([sx, sy], axis=1).astype(np.float32), z.astype(np.float32)

    def project_point(self, pt):
        """Project a single 3D point (3,) -> (sx, sy, z)."""
        xy, z = self.project(np.asarray(pt, dtype=np.float64)[None, :])
        return float(xy[0, 0]), float(xy[0, 1]), float(z[0])

    def px_per_m(self, depth):
        return float(self.fpx / max(float(depth), 0.05))

    def pixel_axes(self, scale=1):
        """Normalized image-plane coordinates (xs, ys) for resolution (W//scale, H//scale)."""
        w, h = W // scale, H // scale
        xs = ((np.arange(w, dtype=np.float32) + 0.5) * scale - self.cx) / self.fpx
        ys = (self.cy - (np.arange(h, dtype=np.float32) + 0.5) * scale) / self.fpx
        return xs, ys

    def ray_dirs(self, xs, ys):
        """World-space ray direction components (dx, dy, dz) for grid (ys, xs)."""
        dx = (self.f[0] + self.u[0] * ys)[:, None] + (self.r[0] * xs)[None, :]
        dy = (self.f[1] + self.u[1] * ys)[:, None] + (self.r[1] * xs)[None, :]
        dz = (self.f[2] + self.u[2] * ys)[:, None] + (self.r[2] * xs)[None, :]
        return dx.astype(np.float32), dy.astype(np.float32), dz.astype(np.float32)

    def horizon_y(self):
        """Approximate screen Y coordinate of the horizontal plane horizon (dy = 0)."""
        if abs(self.u[1]) < 1e-6:
            return H * 0.5
        ys_h = -self.f[1] / self.u[1]
        return float(self.cy - self.fpx * ys_h)


def cam_from_keys(t, keys, ease_fn=smoother):
    """
    Interpolate camera between keyframes:
    keys = [(time, eye_xyz, target_xyz, fov_deg), ...]
    """
    if t <= keys[0][0]:
        _, eye, target, fov = keys[0]
        return Camera(eye, target, fov)
    for a, b in zip(keys[:-1], keys[1:]):
        t0, e0, tg0, fov0 = a
        t1, e1, tg1, fov1 = b
        if t <= t1:
            u = float(ease_fn((t - t0) / max(t1 - t0, 1e-6)))
            eye = lerp(np.asarray(e0, float), np.asarray(e1, float), u)
            target = lerp(np.asarray(tg0, float), np.asarray(tg1, float), u)
            fov = fov0 + (fov1 - fov0) * u
            return Camera(eye, target, fov)
    _, eye, target, fov = keys[-1]
    return Camera(eye, target, fov)
