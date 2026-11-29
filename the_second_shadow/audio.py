"""audio.py - fully procedural soundscape (numpy/scipy only): ambience, streetlight hum,
footsteps locked to the rig's gait, heartbeat, drones, sparse piano/metal tones, final turn sound."""
import math
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile
import shots
from core import DURATION

SR = 48000
N = int(SR * DURATION)
T = np.arange(N) / SR
RNG = np.random.default_rng(2024)
CUT = shots.BLACK_AT


def env(points):
    xs, ys = zip(*points)
    return np.interp(T, xs, ys)


def noise(n=N):
    return RNG.standard_normal(n)


def filt(x, kind, f, order=2):
    sos = butter(order, f, btype=kind, fs=SR, output="sos")
    return sosfilt(sos, x)


def smooth_rand(rate, seed):
    r = np.random.default_rng(seed)
    pts = r.standard_normal(int(DURATION * rate) + 3)
    return np.interp(T, np.arange(len(pts)) / rate, pts)


def place(buf, sig, t0, pan=0.0):
    i0 = int(t0 * SR)
    n = min(len(sig), N - i0)
    if n <= 0:
        return
    buf[0, i0:i0 + n] += sig[:n] * (1 - max(0, pan))
    buf[1, i0:i0 + n] += sig[:n] * (1 + min(0, pan))


def piano(f, dur=3.5, vel=0.5, bright=1.0, metallic=False):
    t = np.arange(int(SR * dur)) / SR
    out = np.zeros_like(t)
    ratios = [1, 2.76, 5.40, 8.93] if metallic else [1, 2, 3, 4, 5, 6]
    for k, r in enumerate(ratios):
        amp = (1.0 / (k + 1) ** (1.1 if not metallic else 0.8)) * (bright ** k)
        out += amp * np.sin(2 * math.pi * f * r * (1 + 0.0004 * k * k) * t + k) * np.exp(-t * (1.0 + 0.9 * k) / (1.2 if not metallic else 2.2) * 0.8)
    hammer = filt(noise(len(t)), "band", [800, 3500]) * np.exp(-t * 60) * 0.25
    return (out * 0.5 + hammer) * vel * np.minimum(1, t * 800)


def build():
    m = np.zeros((2, N))
    # ------------------------------------------------ wind + grass
    wnd = filt(noise(), "low", 380)
    gust = np.clip(0.5 + 0.35 * smooth_rand(0.35, 1) + 0.15 * smooth_rand(1.1, 2), 0.05, 1.2)
    quiet = env([(0, 1), (14, 1), (14.6, 0.55), (17, 0.35), (19.58, 0.5)])
    wind = wnd * gust * 0.55 * quiet
    grass = filt(noise(), "band", [2200, 6500]) * (gust ** 2) * 0.035 * quiet
    m[0] += wind + grass * 0.9
    m[1] += np.roll(wind, 340) * 0.92 + np.roll(grass, 191)
    # ------------------------------------------------ insects
    cr = np.zeros(N)
    for f, rate, ph, lvl in ((4350, 31.0, 0.0, 1.0), (5200, 27.0, 1.3, 0.7), (3900, 37.0, 2.1, 0.5)):
        gate = (np.sin(2 * math.pi * 2.1 * T / (1 + 0.1 * ph) + ph) > 0.35) * (np.sin(2 * math.pi * rate * T) > 0)
        gate = filt(gate.astype(float), "low", 120, 1)
        cr += lvl * gate * np.sin(2 * math.pi * f * T + 3 * np.sin(2 * math.pi * 17 * T))
    ins = env([(0, 0.8), (9, 1.0), (13.5, 0.7), (14.4, 0.0), (19.58, 0.0)])
    m[0] += cr * 0.010 * ins
    m[1] += np.roll(cr, 70) * 0.008 * ins
    # ------------------------------------------------ streetlight hum (locked to flicker)
    fl = np.array([shots.lamp_flicker(t) for t in np.arange(0, DURATION, 1 / 500)])
    flick = np.interp(T, np.arange(0, DURATION, 1 / 500), fl)
    hum = (np.sin(2 * math.pi * 100 * T) + 0.5 * np.sin(2 * math.pi * 200 * T + 0.5) + 0.3 * np.sin(2 * math.pi * 300 * T + 1.1)
           + 0.12 * np.sin(2 * math.pi * 50 * T)) * flick ** 1.5
    hum += filt(noise(), "band", [3000, 9000]) * 0.04 * (1 + 0.5 * np.sin(2 * math.pi * 100 * T))
    hum_env = env([(0, 0.35), (3, 0.6), (5, 0.9), (14, 1.0), (17, 1.3), (19.58, 1.5)])
    m += (hum * 0.022 * hum_env)[None, :] * np.array([[1.0], [0.9]])
    # flicker crackle
    for c in (18.60, 18.70, 18.82):
        i = int(c * SR)
        n = int(0.05 * SR)
        burst = filt(noise(n), "high", 1500) * np.exp(-np.arange(n) / (0.012 * SR))
        m[0, i:i + n] += burst * 0.12
        m[1, i:i + n] += burst * 0.10
    # ------------------------------------------------ footsteps (the shadow makes none)
    phi = shots._PHI
    ts = shots._T
    k0 = int(phi[int(0.1 / shots._DT)] / math.pi)
    kmax = int(phi[-1] / math.pi)
    for k in range(1, kmax + 1):
        target = k * math.pi + math.pi / 2
        j = np.searchsorted(phi, target)
        if j >= len(ts):
            break
        t = float(ts[j])
        if t > 14.6:
            continue
        a = shots.pose_at(t)["A"]
        if a < 0.2:
            continue
        n = int(0.16 * SR)
        tt = np.arange(n) / SR
        step = filt(noise(n), "band", [180, 1400]) * np.exp(-tt * 38) * 0.9
        step += np.sin(2 * math.pi * (95 - 220 * tt) * tt) * np.exp(-tt * 30) * 0.7
        step += filt(noise(n), "high", 2500) * np.exp(-tt * 120) * 0.2
        place(m, step * 0.20 * min(1.3, a), t - 0.01, pan=-0.25 + 0.5 * ((k % 2) - 0.5))
    # ------------------------------------------------ tension layers
    def sine(f, ph=0.0):
        return np.sin(2 * math.pi * f * T + ph)
    wob = 1 + 0.3 * np.sin(2 * math.pi * 0.17 * T)
    layer = (sine(220) + sine(233.1, 1.0) * 0.9 + sine(311.1, 2.0) * 0.4) * wob
    layer *= env([(0, 0), (5.0, 0.0), (7.0, 0.5), (11.0, 0.8), (14.0, 1.0), (14.7, 0.15), (17, 0.1), (19.58, 0.1)]) * 0.018
    m += layer[None, :]
    drone = (sine(36.7) + 0.6 * sine(55.0, 0.7) + 0.35 * sine(73.4 * (1 + 0.003 * np.sin(0.4 * T)), 1.3)) * 0.9
    drone *= env([(0, 0.0), (4.5, 0.05), (5.5, 0.25), (11, 0.7), (14.0, 1.0), (14.6, 0.20), (17.0, 0.18), (19.58, 0.22)]) * 0.11
    m += drone[None, :]
    # rising glissando 11 -> 14 s
    sweep_f = np.interp(T, [11, 14], [260, 780])
    sweep = np.sin(2 * math.pi * np.cumsum(sweep_f) / SR) * env([(10.9, 0), (11.5, 0.3), (13.8, 1.0), (14.05, 0), (20, 0)])
    m += (sweep * 0.020)[None, :] * np.array([[1.0], [0.8]])
    # heartbeat (9 -> 14 s), accelerating
    t_b, bpm = 9.0, 66.0
    while t_b < 14.0:
        for off, lvl in ((0.0, 1.0), (0.24, 0.65)):
            n = int(0.35 * SR); tt = np.arange(n) / SR
            beat = np.sin(2 * math.pi * (58 - 25 * tt) * tt) * np.exp(-tt * 14)
            place(m, beat * 0.28 * lvl * min(1, (t_b - 8.8) / 1.5), t_b + off)
        t_b += 60.0 / bpm
        bpm += 3.2
    # ------------------------------------------------ sparse piano / metal
    for (t0, f, vel, br, met, pan) in ((5.9, 146.8, 0.30, 0.8, False, -0.2), (6.8, 138.6, 0.22, 0.7, False, 0.2),
                                       (8.45, 196.0, 0.22, 0.9, False, 0.1), (9.85, 1480.0, 0.10, 1.0, True, 0.3),
                                       (10.55, 73.4, 0.55, 0.6, False, 0.0), (10.55, 77.8, 0.45, 0.6, False, 0.0),
                                       (11.9, 233.1, 0.28, 0.9, False, -0.2), (12.7, 1244.5, 0.10, 1.0, True, -0.3),
                                       (13.4, 110.0, 0.35, 0.7, False, 0.0), (15.2, 82.4, 0.20, 0.5, False, 0.0)):
        place(m, piano(f, 4.0, vel * 0.55, br, met), t0, pan)
    # ------------------------------------------------ final turn: swell + creak + cluster (17 -> cut)
    swell_env = env([(16.8, 0), (17.6, 0.1), (18.5, 0.55), (19.0, 1.0), (CUT, 1.35), (CUT + 0.01, 0)])
    cluster = sum(np.sin(2 * math.pi * f * T * (1 + 0.012 * np.sin(2 * math.pi * 0.3 * T + f)) + f) for f in (155.6, 164.8, 233.1, 246.9, 311.1, 329.6))
    cluster *= swell_env * 0.012
    rumble = np.sin(2 * math.pi * np.cumsum(np.interp(T, [17, CUT], [30, 47])) / SR) * swell_env * 0.16
    m += (cluster + rumble)[None, :]
    # creak of the turning head: swept resonant noise with stick-slip modulation
    cf = np.interp(T, [17.0, 18.5, CUT], [380, 640, 1100])
    ck = filt(noise(), "band", [300, 1500], 2)
    slip = np.clip(np.sin(2 * math.pi * (7 + 4 * (T - 17)) * T) + 0.4 * np.sin(2 * math.pi * 3.1 * T), 0, None)
    creak = ck * slip * env([(16.9, 0), (17.6, 0.5), (18.5, 0.9), (18.6, 0.1), (18.86, 0.9), (CUT, 1.0)]) * 0.05
    creak += np.sin(2 * math.pi * np.cumsum(cf) / SR) * slip * 0.012 * env([(17.2, 0), (18.5, 1), (CUT, 1)])
    m += (creak * np.array([[1.0], [0.85]]))
    # shimmering high tone as the eyes appear
    hi = np.sin(2 * math.pi * 3520 * T + 4 * np.sin(2 * math.pi * 5.1 * T)) * env([(18.9, 0), (19.4, 0.5), (CUT, 1.0)]) * 0.008
    m += hi[None, :]
    # ------------------------------------------------ master
    m[:, T >= CUT] = 0.0            # sound stops abruptly with the picture
    pk = np.abs(m).max()
    m = m / pk * 0.85
    return m


def write(path):
    m = build()
    wavfile.write(path, SR, (m.T * 32767).astype(np.int16))
    return path


if __name__ == "__main__":
    write("audio.wav")
