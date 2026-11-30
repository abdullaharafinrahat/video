"""transitions.py - scene transitions, the station's transformation and timing curves."""
import math
from core import smooth, seg, clamp

SHOTS = [(0, 7), (7, 12), (12, 19), (19, 29), (29, 37), (37, 45), (45, 50), (50, 55), (55, 60)]


def shot_of(t):
    for i, (a, b) in enumerate(SHOTS):
        if a <= t < b:
            return i + 1
    return 9


def alive_T(t):
    """0 = abandoned, 1 = living station. The memory-station blooms as the train leaves, then fades away."""
    return smooth(seg(t, 51.6, 53.6)) * (1 - smooth(seg(t, 55.2, 57.4)))


def clock_minutes(t):
    """minutes past 11:00 -> 59 = 11:59 PM, 60 = 12:00 AM. The hand jumps with a tick."""
    return 59.0 + smooth(seg(t, 53.25, 53.5))


def fade_out(t):
    """cut to black at exactly 60s (last 6 frames fall to black)"""
    return 1.0 - smooth(seg(t, 59.72, 60.0))


def fade_in(t):
    return smooth(seg(t, 0.0, 0.8))


def door_open(t):
    return smooth(seg(t, 37.9, 40.0)) * (1 - smooth(seg(t, 50.0, 51.4)))


def steam_amount(t):
    return smooth(seg(t, 35.5, 37.3)) * (1 - smooth(seg(t, 39.5, 42.0))) + smooth(seg(t, 50.8, 51.6)) * (1 - smooth(seg(t, 54.0, 56.0)))
