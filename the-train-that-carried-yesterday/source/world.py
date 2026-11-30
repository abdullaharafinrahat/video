"""world.py - kinematics of the world: where the train, the man and the cameras are at time t,
plus wind and shared atmosphere helpers. Pure functions of t (so frames can be rendered in parallel)."""
import math
import numpy as np
from core import *
import train as tr

# ---- the man's walk along the platform (shots 4-5): speed ramps up, then settles
_DT = 1 / 240.0
_TS = np.arange(0, 70.0001, _DT)


def _speed(t):
    return 150.0 * smooth(seg(t, 21.0, 23.0)) * (1 - smooth(seg(t, 29.0, 35.0)))


_cum = np.cumsum([_speed(x) * _DT for x in _TS])
WALKED_END = float(_cum[int(35.5 / _DT)])


def walked(t):
    return float(np.interp(t, _TS, _cum))


CAM0 = 630.0           # camera x when the man (world 0) is at screen x=330
MAN_SX = 330.0
XM_END = WALKED_END
X_DOOR = XM_END + 800.0
X_STOP = X_DOOR - 70.0  # where the man finally stands
XF_END = X_DOOR + tr.DOOR_U
XF_T19 = CAM0 + 180.0   # loco front at screen x=1140 when shot 4 begins
D_TOTAL = XF_END - XF_T19
P_EXP = 2.6


def train_front(t):
    """absolute world x of the locomotive front"""
    if t < 19.0:
        return XF_T19 + (P_EXP * D_TOTAL / 18.0) * (t - 19.0)
    if t <= 37.0:
        u = (t - 19.0) / 18.0
        return XF_END - D_TOTAL * (1 - u) ** P_EXP
    if t <= 51.4:
        return XF_END
    tau = t - 51.4
    return XF_END + 70 * tau ** 2 + 11 * tau ** 3


def man_x(t):
    if t < 37.0:
        return walked(t)
    return XM_END + (X_STOP - XM_END) * smooth(seg(t, 37.6, 41.0))


def man_phase(t):
    """walk phase locked to distance covered: no foot sliding"""
    return man_x(t) * 2 * math.pi / 285.0


def man_walking(t):
    return abs(man_x(t + 0.02) - man_x(t - 0.02)) > 0.02 * 6


def wind(t):
    base = 0.30 + 0.12 * math.sin(t * 0.37) + 0.08 * math.sin(t * 1.1 + 2)
    gust = 0.35 * math.exp(-((t - 13.6) / 1.4) ** 2) + 0.4 * math.exp(-((t - 22.0) / 2.0) ** 2) + 0.3 * math.exp(-((t - 52.0) / 2.5) ** 2)
    return base + gust


def cam_cx(t):
    return CAM0 + man_x(min(t, 37.0)) if t < 37 else CAM0 + XM_END
