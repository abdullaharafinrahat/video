"""
audio.py — 100% Procedural stereo sound design and minimalist musical score
for THE DOOR AT THE END OF THE OCEAN (60.0s, 44.1 kHz stereo WAV).

Environmental layers:
  - Gentle ocean waves & shallow lapping water
  - Synchronized footstep splashes around the protagonist's ankles
  - Distant ocean wind & soft coat cloth rustle
  - Metallic door handle latch & aged wooden door creak
  - Warm interior room tone & crisp paper-boat folding foley

Musical score:
  - 00:00–00:14: Sparse felt-piano notes over ocean ambience
  - 00:14–00:30: Warm atmospheric strings & harmonic progression during the journey
  - 00:30–00:47: Restrained, intimate emotional recognition theme (piano + strings)
  - 00:47–00:55: Harmonic fullness dissolves as the room disappears
  - 00:55–01:00: Minimal piano & ocean surf; final note remains unresolved
"""
import os
import math
import wave
import numpy as np
from scipy.signal import butter, lfilter
from core import DURATION, wind_gust, seg
from shots import FOOTSTEP_EVENTS

SR = 44100
N_SAMPLES = int(SR * DURATION)


def _lp(sig, cutoff_hz, order=2):
    nyq = 0.5 * SR
    b, a = butter(order, min(max(cutoff_hz / nyq, 0.0005), 0.98), btype="low")
    return lfilter(b, a, sig).astype(np.float32)


def _bp(sig, lo_hz, hi_hz, order=2):
    nyq = 0.5 * SR
    lo = min(max(lo_hz / nyq, 0.0005), 0.95)
    hi = min(max(hi_hz / nyq, lo + 0.001), 0.98)
    b, a = butter(order, [lo, hi], btype="band")
    return lfilter(b, a, sig).astype(np.float32)


def _midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def _add_stereo(buf_L, buf_R, t0, sig, pan=0.0, gain=1.0):
    """Mixes mono `sig` into stereo buffers at `t0` seconds with equal-power pan in [-1..1]."""
    i0 = max(0, int(round(t0 * SR)))
    if i0 >= N_SAMPLES:
        return
    n = min(len(sig), N_SAMPLES - i0)
    if n <= 0:
        return
    ang = (pan + 1.0) * (math.pi * 0.25)
    gL = gain * math.cos(ang)
    gR = gain * math.sin(ang)
    buf_L[i0 : i0 + n] += sig[:n] * gL
    buf_R[i0 : i0 + n] += sig[:n] * gR


def _piano_note(freq, dur, vel=0.5):
    """Synthesizes a warm, intimate felt-piano tone with soft hammer transient and harmonic decay."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    attack = 1.0 - np.exp(-t / 0.014)
    out = np.zeros(n, dtype=np.float32)
    harmonics = [
        (1.0, 1.00, 1.8),
        (2.0, 0.42, 2.7),
        (3.0, 0.18, 3.8),
        (4.0, 0.07, 5.2),
        (5.0, 0.03, 6.8),
    ]
    for mult, amp, decay in harmonics:
        # Slight inharmonicity & warm stereo chorus detuning
        f_h = freq * mult * (1.0 + 0.00018 * (mult ** 2))
        env = np.exp(-t * decay / max(dur * 0.45, 0.6))
        out += amp * np.sin(2.0 * np.pi * f_h * t) * env

    # Soft felt hammer thump
    thump = np.sin(2.0 * np.pi * 115.0 * t) * np.exp(-t * 48.0) * 0.14
    fade_out = np.clip((dur - t) / 0.15, 0.0, 1.0)
    return (out + thump) * attack * fade_out * vel


def _string_pad(freq, dur, gain=0.25, fade_in=1.2, fade_out=1.6, dissolve_tail=False):
    """Synthesizes warm bowed chamber strings (cello/viola/violin ensemble)."""
    n = int(SR * dur)
    t = np.arange(n, dtype=np.float32) / SR
    vib = 0.0028 * np.sin(2.0 * np.pi * 4.6 * t)
    sig = np.zeros(n, dtype=np.float32)
    for detune in (-0.0022, 0.0, 0.0024):
        phase_rate = freq * (1.0 + detune + vib)
        ph = 2.0 * np.pi * np.cumsum(phase_rate) / SR
        sig += (
            0.65 * np.sin(ph)
            + 0.24 * np.sin(2.0 * ph + 0.4)
            + 0.08 * np.sin(3.0 * ph + 1.1)
            + 0.03 * np.sin(4.0 * ph)
        )
    sig /= 3.0
    env_in = np.clip(t / max(fade_in, 0.05), 0.0, 1.0) ** 1.5
    env_out = np.clip((dur - t) / max(fade_out, 0.05), 0.0, 1.0) ** 1.5
    if dissolve_tail:
        # Progressive low-pass darkening as the memory room dissolves
        sig = _lp(sig, 680.0) * (1.0 - 0.55 * (t / dur))
    return sig * env_in * env_out * gain


def _apply_reverb(L, R):
    """Warm stereo multi-tap cathedral/oceanic reverb."""
    out_L = L.copy()
    out_R = R.copy()
    taps = [
        (0.073, 0.24, 0.18),
        (0.137, 0.19, 0.22),
        (0.229, 0.15, 0.14),
        (0.353, 0.11, 0.13),
        (0.509, 0.08, 0.09),
        (0.733, 0.05, 0.06),
    ]
    wet_L = np.zeros_like(L)
    wet_R = np.zeros_like(R)
    for delay_s, g1, g2 in taps:
        d = int(delay_s * SR)
        if d < len(L):
            wet_L[d:] += L[:-d] * g1 + R[:-d] * g2 * 0.5
            wet_R[d:] += R[:-d] * g1 + L[:-d] * g2 * 0.5
    wet_L = _lp(wet_L, 2600.0)
    wet_R = _lp(wet_R, 2600.0)
    return out_L + wet_L * 0.48, out_R + wet_R * 0.48


def generate_audio(out_wav_path):
    """Synthesizes the complete 60.0s stereo soundtrack and writes `out_wav_path`."""
    rng = np.random.default_rng(2026)
    t_full = np.arange(N_SAMPLES, dtype=np.float32) / SR

    amb_L = np.zeros(N_SAMPLES, dtype=np.float32)
    amb_R = np.zeros(N_SAMPLES, dtype=np.float32)
    mus_L = np.zeros(N_SAMPLES, dtype=np.float32)
    mus_R = np.zeros(N_SAMPLES, dtype=np.float32)

    # 1. Gentle Ocean Waves & Lapping Shallow Water
    raw_L = rng.standard_normal(N_SAMPLES).astype(np.float32)
    raw_R = rng.standard_normal(N_SAMPLES).astype(np.float32)
    surf_low_L = _lp(raw_L, 240.0)
    surf_low_R = _lp(raw_R, 240.0)
    surf_mid_L = _bp(raw_L, 220.0, 1150.0)
    surf_mid_R = _bp(raw_R, 220.0, 1150.0)

    # Slow rhythmic wave swell (period ~7.2 seconds)
    swell_env = 0.52 + 0.34 * np.sin(2.0 * np.pi * t_full / 7.2 - 0.6) + 0.14 * np.sin(2.0 * np.pi * t_full / 4.3)
    # Slightly quieter ocean when focused inside the warm memory room (30..47s)
    room_duck = 1.0 - 0.38 * (seg(t_full[0], 30.0, 32.0) if False else np.clip((t_full - 29.5) / 2.5, 0.0, 1.0) * (1.0 - np.clip((t_full - 47.0) / 4.0, 0.0, 1.0)))

    amb_L += (surf_low_L * 0.14 + surf_mid_L * 0.055 * swell_env) * room_duck
    amb_R += (surf_low_R * 0.14 + surf_mid_R * 0.055 * swell_env) * room_duck

    # 2. Distant Ocean Wind & Soft Coat Cloth Movement
    t_coarse = np.linspace(0.0, DURATION, 600, dtype=np.float32)
    gust_coarse = np.array([wind_gust(float(x)) for x in t_coarse], dtype=np.float32)
    gust_env = np.interp(t_full, t_coarse, gust_coarse).astype(np.float32)

    wind_L = _bp(rng.standard_normal(N_SAMPLES).astype(np.float32), 180.0, 680.0) * gust_env * 0.045 * room_duck
    wind_R = _bp(rng.standard_normal(N_SAMPLES).astype(np.float32), 180.0, 680.0) * gust_env * 0.045 * room_duck
    cloth_rustle = _bp(rng.standard_normal(N_SAMPLES).astype(np.float32), 750.0, 2400.0) * np.maximum(0.0, gust_env - 0.48) * 0.025 * room_duck
    amb_L += wind_L + cloth_rustle * 0.6
    amb_R += wind_R + cloth_rustle * 0.4

    # 3. Synchronized Shallow-Water Footsteps around the Protagonist's Feet
    for idx, (t_step, fx, fz, amp) in enumerate(FOOTSTEP_EVENTS):
        dur_s = 0.42
        ns = int(SR * dur_s)
        ts = np.arange(ns, dtype=np.float32) / SR
        n_burst = rng.standard_normal(ns).astype(np.float32)
        # Low water push + crisp shallow ankle splash + droplet tail
        splash_body = _bp(n_burst, 280.0, 1450.0) * np.exp(-ts * 11.5)
        splash_crisp = _bp(n_burst, 1400.0, 4200.0) * np.exp(-ts * 19.0) * 0.55
        droplet_f = 920.0 + 180.0 * (idx % 4)
        droplet = np.sin(2.0 * np.pi * droplet_f * ts * (1.0 + 0.35 * ts)) * np.exp(-ts * 28.0) * 0.12
        step_sig = (splash_body + splash_crisp + droplet) * (1.0 - np.exp(-ts / 0.008)) * amp * 0.16
        # Distance attenuation in wide Shot 01 vs closer Shot 02/03/04
        dist_gain = 0.45 if t_step < 7.0 else (0.75 if t_step < 14.0 else 1.0)
        _add_stereo(amb_L, amb_R, t_step, step_sig, pan=float(fx * 1.2), gain=dist_gain)

    # 4. Door Handle Latch & Subtle Wooden Door Creaking (Shot 04: 26.4s .. 29.8s)
    # 4a. Soft metallic handle touch & latch release at 26.45s
    n_latch = int(SR * 0.22)
    tl = np.arange(n_latch, dtype=np.float32) / SR
    latch_sig = (
        np.sin(2.0 * np.pi * 640.0 * tl) * np.exp(-tl * 38.0) * 0.4
        + np.sin(2.0 * np.pi * 1480.0 * tl) * np.exp(-tl * 55.0) * 0.25
        + _bp(rng.standard_normal(n_latch).astype(np.float32), 400.0, 2200.0) * np.exp(-tl * 32.0) * 0.35
    ) * 0.09
    _add_stereo(amb_L, amb_R, 26.45, latch_sig, pan=0.18, gain=1.0)

    # 4b. Aged wooden door creak (27.35s .. 29.65s)
    dur_creak = 2.30
    nc = int(SR * dur_creak)
    tc = np.arange(nc, dtype=np.float32) / SR
    f_creak = 195.0 - 42.0 * (tc / dur_creak) + 14.0 * np.sin(2.0 * np.pi * 3.2 * tc)
    ph_c = 2.0 * np.pi * np.cumsum(f_creak) / SR
    wood_res = (
        0.55 * np.sin(ph_c)
        + 0.28 * np.sin(2.0 * ph_c + 0.5)
        + 0.14 * np.sin(3.0 * ph_c)
    ) * (0.6 + 0.4 * np.sin(2.0 * np.pi * 11.0 * tc))
    creak_env = np.sin(np.pi * tc / dur_creak) ** 1.4
    creak_sig = _bp(wood_res.astype(np.float32), 140.0, 950.0) * creak_env * 0.055
    _add_stereo(amb_L, amb_R, 27.35, creak_sig, pan=-0.12, gain=1.0)

    # 5. Quiet Warm Interior Room Ambience (30.0s .. 51.0s) & Subtle Paper Movement
    room_env = np.clip((t_full - 28.5) / 2.5, 0.0, 1.0) * (1.0 - np.clip((t_full - 47.5) / 5.5, 0.0, 1.0))
    room_tone = (
        0.5 * np.sin(2.0 * np.pi * 110.0 * t_full)
        + 0.3 * np.sin(2.0 * np.pi * 164.8 * t_full)
        + 0.2 * np.sin(2.0 * np.pi * 220.0 * t_full)
    ) * room_env * 0.012
    amb_L += room_tone
    amb_R += room_tone

    # Delicate paper folding & placement foley
    paper_times = [
        (31.2, 0.18, 0.045),  # Child folding paper boat
        (32.9, 0.16, 0.042),
        (34.2, 0.18, 0.038),
        (41.3, -0.25, 0.040), # Man lifting paper boat in his hand
        (42.4, 0.15, 0.048),  # Child setting paper boat onto wooden table
        (56.65, 0.10, 0.065), # Man gently placing paper boat onto the ocean water
    ]
    for tp, pan_p, gain_p in paper_times:
        np_s = int(SR * 0.24)
        tps = np.arange(np_s, dtype=np.float32) / SR
        p_noise = _bp(rng.standard_normal(np_s).astype(np.float32), 1600.0, 5800.0)
        p_env = np.sin(np.pi * tps / 0.24) ** 2
        _add_stereo(amb_L, amb_R, tp, p_noise * p_env, pan=pan_p, gain=gain_p)

    # 6. Musical Score — Minimalist Cinematic Piano & Atmospheric Strings
    # Key center: D minor / F major9 (wistful, restrained, philosophical)
    # MIDI notes: D3=50, A3=57, C4=60, D4=62, E4=64, F4=65, G4=67, A4=69, C5=72, D5=74, E5=76
    piano_score = [
        # Act I (00:00–00:14): Sparse, solitary piano notes over the vast ocean
        (1.4, 62, 4.2, 0.26, -0.15),   # D4
        (3.8, 69, 4.5, 0.24, 0.18),    # A4
        (6.2, 65, 4.8, 0.25, -0.10),   # F4
        (8.8, 64, 4.2, 0.23, 0.12),    # E4 (as the door appears in the distance)
        (11.2, 62, 4.6, 0.25, -0.08),  # D4
        (12.6, 57, 4.2, 0.20, -0.22),  # A3

        # Act II Part A (00:14–00:30): The Journey & Approaching the Door
        (14.5, 62, 3.8, 0.27, -0.12),  # D4
        (16.2, 65, 3.8, 0.26, 0.10),   # F4
        (17.9, 69, 4.0, 0.28, 0.20),   # A4
        (19.6, 72, 4.2, 0.27, -0.14),  # C5
        (21.3, 69, 4.2, 0.25, 0.08),   # A4
        (23.2, 64, 4.6, 0.24, -0.16),  # E4 (reaches the door)
        (25.4, 65, 4.8, 0.22, 0.12),   # F4 (hesitation at handle)
        (27.8, 69, 4.8, 0.28, -0.05),  # A4 (warm light spills out)
        (29.0, 74, 4.6, 0.26, 0.18),   # D5

        # Act II Part B (00:30–00:47): The Other Side & Recognition (warm, intimate, restrained)
        (30.6, 65, 4.5, 0.28, -0.18),  # F4
        (32.2, 69, 4.2, 0.27, 0.14),   # A4
        (33.8, 72, 4.5, 0.29, -0.08),  # C5
        (35.5, 76, 5.0, 0.31, 0.20),   # E5 (child looks up)
        (37.4, 74, 4.8, 0.28, -0.12),  # D5
        (39.4, 69, 4.5, 0.29, -0.15),  # A4 (Shot 06 profile close-up)
        (41.2, 72, 4.4, 0.27, 0.15),   # C5 (looks at paper boat)
        (42.8, 74, 4.6, 0.30, -0.10),  # D5 (child sets boat on table)
        (44.5, 69, 4.8, 0.28, 0.12),   # A4 (man reaches hand forward)
        (46.0, 67, 4.5, 0.26, -0.14),  # G4

        # Act III Part A (00:47–00:55): The Memory Disappears (harmonic fullness thins out)
        (47.6, 65, 4.6, 0.25, 0.10),   # F4
        (49.8, 64, 4.8, 0.22, -0.16),  # E4
        (52.2, 62, 5.0, 0.19, 0.08),   # D4

        # Act III Part B (00:55–01:00): The Paper Boat — minimal piano, unresolved final note (E4 / B4 sus2)
        (55.4, 57, 4.2, 0.21, -0.18),  # A3
        (56.7, 62, 3.8, 0.22, 0.05),   # D4 (places boat on water)
        (58.0, 64, 3.5, 0.23, 0.16),   # E4 (unresolved 2nd degree)
    ]

    for t0, midi_n, dur_n, vel_n, pan_n in piano_score:
        sig_p = _piano_note(_midi_to_hz(midi_n), dur_n, vel=vel_n)
        _add_stereo(mus_L, mus_R, t0, sig_p, pan=pan_n, gain=1.0)

    # Atmospheric Strings Progression:
    # 00:14–00:30: Warm cello/viola drones enter
    # 00:30–00:47: Full warm harmonic pad (Dm9 -> Fmaj7 -> Bbmaj7 -> Asus4)
    # 00:47–00:55: Dissolves and loses harmonic fullness
    string_chords = [
        (14.0, 8.5, [50, 57, 62], 0.11, False),          # D3, A3, D4
        (22.0, 8.5, [48, 55, 60, 64], 0.13, False),      # C3, G3, C4, E4
        (30.0, 9.5, [41, 48, 57, 60, 64], 0.16, False),  # Fmaj7 warm room reveal
        (39.0, 8.5, [46, 53, 58, 62, 65], 0.17, False),  # Bbmaj9 recognition
        (47.0, 7.2, [50, 57, 64], 0.13, True),           # Dissolving open fifth + 9th
    ]
    for t0, dur_c, notes_c, gain_c, dis_c in string_chords:
        for idx_n, m_n in enumerate(notes_c):
            pad_s = _string_pad(_midi_to_hz(m_n), dur_c, gain=gain_c / len(notes_c), dissolve_tail=dis_c)
            pan_s = -0.35 + 0.70 * (idx_n / max(len(notes_c) - 1, 1))
            _add_stereo(mus_L, mus_R, t0, pad_s, pan=pan_s, gain=1.0)

    # Apply lush stereo reverb to the musical score
    mus_L, mus_R = _apply_reverb(mus_L, mus_R)

    # Combine environmental soundscape and score
    mix_L = amb_L + mus_L
    mix_R = amb_R + mus_R

    # Master fade-in (0..0.6s) and clean cut to silence at 59.65s
    fade_in = np.clip(t_full / 0.6, 0.0, 1.0)
    fade_out = np.clip((59.75 - t_full) / 0.45, 0.0, 1.0)
    env_master = fade_in * fade_out
    mix_L *= env_master
    mix_R *= env_master

    # Normalize softly to -1.5 dBFS peak so there is zero clipping
    peak = max(float(np.abs(mix_L).max()), float(np.abs(mix_R).max()), 1e-6)
    target_peak = 0.84
    mix_L = np.clip(mix_L * (target_peak / peak), -1.0, 1.0)
    mix_R = np.clip(mix_R * (target_peak / peak), -1.0, 1.0)

    stereo_i16 = np.empty((N_SAMPLES, 2), dtype=np.int16)
    stereo_i16[:, 0] = (mix_L * 32767.0).astype(np.int16)
    stereo_i16[:, 1] = (mix_R * 32767.0).astype(np.int16)

    os.makedirs(os.path.dirname(os.path.abspath(out_wav_path)), exist_ok=True)
    with wave.open(out_wav_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo_i16.tobytes())
    return out_wav_path


if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else "audio.wav"
    print("Synthesizing procedural audio ->", out)
    generate_audio(out)
    print("Done:", out)
