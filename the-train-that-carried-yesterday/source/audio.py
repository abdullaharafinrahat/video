"""audio.py - fully procedural soundtrack (NumPy/SciPy): ambience, foley synchronised to the animation's own
kinematics (train distance, walk phase, door and clock timing), minimalist piano + strings."""
import math
import wave
import numpy as np
from scipy import signal

SR = 44100
DUR = 60.0
N = int(SR * DUR)
RNG = np.random.default_rng(2024)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def seg(t, a, b):
    return np.clip((t - a) / (b - a), 0, 1)


def tvec(n=N):
    return np.arange(n) / SR


def lp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, 'low', fs=SR, output='sos'), x)


def hp(x, fc, order=2):
    return signal.sosfilt(signal.butter(order, fc, 'high', fs=SR, output='sos'), x)


def bp(x, f0, f1, order=2):
    return signal.sosfilt(signal.butter(order, [f0, f1], 'band', fs=SR, output='sos'), x)


def noise(n):
    return RNG.standard_normal(n).astype(np.float32)


class Bus:
    def __init__(self):
        self.b = np.zeros((2, N), np.float32)

    def add(self, sig, t0, gain=1.0, pan=0.0):
        i0 = int(t0 * SR)
        if i0 >= N or i0 + len(sig) <= 0:
            return
        s0 = max(0, -i0)
        s1 = min(len(sig), N - i0)
        seg_ = sig[s0:s1] * gain
        l = math.cos((pan + 1) * math.pi / 4)
        r = math.sin((pan + 1) * math.pi / 4)
        self.b[0, i0 + s0:i0 + s1] += seg_ * l * 1.414
        self.b[1, i0 + s0:i0 + s1] += seg_ * r * 1.414

    def add_env(self, sig, env_t, env_v, pan=None):
        """full-length signal with envelope (and optional pan curve)"""
        t = tvec(len(sig))
        e = np.interp(t, env_t, env_v).astype(np.float32)
        s = sig * e
        self.b[0] += s * 0.707
        self.b[1] += s * 0.707


def reverb(x, seconds=2.4, wet=0.3, seed=1):
    r = np.random.default_rng(seed)
    n = int(SR * seconds)
    t = np.arange(n) / SR
    ir = r.standard_normal((2, n)) * np.exp(-t * 3.2 / seconds * 2.0)
    ir = lp(ir, 3500)
    ir[:, :int(0.015 * SR)] *= np.linspace(0, 1, int(0.015 * SR))
    ir /= np.sqrt((ir ** 2).sum(axis=1, keepdims=True))
    out = np.zeros_like(x)
    for c in range(2):
        out[c] = signal.fftconvolve(x[c], ir[c])[:x.shape[1]]
    return x * (1 - wet * 0.5) + out * wet


# ------------------------------------------------------------------ instruments
def piano(freq, dur=5.0, vel=0.6):
    n = int(SR * dur)
    t = np.arange(n) / SR
    out = np.zeros(n, np.float32)
    B = 0.00035
    d0 = 0.55 + freq / 900.0
    for h in range(1, 11):
        f = freq * h * math.sqrt(1 + B * h * h)
        if f > 9000:
            break
        a = vel / (h ** 1.15)
        d = d0 * (1 + 0.5 * h)
        for det in (-0.25, 0.25):
            out += (a * 0.5 * np.exp(-t * d) * np.sin(2 * math.pi * (f + det * h * 0.15) * t + h)).astype(np.float32)
    # hammer
    hn = int(0.012 * SR)
    h_ = lp(noise(hn), 2500) * np.hanning(hn) * vel * 0.25
    out[:hn] += h_
    out *= (1 - np.exp(-t * 900))
    rel = np.minimum(1.0, (dur - t) / 0.4)
    return (out * rel).astype(np.float32)


def string_pad(freqs, dur, att=2.0, rel=2.0, vol=0.15, trem=0.0, bright=2200):
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n, np.float32)
    for f in freqs:
        for cents in (-8, 0, 8):
            ff = f * 2 ** (cents / 1200.0)
            vib = 1 + 0.002 * np.sin(2 * math.pi * 5.1 * t + f)
            ph = np.cumsum(ff * vib) / SR
            sig += (2 * (ph % 1.0) - 1).astype(np.float32) * 0.5
            sig += (np.sin(2 * math.pi * ph)).astype(np.float32) * 0.5
    sig = lp(sig, bright, 2)
    env = np.minimum(1, t / att) ** 1.6 * np.minimum(1, (dur - t) / rel) ** 1.4
    if trem:
        env = env * (1 - trem + trem * (0.5 + 0.5 * np.sin(2 * math.pi * 6.2 * t)))
    return (sig * env * vol / max(1, len(freqs))).astype(np.float32)


def hz(note):
    names = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    k = names[note[0]]
    o = int(note[-1])
    acc = note[1:-1]
    k += acc.count('#') - acc.count('b')
    return 440.0 * 2 ** ((k + 12 * (o + 1) - 69) / 12.0)


# ------------------------------------------------------------------ foley
def footstep(vel=1.0):
    n = int(0.16 * SR)
    t = np.arange(n) / SR
    thump = np.sin(2 * math.pi * (80 - 30 * t * 6) * t) * np.exp(-t * 38)
    scuff = lp(noise(n), 900) * np.exp(-t * 30) * 0.8
    click = hp(noise(n), 2500) * np.exp(-t * 90) * 0.18
    return ((thump * 0.8 + scuff + click) * vel * 0.55).astype(np.float32)


def chuff(vel=1.0):
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    body = lp(noise(n), 900) * np.exp(-t * 17)
    thump = np.sin(2 * math.pi * 52 * t) * np.exp(-t * 20)
    hiss = hp(noise(n), 1800) * np.exp(-t * 26) * 0.3
    return ((body * 0.9 + thump * 0.7 + hiss) * vel).astype(np.float32)


def clack(vel=1.0):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    s = bp(noise(n), 700, 3200) * np.exp(-t * 55)
    s += np.sin(2 * math.pi * 180 * t) * np.exp(-t * 45) * 0.4
    s2 = np.zeros(n + int(0.07 * SR), np.float32)
    s2[:n] += s
    s2[int(0.07 * SR):] += s * 0.7
    return (s2 * vel * 0.5).astype(np.float32)


def whistle(dur=2.4, dist=1.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.12) * np.minimum(1, (dur - t) / 0.7) ** 1.5
    wob = 1 + 0.004 * np.sin(2 * math.pi * 6 * t)
    sig = np.zeros(n, np.float32)
    for f, a in ((392 * 1.0, 1.0), (494, 0.8)):
        ph = np.cumsum(f * wob * (1 + 0.03 * (1 - np.minimum(1, t / 0.4)))) / SR
        for h in (1, 2, 3, 4, 5):
            sig += (a / h ** 1.1 * np.sin(2 * math.pi * ph * h)).astype(np.float32)
    sig += bp(noise(n), 1500, 4500) * 0.18
    sig *= env
    return lp(sig, max(600.0, 2400 - 700 * dist)) * (0.45 / (1 + dist))


def steam(dur, vol=0.4):
    n = int(SR * dur)
    t = np.arange(n) / SR
    s = bp(noise(n), 1200, 7000) * np.minimum(1, t / 0.2) * np.exp(-t * 1.6 / dur * 2.2)
    return (s * vol).astype(np.float32)


def paper(dur=0.9, vol=0.3):
    n = int(SR * dur)
    t = np.arange(n) / SR
    bursts = np.zeros(n, np.float32)
    for k in range(7):
        c = RNG.uniform(0.05, dur - 0.1)
        w = RNG.uniform(0.02, 0.07)
        bursts += np.exp(-((t - c) / w) ** 2) * RNG.uniform(0.4, 1.0)
    return (hp(noise(n), 3000) * bursts * vol).astype(np.float32)


def thud(vel=1.0):
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    s = np.sin(2 * math.pi * 70 * t) * np.exp(-t * 14) + lp(noise(n), 500) * np.exp(-t * 25) * 0.6
    s += bp(noise(n), 1500, 5000) * np.exp(-t * 60) * 0.3
    return (s * vel * 0.7).astype(np.float32)


def tick(vel=1.0, heavy=False):
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    f = 1800 if not heavy else 1200
    s = np.sin(2 * math.pi * f * t) * np.exp(-t * (140 if not heavy else 60)) + hp(noise(n), 2500) * np.exp(-t * 300) * 0.5
    return (s * vel * 0.3).astype(np.float32)


def creak(dur=1.2, f0=210, vol=0.2):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = f0 * (1 + 0.25 * np.sin(2 * math.pi * 1.3 * t) + 0.5 * np.sin(2 * math.pi * 9 * t) * 0.05)
    ph = np.cumsum(f) / SR
    s = np.sin(2 * math.pi * ph) + 0.6 * np.sin(4 * math.pi * ph + 1) + bp(noise(n), 400, 1500) * 0.4
    return (bp(s, 250, 1600) * np.sin(np.pi * t / dur) ** 2 * vol).astype(np.float32)


def crossings(fn, t0, t1, step, dt=1 / 480.0):
    ts = np.arange(t0, t1, dt)
    v = np.array([fn(t) for t in ts])
    k = np.floor(v / step)
    idx = np.where(np.diff(k) > 0)[0]
    return ts[idx + 1], v


# ------------------------------------------------------------------ the score
def build():
    import world as wl
    import transitions as tx
    T = tvec()
    music, sfx, amb = Bus(), Bus(), Bus()

    # ---------------- ambience: night wind, drone, lamp hum, distant railway
    w = noise(N)
    wind = bp(w, 120, 700, 2) * 1.0 + bp(noise(N), 700, 1800, 2) * 0.35
    gust = np.array([0.25 + 0.2 * math.sin(t * 0.37) + 0.12 * math.sin(t * 1.1 + 2) for t in T[::441]])
    gust_t = T[::441]
    wenv = np.array([wl.wind(t) for t in gust_t])
    amb.add_env(wind * 0.5, gust_t, wenv * 0.9)
    drone = (np.sin(2 * math.pi * 55 * T) + 0.5 * np.sin(2 * math.pi * 82.4 * T + 1)) * 0.05
    drone *= (0.6 + 0.4 * np.sin(2 * math.pi * 0.07 * T))
    amb.add_env(drone.astype(np.float32), [0, 55, 60], [0.5, 0.35, 0.8])
    hum = (np.sin(2 * math.pi * 100 * T) + 0.4 * np.sin(2 * math.pi * 200 * T)) * (0.6 + 0.4 * np.sin(2 * math.pi * 7 * T + np.sin(T)))
    amb.add_env((hum * 0.012).astype(np.float32), [0, 12, 20, 38, 60], [1, 1, 0.5, 0.3, 0.6])
    # distant railway (faint rhythmic rumble + far clank) fading in the very end
    rum = lp(noise(N), 120) * (0.5 + 0.5 * np.sin(2 * math.pi * 1.7 * T))
    amb.add_env(rum.astype(np.float32) * 0.5, [0, 56, 57.5, 60], [0, 0, 0.25, 0.4])
    for tc in (3.4, 8.2, 10.9, 24.0, 33.0, 46.5, 57.6):
        amb.add(creak(RNG.uniform(0.9, 1.6), RNG.uniform(160, 260), 0.14), tc, 1.0, RNG.uniform(-0.6, 0.6))
    # far metallic clank
    for tc in (5.5, 11.5):
        n = int(0.9 * SR)
        tt = np.arange(n) / SR
        cl = np.sin(2 * math.pi * 640 * tt) * np.exp(-tt * 7) + 0.5 * np.sin(2 * math.pi * 1010 * tt) * np.exp(-tt * 9)
        amb.add(lp(cl, 2500).astype(np.float32), tc, 0.04, 0.5)

    # ---------------- footsteps locked to the animation
    # shot 1: back-view walk in the 3D station
    def s1(t):
        p = smooth(seg(t, 0.9, 6.4))
        return 7.4 * p * 2 * math.pi / 1.5
    times, _ = crossings(s1, 0.8, 6.5, math.pi)
    for tt in times:
        sfx.add(footstep(RNG.uniform(0.35, 0.5)), tt, 1.0, -0.2)
    for (a, b, v) in ((20.5, 36.0, 0.8), (37.5, 41.2, 0.8)):
        times, _ = crossings(lambda t: wl.man_phase(t), a, b, math.pi)
        for tt in times:
            sx = wl.man_x(tt)
            sfx.add(footstep(v * RNG.uniform(0.8, 1.0) * (0.6 if tt < 36 else 1.0)), tt, 1.0, -0.4)

    # ---------------- train: whistle, chuffs, wheels, steam, doors
    sfx.add(whistle(2.6, 1.0), 13.0, 1.0, 0.25)
    sfx.add(whistle(1.4, 0.4), 17.2, 0.8, 0.15)
    sfx.add(whistle(2.0, 2.2), 55.9, 0.6, 0.6)
    times, _ = crossings(wl.train_front, 13.8, 59.0, 165.0)
    for tt in times:
        if tt < 38.0:
            vol = float(smooth(seg(tt, 13.8, 20.0)) * (1 - 0.6 * smooth(seg(tt, 26, 37))))
        elif tt > 51.2:
            vol = float(smooth(seg(tt, 51.2, 52.4)) * (1 - smooth(seg(tt, 53.0, 58.8))))
        else:
            vol = 0.0
        if vol < 0.02:
            continue
        x = wl.train_front(tt)
        pan = float(np.clip((x - wl.cam_cx(min(tt, 37.0)) - 960 + 900) / 1500.0, -0.7, 0.8)) if 19 <= tt <= 38 else 0.3
        sfx.add(chuff(0.55 * vol + 0.05), tt, 1.0, pan)
    # rail joints / wheel clacks
    times, _ = crossings(wl.train_front, 14.5, 59.0, 330.0)
    for tt in times:
        if 38.0 < tt < 51.2:
            continue
        v = float(smooth(seg(tt, 14.5, 19)) * (1 - 0.7 * smooth(seg(tt, 30, 37)))) if tt < 38 else float(smooth(seg(tt, 51.4, 53)) * (1 - smooth(seg(tt, 53.5, 58.5))))
        if v > 0.03:
            sfx.add(clack(0.7 * v), tt, 1.0, 0.0)
    # approach rumble + pass-by whoosh
    rumble = lp(noise(N), 160) * 1.0
    sfx.add_env(rumble.astype(np.float32) * 0.9, [0, 13, 19, 24, 30, 38, 51, 53, 57, 60], [0, 0, 0.45, 0.5, 0.28, 0.0, 0.0, 0.3, 0.05, 0])
    # steam releases
    sfx.add(steam(3.0, 0.28), 36.6, 1.0, 0.1)
    sfx.add(steam(2.4, 0.18), 50.7, 1.0, 0.1)
    sfx.add(steam(0.8, 0.14), 20.0, 1.0, 0.0)
    # doors (slide open, clunk, close, thunk)
    dm = lp(noise(int(2.2 * SR)), 1100) * 0.4 + bp(noise(int(2.2 * SR)), 300, 900) * 0.4
    dm = dm * np.sin(np.linspace(0, math.pi, len(dm))) ** 0.6
    sfx.add(dm.astype(np.float32), 37.9, 0.5, 0.2)
    sfx.add(thud(0.9), 40.1, 1.0, 0.2)
    sfx.add(dm.astype(np.float32), 50.0, 0.4, 0.2)
    sfx.add(thud(1.0), 51.45, 1.0, 0.2)
    sfx.add(steam(0.6, 0.15), 37.7, 1.0, 0.2)
    # paper
    sfx.add(paper(0.9, 0.35), 9.7, 1.0, -0.3)
    sfx.add(paper(1.0, 0.3), 45.1, 1.0, -0.3)
    sfx.add(paper(1.6, 0.12), 46.1, 1.0, 0.0)
    sfx.add(paper(0.7, 0.25), 56.3, 1.0, -0.2)
    # clock: ticking begins when the station comes alive, ends when it fades
    for k, tt in enumerate(np.arange(51.7, 57.5, 1.0)):
        sfx.add(tick(0.8 * float(smooth(seg(tt, 51.6, 53)) * (1 - smooth(seg(tt, 55.6, 57.4)))) + 0.05, False), tt, 1.0, -0.5)
        sfx.add(tick(0.5, True), tt + 0.5, 1.0, -0.5)
    sfx.add(tick(1.8, True), 53.25, 1.0, -0.5)
    sfx.add(thud(0.15), 53.25, 1.0, -0.5)
    # living station murmur (formant noise with syllabic modulation)
    mur = bp(noise(N), 250, 1100) * (0.5 + 0.5 * np.sin(2 * math.pi * 3.7 * T + np.sin(T * 1.3) * 2))
    mur += bp(noise(N), 800, 2200) * 0.4 * (0.5 + 0.5 * np.sin(2 * math.pi * 5.1 * T))
    amb.add_env(mur.astype(np.float32) * 0.12, [0, 51.8, 53.5, 55.4, 57.4, 60], [0, 0, 1.0, 1.0, 0, 0])

    # ---------------- music: sparse piano, strings, warm progression, unresolved ending
    def p(note, t0, vel=0.5, dur=5.5, pan=0.0):
        music.add(piano(hz(note), dur, vel), t0, 1.0, pan)

    # 0-12 sparse piano over ambience (A minor, wide spacing)
    for tt, nt, v in ((1.2, 'A3', .38), (3.6, 'E4', .34), (5.4, 'C5', .3), (7.8, 'D4', .32), (9.6, 'E4', .3), (11.0, 'A2', .4)):
        p(nt, tt, v)
    # 12-19 strings build + low piano
    music.add(string_pad([hz('A2'), hz('E3'), hz('A3'), hz('C4')], 8.0, 3.5, 1.5, 0.28), 12.0, 1.0, 0.0)
    music.add(string_pad([hz('E4'), hz('A4')], 7.0, 4.0, 1.5, 0.12, bright=3000), 12.5, 1.0, 0.3)
    for tt, nt in ((13.5, 'A2'), (15.5, 'E3'), (17.5, 'A2')):
        p(nt, tt, 0.4)
    # 19-37 mysterious: shifting chords, tremolo strings, tinkling piano
    chords = [(19.0, ['F2', 'C3', 'E3', 'A3'], 'C5'), (23.5, ['D2', 'A2', 'C3', 'F3'], 'D5'), (28.0, ['A1', 'E3', 'A3', 'B3'], 'E5'),
              (32.5, ['E2', 'B2', 'E3', 'G#3'], 'G#4')]
    for ct, ch, hi in chords:
        music.add(string_pad([hz(n_) for n_ in ch], 5.6, 1.8, 1.8, 0.24, trem=0.35, bright=2000), ct, 1.0, 0.0)
        p(ch[0], ct, 0.42)
    arp = ['A4', 'E5', 'C5', 'B4', 'E5', 'G5', 'D5', 'C5']
    for i in range(13):
        p(arp[i % 8], 20.0 + i * 1.3, 0.2 + 0.05 * (i % 3), 4.0, 0.3 * (1 if i % 2 else -1))
    p('B5', 29.5, 0.18, 5.0, 0.4)
    p('C5', 33.5, 0.22, 5.0, -0.2)
    # 37-50 warm emotional progression: C - G/B - Am - F, arpeggios
    prog = [(37.0, ['C3', 'G3', 'E4'], ['C4', 'E4', 'G4', 'E4']), (40.2, ['B2', 'G3', 'D4'], ['B3', 'D4', 'G4', 'D4']),
            (43.4, ['A2', 'E3', 'C4'], ['A3', 'C4', 'E4', 'C4']), (46.6, ['F2', 'C3', 'A3'], ['F3', 'A3', 'C4', 'A3'])]
    for ct, ch, arpn in prog:
        music.add(string_pad([hz(n_) for n_ in ch] + [hz(ch[0]) * 2], 3.9, 1.2, 1.4, 0.3, bright=2600), ct, 1.0, 0.0)
        p(ch[0], ct, 0.5, 6.0)
        for j in range(6):
            p(arpn[j % 4], ct + 0.5 + j * 0.5, 0.26 + 0.04 * (j % 2), 3.0, 0.2 * (-1) ** j)
    p('E5', 44.5, 0.34, 5.0, 0.2)
    p('C5', 47.6, 0.32, 5.0, 0.0)
    music.add(string_pad([hz('F3'), hz('A3'), hz('C4'), hz('E4')], 5.5, 1.2, 2.5, 0.26, bright=2400), 48.4, 1.0, 0.0)
    # 50-55 restrained as the train leaves
    for tt, nt, v in ((51.0, 'C5', .26), (52.4, 'A4', .24), (53.8, 'F4', .22)):
        p(nt, tt, v, 5.0)
    music.add(string_pad([hz('F2'), hz('C3'), hz('A3')], 6.0, 1.5, 3.0, 0.14, bright=1800), 50.8, 1.0, 0.0)
    # 55-60 final unresolved phrase: rises, suspends on D over Am, never lands
    for tt, nt, v in ((55.4, 'A4', .34), (56.5, 'C5', .34), (57.6, 'E5', .36)):
        p(nt, tt, v, 4.5, 0.1)
    p('D5', 58.7, 0.4, 3.0, 0.1)
    p('A2', 55.4, 0.34, 5.0)
    music.add(string_pad([hz('A2'), hz('E3'), hz('B3')], 4.7, 1.2, 2.6, 0.1, bright=1600), 55.3, 1.0, 0.0)

    music.b = reverb(music.b, 2.8, 0.42, 3)
    sfx.b = reverb(sfx.b, 1.6, 0.22, 4)
    amb.b = reverb(amb.b, 2.0, 0.18, 5)
    mix = music.b * 0.9 + sfx.b * 1.0 + amb.b * 1.0
    # fade in/out
    mix *= np.minimum(1, T / 0.6)[None, :]
    mix *= np.minimum(1, (DUR - T) / 0.25)[None, :]
    peak = np.abs(mix).max()
    mix = mix / peak * 0.89
    return mix


def write_wav(path, mix):
    pcm = (np.clip(mix.T, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as f:
        f.setnchannels(2)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm.tobytes())


if __name__ == '__main__':
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else '../out/soundtrack.wav'
    write_wav(out, build())
    print('wrote', out)
