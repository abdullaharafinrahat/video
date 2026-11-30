"""
LAST STOP AT VERMILION — 60.000s 44.1 kHz True-Stereo procedural soundscape & 3-act chamber score.

100% pure Python (NumPy + SciPy). Zero external audio samples.
Synchronized directly to core.wind_gust(t) and core.train_kinematics(t), with:
  - Musical score + reverb hard-cut at exact SEMAPHORE_RESET_T (54.200s)
  - Complete digital silence (0.000000 peak) from CUT_TO_BLACK_T (58.800s) to 60.000s.
"""
import math
import wave
import numpy as np
from scipy import signal
from core import (
    DUR, TAU,
    LEVER_PULL_T, SEMAPHORE_UP_T, PEBBLE_TREMOR_T,
    STEAM_RELEASE_T, WHISTLE_T, WHEEL_START_T, SEMAPHORE_RESET_T, CUT_TO_BLACK_T,
    clamp01, sstep, wind_gust, train_kinematics,
)

SR = 44100
NSAMP = int(round(DUR * SR))


def midi_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def pan_stereo(mono, pan):
    """Equal-power stereo panner: pan in [-1 (left), +1 (right)], scalar or array."""
    ang = (np.clip(pan, -1.0, 1.0) + 1.0) * (math.pi * 0.25)
    return np.cos(ang) * mono, np.sin(ang) * mono


def add_at(buf_l, buf_r, t0, sig_l, sig_r=None):
    if sig_r is None:
        sig_r = sig_l
    i0 = int(round(t0 * SR))
    if i0 >= NSAMP or i0 + len(sig_l) <= 0:
        return
    s0 = max(0, -i0)
    d0 = max(0, i0)
    n = min(len(sig_l) - s0, NSAMP - d0)
    if n > 0:
        buf_l[d0:d0 + n] += sig_l[s0:s0 + n]
        buf_r[d0:d0 + n] += sig_r[s0:s0 + n]


def stereo_canyon_reverb(sig_l, sig_r, wet=0.34):
    """Multi-tap sandstone canyon reflection network with high-shelf air absorption."""
    out_l = sig_l.copy()
    out_r = sig_r.copy()
    taps = [
        (0.067, 0.34, 0.22),
        (0.143, 0.24, 0.31),
        (0.268, 0.21, 0.16),
        (0.419, 0.14, 0.19),
        (0.641, 0.11, 0.09),
        (0.935, 0.07, 0.08),
    ]
    b_lp, a_lp = signal.butter(2, 2600.0 / (SR * 0.5), btype="low")
    filt_l = signal.lfilter(b_lp, a_lp, sig_l)
    filt_r = signal.lfilter(b_lp, a_lp, sig_r)

    wet_l = np.zeros_like(sig_l)
    wet_r = np.zeros_like(sig_r)
    for delay_s, gl, gr in taps:
        d = int(round(delay_s * SR))
        if d < len(sig_l):
            wet_l[d:] += filt_l[:-d] * gl + filt_r[:-d] * (gr * 0.45)
            wet_r[d:] += filt_r[:-d] * gr + filt_l[:-d] * (gl * 0.45)
    return out_l + wet * wet_l, out_r + wet * wet_r


# ========================================== INSTRUMENT SYNTHESIZERS
def synth_fingerpicked_guitar(freq, dur, vel=0.75, seed=1):
    """Warm Karplus-Strong / modal acoustic guitar note with wood-body resonance."""
    n = int(round((dur + 0.8) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)
    # Pluck harmonic series with frequency-dependent string damping
    harmonics = [1.0, 0.62, 0.38, 0.21, 0.14, 0.08, 0.045]
    for k, amp in enumerate(harmonics, start=1):
        fk = freq * k
        if fk > 11000.0:
            break
        tau_d = (1.65 / (1.0 + 0.38 * (k - 1))) * (220.0 / max(freq, 90.0)) ** 0.25
        env = (1.0 - np.exp(-t / 0.0045)) * np.exp(-t / tau_d)
        out += amp * env * np.sin(TAU * fk * t + (k * 0.7))

    # Subtle warm spruce top body thump on pluck transient
    rng = np.random.RandomState(seed)
    pluck_n = min(n, int(0.022 * SR))
    body = rng.randn(pluck_n) * np.exp(-np.arange(pluck_n) / (0.004 * SR))
    b_bp, a_bp = signal.butter(2, [140.0 / (SR * 0.5), 650.0 / (SR * 0.5)], btype="band")
    out[:pluck_n] += signal.lfilter(b_bp, a_bp, body) * 0.24
    return (out * vel * 0.22).astype(np.float32)


def synth_felt_piano(freq, dur, vel=0.65):
    """Intimate muted felt upright piano note with soft wool-hammer attack."""
    n = int(round((dur + 1.1) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    out = np.zeros(n, dtype=np.float64)
    for k, amp in enumerate([1.0, 0.42, 0.16, 0.06, 0.02], start=1):
        fk = freq * k * (1.0 + 0.00025 * k * k)  # gentle piano inharmonicity
        if fk > 8000.0:
            break
        tau = 2.1 / (1.0 + 0.55 * (k - 1))
        env = (1.0 - np.exp(-t / 0.014)) * np.exp(-t / tau)
        # Dual slightly detuned unison strings
        out += amp * env * 0.5 * (np.sin(TAU * fk * t) + np.sin(TAU * fk * 1.0009 * t + 0.4))
    return (out * vel * 0.20).astype(np.float32)


def synth_bowed_string(freq, dur, vel=0.75, vibrato_hz=5.1, vib_depth=0.0042, brightness=1.0):
    """Expressive bowed solo cello / viola with rosined bow-hair breath, vibrato & body formants."""
    n = int(round((dur + 0.45) * SR))
    t = np.arange(n, dtype=np.float64) / SR
    att = min(0.38, dur * 0.28)
    rel = 0.42
    env = sstep(0.0, att, t) * (1.0 - sstep(dur - 0.08, dur + rel - 0.05, t))

    vib_env = sstep(0.18, 0.65, t)
    phase_mod = (vib_depth * freq / vibrato_hz) * vib_env * np.sin(TAU * vibrato_hz * t)

    out = np.zeros(n, dtype=np.float64)
    amps = [1.0, 0.68, 0.44, 0.30, 0.20, 0.13, 0.08, 0.05]
    for k, amp in enumerate(amps, start=1):
        fk = freq * k
        if fk > 9500.0:
            break
        # Cello/viola wood body formant peaks around ~260 Hz and ~620 Hz
        formant = 1.0 + 0.55 * math.exp(-((fk - 260.0) / 130.0) ** 2) + 0.35 * math.exp(-((fk - 640.0) / 220.0) ** 2)
        tilt = (1.0 / (k ** (1.15 - 0.25 * brightness))) * formant
        out += amp * tilt * np.sin(TAU * fk * t + k * phase_mod)

    # Subtle rosined bow-hair friction whisper
    rng = np.random.RandomState(int(freq * 10) % 997)
    bow = rng.randn(n)
    b_bp, a_bp = signal.butter(2, [900.0 / (SR * 0.5), 3400.0 / (SR * 0.5)], btype="band")
    bow = signal.lfilter(b_bp, a_bp, bow) * 0.025 * env
    return ((out * env * 0.14 + bow) * vel).astype(np.float32)


# ========================================== FOLEY & RAILWAY SOUND DESIGN
def build_ambience_and_foley(t_grid):
    """Synthesizes true-stereo desert canyon wind, singing telegraph wires & all railway foley."""
    L = np.zeros(NSAMP, dtype=np.float32)
    R = np.zeros(NSAMP, dtype=np.float32)
    rng = np.random.RandomState(2026)

    # 1. Canyon Desert Wind + Aeolian Singing Telegraph Wires coupled to wind_gust(t)!
    gust_env = wind_gust(t_grid).astype(np.float32)
    for ch_buf, seed_w, f_lo, f_hi in ((L, 11, 110.0, 540.0), (R, 12, 125.0, 610.0)):
        r_w = np.random.RandomState(seed_w)
        wn = r_w.randn(NSAMP).astype(np.float32)
        b_w, a_w = signal.butter(2, [f_lo / (SR * 0.5), f_hi / (SR * 0.5)], btype="band")
        wind_band = signal.lfilter(b_w, a_w, wn).astype(np.float32)
        ch_buf += wind_band * (0.016 + 0.046 * (gust_env ** 1.4))

    # Singing copper telegraph wires on right (+X) swelling gently on gusts (D3-A3-D4 aeolian harmonics)
    wire_sig = (
        0.50 * np.sin(TAU * 146.83 * t_grid + 0.4 * np.sin(t_grid * 0.7))
        + 0.32 * np.sin(TAU * 220.00 * t_grid + 0.5 * np.sin(t_grid * 0.9 + 1.0))
        + 0.18 * np.sin(TAU * 293.66 * t_grid + 0.6 * np.sin(t_grid * 1.1 + 2.0))
    ).astype(np.float32) * (0.004 + 0.013 * (gust_env ** 1.8))
    wl, wr = pan_stereo(wire_sig, 0.42)
    L += wl
    R += wr

    # 2. Shot 3 (9.5 – 13.5s): Crisp Antique Brass Pocket-Watch Escapement Ticks!
    for sec_t in (10.0, 11.0, 12.0, 13.0):
        # Main escapement 'TICK' + subtle pallet-fork 'tock' 0.50s later
        for sub_off, amp_t, f_res in ((0.0, 0.24, 4200.0), (0.50, 0.13, 3500.0)):
            tt = sec_t + sub_off
            if 9.52 <= tt <= 13.48:
                n_tk = int(0.035 * SR)
                st = np.arange(n_tk) / SR
                click = (
                    np.exp(-st / 0.0018) * np.sin(TAU * f_res * st) * 0.7
                    + np.exp(-st / 0.0045) * np.sin(TAU * 1850.0 * st) * 0.4
                ).astype(np.float32) * amp_t
                tl_s, tr_s = pan_stereo(click, -0.08)
                add_at(L, R, tt, tl_s, tr_s)

    # 3. Shot 5 (18.40s Lever Throw & 19.05s Semaphore Blade Lock)
    # Ratchet scrape & heavy iron lever throw at 18.30..18.70s
    n_lev = int(0.45 * SR)
    st = np.arange(n_lev) / SR
    scrape = rng.randn(n_lev) * np.exp(-((st - 0.18) / 0.14) ** 2)
    b_s, a_s = signal.butter(2, [420.0 / (SR * 0.5), 2200.0 / (SR * 0.5)], btype="band")
    lev_sig = signal.lfilter(b_s, a_s, scrape) * 0.16
    # Heavy latch clank at 18.42s
    lev_sig += np.exp(-np.maximum(0.0, st - 0.16) / 0.028) * (st >= 0.16) * (
        0.26 * np.sin(TAU * 310.0 * st) + 0.18 * np.sin(TAU * 780.0 * st)
    )
    ll, lr = pan_stereo(lev_sig.astype(np.float32), -0.32)
    add_at(L, R, 18.26, ll, lr)

    # Semaphore mast mechanical lock clunk at SEMAPHORE_UP_T (19.05s)
    n_sem = int(0.32 * SR)
    st = np.arange(n_sem) / SR
    sem_up = np.exp(-st / 0.038) * (
        0.24 * np.sin(TAU * 245.0 * st) + 0.16 * np.sin(TAU * 612.0 * st) + 0.10 * np.sin(TAU * 1340.0 * st)
    )
    sl, sr_ = pan_stereo(sem_up.astype(np.float32), 0.25)
    add_at(L, R, SEMAPHORE_UP_T, sl, sr_)

    # 4. Shot 6 (21.8 – 25.5s): Sub-Bass Steel Rail Hum + Chattering Quartz Pebbles!
    i6_0, i6_1 = int(21.6 * SR), int(25.5 * SR)
    t6 = t_grid[i6_0:i6_1]
    u6 = sstep(21.8, 25.4, t6)
    rail_hum = (
        0.65 * np.sin(TAU * (52.0 + 8.0 * u6) * t6)
        + 0.35 * np.sin(TAU * (104.0 + 16.0 * u6) * t6)
    ).astype(np.float32) * (0.095 * (u6 ** 1.4))
    L[i6_0:i6_1] += rail_hum
    R[i6_0:i6_1] += rail_hum

    # Pebbles chattering rapidly on iron tie-plate (22.40 .. 25.45s)
    t_peb = PEBBLE_TREMOR_T
    while t_peb < 25.45:
        prog = (t_peb - PEBBLE_TREMOR_T) / 3.05
        n_p = int(0.022 * SR)
        sp = np.arange(n_p) / SR
        f_p = rng.uniform(2400.0, 5200.0)
        plink = np.exp(-sp / 0.0028) * (
            0.7 * np.sin(TAU * f_p * sp) + 0.3 * np.sin(TAU * (f_p * 1.63) * sp)
        ) * (0.03 + 0.11 * prog) * rng.uniform(0.6, 1.1)
        pl, pr = pan_stereo(plink.astype(np.float32), rng.uniform(-0.15, 0.35))
        add_at(L, R, t_peb, pl, pr)
        t_peb += rng.uniform(0.028, 0.095) * (1.15 - 0.55 * prog)

    # 5. Steam Locomotive Arrival (25.5..31.2s) & Departure (41.0..52.5s) synced to wheel_theta(t)!
    # Sample train kinematics at 240 Hz control rate and trigger exact 4-chuff-per-rev steam bursts!
    dt_c = 1.0 / 240.0
    prev_q = None
    for tc in np.arange(24.8, 52.8, dt_c):
        z_n, v_m, th = train_kinematics(tc)
        q_idx = int(math.floor(th / (TAU * 0.25)))  # 4 cylinder exhaust strokes per wheel revolution!
        if prev_q is not None and q_idx > prev_q and v_m > 0.12:
            # Synthesize authentic filtered steam exhaust CHUFF!
            chuff_dur = float(np.clip(0.32 / (1.0 + v_m * 0.22), 0.075, 0.30))
            nc = int(chuff_dur * SR)
            sc_t = np.arange(nc) / SR
            env_c = (1.0 - np.exp(-sc_t / 0.009)) * np.exp(-sc_t / (chuff_dur * 0.42))
            ns = rng.randn(nc)
            b_ch, a_ch = signal.butter(2, [110.0 / (SR * 0.5), 1450.0 / (SR * 0.5)], btype="band")
            chuff = signal.lfilter(b_ch, a_ch, ns) * env_c
            # Low chest thump on heavy initial departure chuffs (41.0..44.5s)
            if 40.9 <= tc <= 45.0:
                chuff += 0.45 * np.exp(-sc_t / 0.055) * np.sin(TAU * 68.0 * sc_t)

            # Distance attenuation & stereo pan following locomotive Z!
            dist_m = math.hypot(z_n - 2.0, 5.5)
            atten = min(1.0, 9.5 / dist_m)
            # Accent every 4th beat slightly like a real 2-cylinder locomotive
            accent = 1.18 if (q_idx % 4 == 0) else 0.92
            pan_v = float(np.clip((z_n - 6.0) / 22.0, -0.75, 0.80))
            cl, cr = pan_stereo((chuff * 0.20 * atten * accent).astype(np.float32), pan_v)
            add_at(L, R, tc, cl, cr)
        prev_q = q_idx

    # Metallic brake-shoe flange squeal during Shot 7 arrival (26.3 .. 30.6s)
    ib0, ib1 = int(26.2 * SR), int(30.8 * SR)
    tb = t_grid[ib0:ib1]
    b_env = sstep(26.3, 27.3, tb) * (1.0 - sstep(29.7, 30.7, tb))
    squeal = (
        0.55 * np.sin(TAU * (2860.0 - 45.0 * (tb - 26.2)) * tb + 1.8 * np.sin(tb * 7.0))
        + 0.30 * np.sin(TAU * (4190.0 - 60.0 * (tb - 26.2)) * tb)
    ).astype(np.float32) * (0.026 * b_env)
    ql, qr = pan_stereo(squeal, np.linspace(-0.45, 0.35, len(tb)).astype(np.float32))
    L[ib0:ib1] += ql
    R[ib0:ib1] += qr

    # 6. Shot 8 (31.00s): Lush Wide-Stereo Cylinder Steam Release Hiss!
    is0, is1 = int(30.85 * SR), int(34.6 * SR)
    ts = t_grid[is0:is1]
    st_env = sstep(30.90, 31.22, ts) * np.exp(-np.maximum(0.0, ts - 31.25) / 1.45)
    for ch_b, sd, f_hi_s in ((L, 81, 5800.0), (R, 82, 6400.0)):
        rs = np.random.RandomState(sd)
        b_st, a_st = signal.butter(2, [650.0 / (SR * 0.5), f_hi_s / (SR * 0.5)], btype="band")
        hiss = signal.lfilter(b_st, a_st, rs.randn(len(ts))).astype(np.float32)
        ch_b[is0:is1] += hiss * (0.085 * st_env)

    # 7. Shot 10 (40.10s): Iconic 3-Chime Brass Canyon Steam Whistle (Long + Short)!
    whistle_L = np.zeros(NSAMP, dtype=np.float32)
    whistle_R = np.zeros(NSAMP, dtype=np.float32)
    for w_t0, w_dur in ((WHISTLE_T, 0.85), (WHISTLE_T + 1.05, 0.42)):
        nw = int((w_dur + 0.25) * SR)
        sw = np.arange(nw) / SR
        w_env = sstep(0.0, 0.055, sw) * (1.0 - sstep(w_dur - 0.06, w_dur + 0.16, sw))
        # Slightly overblown D-minor-7th 3-chamber brass steam whistle (D4, F4, A4, C5)
        chord = np.zeros(nw, dtype=np.float64)
        for wf, wa in ((293.66, 0.42), (349.23, 0.34), (440.00, 0.30), (523.25, 0.22)):
            bend = 1.0 - 0.012 * np.exp(-sw / 0.04)  # steam pressure pitch scoop on attack!
            chord += wa * (
                np.sin(TAU * wf * bend * sw)
                + 0.32 * np.sin(TAU * wf * 2.0 * bend * sw)
                + 0.12 * np.sin(TAU * wf * 3.0 * bend * sw)
            )
        # Add airy steam-jet turbulence to whistle
        jet = signal.lfilter(*signal.butter(2, [1200 / (SR * 0.5), 4200 / (SR * 0.5)], btype="band"), rng.randn(nw))
        w_sig = ((chord * 0.20 + jet * 0.035) * w_env).astype(np.float32)
        wl_s, wr_s = pan_stereo(w_sig, 0.18)
        add_at(whistle_L, whistle_R, w_t0, wl_s, wr_s)

    # Send steam whistle through wide sandstone canyon echo!
    whistle_L, whistle_R = stereo_canyon_reverb(whistle_L, whistle_R, wet=0.58)
    L += whistle_L
    R += whistle_R

    # 8. Shot 11 (43.5 – 47.3s): Rhythmic Coach-Window Aerodynamic Whoosh & Rail-Joint Clack!
    iw0, iw1 = int(43.4 * SR), int(47.6 * SR)
    tw = t_grid[iw0:iw1]
    # Compute z_nose vectorized approximation for smooth aerodynamic window pulses
    dt_dep = np.maximum(0.0, tw - WHEEL_START_T)
    z_vec = 12.0 + 0.5 * 1.22 * (dt_dep ** 2)
    z_rel_v = z_vec - 15.0
    in_tr = sstep(-0.5, 0.8, z_rel_v) * (1.0 - sstep(29.8, 31.8, z_rel_v))
    pulse = np.maximum(0.0, np.sin((z_rel_v / 1.65) * TAU)) ** 2.0 * in_tr
    whoosh_n = signal.lfilter(*signal.butter(2, [180 / (SR * 0.5), 950 / (SR * 0.5)], btype="band"), rng.randn(len(tw)))
    whl, whr = pan_stereo((whoosh_n * pulse * 0.085).astype(np.float32), 0.55)
    L[iw0:iw1] += whl
    R[iw0:iw1] += whr

    # Classic railroad 'clack-clack ... clack-clack' wheel joints across Shot 11..12!
    for joint_z in np.arange(16.0, 58.0, 9.2):
        # Solve 12.0 + 0.61 * dt^2 = joint_z + offset for front & rear bogie axles
        for axle_off, amp_j in ((16.0, 0.11), (17.8, 0.09), (38.0, 0.08), (39.8, 0.07)):
            dz_j = (joint_z + axle_off) - 12.0
            if dz_j > 0:
                t_j = WHEEL_START_T + math.sqrt(dz_j / 0.61)
                if 43.4 <= t_j <= 51.8:
                    nj = int(0.045 * SR)
                    sj = np.arange(nj) / SR
                    atten_j = max(0.18, 1.0 - (t_j - 43.4) / 9.5)
                    clack = np.exp(-sj / 0.006) * (
                        0.6 * np.sin(TAU * 480.0 * sj) + 0.4 * np.sin(TAU * 1120.0 * sj)
                    ) * amp_j * atten_j
                    jl, jr = pan_stereo(clack.astype(np.float32), 0.45)
                    add_at(L, R, t_j, jl, jr)

    # 9. Shot 13 (exact SEMAPHORE_RESET_T = 54.200s): Crisp Mechanical Iron Reset CLACK!
    n_cl = int(0.36 * SR)
    sc_l = np.arange(n_cl) / SR
    reset_clack = (
        np.exp(-sc_l / 0.0035) * np.sin(TAU * 1920.0 * sc_l) * 0.34
        + np.exp(-sc_l / 0.018) * np.sin(TAU * 420.0 * sc_l) * 0.32
        + np.exp(-sc_l / 0.055) * np.sin(TAU * 186.0 * sc_l) * 0.24
    ).astype(np.float32)
    rl, rr = pan_stereo(reset_clack, -0.10)
    add_at(L, R, SEMAPHORE_RESET_T, rl, rr)

    # 10. Shot 14 (56.8..58.2s): Two soft wooden bootsteps as Elias walks back to the depot
    for bt, b_amp in ((56.95, 0.075), (57.85, 0.055)):
        nb = int(0.09 * SR)
        sb = np.arange(nb) / SR
        step_s = np.exp(-sb / 0.016) * (0.7 * np.sin(TAU * 128.0 * sb) + 0.3 * np.sin(TAU * 290.0 * sb)) * b_amp
        bl, br_ = pan_stereo(step_s.astype(np.float32), -0.25)
        add_at(L, R, bt, bl, br_)

    return L, R


# ========================================== THREE-ACT CHAMBER SCORE
def build_musical_score():
    """
    Original 3-movement chamber score in D Aeolian / F Major (desert Americana-chamber):
      - Act I  (0.4 – 21.5s) : Fingerpicked acoustic guitar + sparse felt piano
      - Act II (21.5 – 43.5s): Swelling viola harmony + lyrical solo cello (window farewell)
      - Act III(43.5 – 54.2s): Soaring high cello cantabile over guitar -> HARD CUT at 54.200s!
    """
    sL = np.zeros(NSAMP, dtype=np.float32)
    sR = np.zeros(NSAMP, dtype=np.float32)

    # Chord progression patterns (t_bar, duration, [guitar_arp_midi...], piano_top_midi)
    # Key: D minor / Bb Lydian / F Major — poignant, spacious, sun-drenched & nostalgic
    bars = [
        # --- ACT I: Lonely Whistle-Stop & Golden Hour ---
        (0.45,  4.2, [50, 57, 62, 64, 65, 62], 74),   # Dm9
        (4.80,  4.2, [46, 53, 58, 62, 65, 58], 72),   # Bbmaj7
        (9.20,  4.1, [41, 48, 57, 60, 65, 60], 69),   # Fmaj7 (watch ticking)
        (13.50, 4.0, [45, 52, 57, 60, 64, 57], 76),   # Am7 / C (Clara close-up)
        (17.60, 3.8, [43, 50, 55, 58, 62, 65], 74),   # Gm9 (lever pull)

        # --- ACT II: Tremor, Steam Arrival & Coach Window ---
        (21.60, 3.9, [50, 57, 62, 65, 69, 65], 77),   # Dm
        (25.60, 4.8, [46, 53, 60, 62, 65, 69], 81),   # Bbadd9 (locomotive charges in!)
        (30.60, 4.3, [41, 53, 57, 60, 65, 69], 79),   # Fmaj9 (parting white steam)
        (35.05, 4.4, [46, 53, 58, 62, 65, 70], 77),   # Bbmaj7 (Clara fingertips on glass!)
        (39.55, 3.9, [45, 52, 57, 61, 64, 69], 76),   # A7sus4 -> A7 (whistle & departure)

        # --- ACT III: Strobing Windows & Receding Ruby Tail-Lamps ---
        (43.55, 4.8, [50, 57, 62, 65, 69, 74], 81),   # Dm9 (golden window strobe on Elias!)
        (48.50, 5.5, [46, 53, 58, 62, 65, 69], 77),   # Bbmaj9 -> suspended unresolved air!
    ]

    for b_idx, (tb, bdur, arp, p_note) in enumerate(bars):
        step = min(0.58, bdur / (len(arp) + 0.5))
        for k, m_note in enumerate(arp):
            nt = tb + k * step
            if nt >= SEMAPHORE_RESET_T - 0.15:
                break
            vel = 0.68 if k == 0 else 0.50
            g_sig = synth_fingerpicked_guitar(midi_hz(m_note), min(2.4, bdur - k * step + 0.6), vel=vel, seed=b_idx * 10 + k)
            gl, gr = pan_stereo(g_sig, -0.26 + 0.06 * (k % 3))
            add_at(sL, sR, nt, gl, gr)

        # Sparse luminous felt-piano bell tone on beat 2.5 of each bar
        pt = tb + step * 2.0
        if pt < SEMAPHORE_RESET_T - 0.25:
            p_sig = synth_felt_piano(midi_hz(p_note), 2.8, vel=0.56)
            pl, pr = pan_stereo(p_sig, 0.28)
            add_at(sL, sR, pt, pl, pr)

    # Warm bowed viola harmonic pad entering from Shot 4 onward (13.6 .. 54.1s)
    viola_pads = [
        (13.6, 3.8, 60, 0.36),
        (17.6, 3.8, 58, 0.40),
        (21.6, 3.8, 57, 0.45),
        (25.6, 4.8, 58, 0.55),
        (30.6, 4.3, 60, 0.52),
        (35.1, 4.3, 62, 0.56),
        (39.6, 3.8, 64, 0.54),
        (43.6, 4.8, 65, 0.60),
        (48.5, 5.6, 62, 0.55),
    ]
    for vt, vdur, vm, vvel in viola_pads:
        v_sig = synth_bowed_string(midi_hz(vm), vdur, vel=vvel, vibrato_hz=4.6, vib_depth=0.0032, brightness=0.55)
        vl, vr = pan_stereo(v_sig, -0.18)
        add_at(sL, sR, vt, vl, vr)

    # Expressive Solo Cello Lyrical Voice (Enters softly in Act I close-up, blooms in Acts II & III!)
    cello_phrases = [
        # Shot 4: Clara's quiet resolve
        (13.8, 1.9, 57, 0.52),   # A3
        (15.7, 1.7, 60, 0.56),   # C4
        # Shot 7–8: Locomotive arrival & steam platform
        (25.7, 2.3, 62, 0.68),   # D4
        (28.1, 2.3, 65, 0.74),   # F4
        (30.7, 2.2, 64, 0.68),   # E4
        (33.0, 1.9, 60, 0.62),   # C4
        # Shot 9: Intimate fingers-on-window farewell!
        (35.2, 2.1, 65, 0.76),   # F4
        (37.4, 2.0, 64, 0.72),   # E4
        (39.6, 3.6, 62, 0.70),   # D4
        # Shot 11–12: Soaring A-string cantabile during golden window strobe & ruby tail-lamps!
        (43.6, 2.2, 69, 0.86),   # A4 (soaring peak!)
        (45.9, 2.4, 67, 0.80),   # G4
        (48.5, 2.6, 65, 0.78),   # F4
        (51.2, 3.2, 64, 0.74),   # E4 (unresolved 9th over Bb — cut mid-breath at 54.200s!)
    ]
    for ct, cdur, cm, cvel in cello_phrases:
        c_sig = synth_bowed_string(midi_hz(cm), cdur, vel=cvel, vibrato_hz=5.2, vib_depth=0.0048, brightness=0.95)
        cl, cr = pan_stereo(c_sig, 0.14)
        add_at(sL, sR, ct, cl, cr)

    # Apply lush sandstone canyon stereo reverb to the entire chamber ensemble
    sL, sR = stereo_canyon_reverb(sL, sR, wet=0.38)

    # EXACT NARRATIVE HARD CUT OF MUSICAL SCORE + REVERB AT 54.200s (SEMAPHORE RESET CLACK)!
    cut_idx = int(round(SEMAPHORE_RESET_T * SR))
    fade_n = int(0.018 * SR)  # 18ms anti-click micro-taper right into the iron clack transient
    sL[cut_idx - fade_n:cut_idx] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    sR[cut_idx - fade_n:cut_idx] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)
    sL[cut_idx:] = 0.0
    sR[cut_idx:] = 0.0

    return sL, sR


def render_soundtrack(out_path="last_stop.wav"):
    t_grid = np.arange(NSAMP, dtype=np.float64) / SR
    amb_L, amb_R = build_ambience_and_foley(t_grid)
    mus_L, mus_R = build_musical_score()

    mix_L = amb_L + mus_L
    mix_R = amb_R + mus_R

    # Gentle fade-in over first 0.35s & gentle wind taper before exact hard cut at 58.800s
    fi_n = int(0.35 * SR)
    mix_L[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)
    mix_R[:fi_n] *= np.linspace(0.0, 1.0, fi_n, dtype=np.float32)

    i_black = int(round(CUT_TO_BLACK_T * SR))
    taper_n = int(0.06 * SR)
    mix_L[i_black - taper_n:i_black] *= np.linspace(1.0, 0.0, taper_n, dtype=np.float32)
    mix_R[i_black - taper_n:i_black] *= np.linspace(1.0, 0.0, taper_n, dtype=np.float32)
    mix_L[i_black:] = 0.0
    mix_R[i_black:] = 0.0

    # Master soft-knee peak normalization to -1.2 dBFS (preserving zero tail!)
    peak = float(max(np.max(np.abs(mix_L)), np.max(np.abs(mix_R)), 1e-6))
    gain = 0.87 / peak
    mix_L = np.tanh(mix_L * gain * 1.06) / math.tanh(1.06)
    mix_R = np.tanh(mix_R * gain * 1.06) / math.tanh(1.06)
    mix_L[i_black:] = 0.0
    mix_R[i_black:] = 0.0

    stereo_i16 = np.empty((NSAMP, 2), dtype=np.int16)
    stereo_i16[:, 0] = np.clip(mix_L * 32767.0, -32767, 32767).astype(np.int16)
    stereo_i16[:, 1] = np.clip(mix_R * 32767.0, -32767, 32767).astype(np.int16)

    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo_i16.tobytes())

    print(f"wrote stereo soundtrack -> {out_path} ({DUR:.3f}s, 2ch @ {SR}Hz, peak_in={peak:.3f})")


if __name__ == "__main__":
    render_soundtrack()
