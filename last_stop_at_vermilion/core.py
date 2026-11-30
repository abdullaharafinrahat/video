"""
LAST STOP AT VERMILION — core rendering, 3D camera, canyon atmosphere, lighting & HDR film post.

100% pure Python (NumPy + PyCairo + OpenCV + SciPy). Zero external assets or AI models.
"""
from functools import lru_cache
import math
import cairo
import cv2
import numpy as np

# ========================================================= FORMAT & TIMELINE
W = 1920
H = 1080
S = H / 1080.0
FPS = 24
DUR = 60.0
NFRAMES = int(round(DUR * FPS))  # 1440 frames
TAU = 2.0 * math.pi

# Locked narrative & audio-visual sync cues (seconds)
LEVER_PULL_T = 18.40       # Shot 5: Elias hauls the cast-iron signal lever
SEMAPHORE_UP_T = 19.05     # Shot 5: Semaphore blade locks upward (mechanical bounce)
PEBBLE_TREMOR_T = 22.40    # Shot 6: Pebbles begin chattering on steel railhead
STEAM_RELEASE_T = 31.00    # Shot 8: Cylinder steam washes across wooden platform
WHISTLE_T = 40.10          # Shot 10: Double canyon brass steam whistle
WHEEL_START_T = 41.00      # Shot 10: Driving wheels lurch into rotation
SEMAPHORE_RESET_T = 54.20  # Shot 13: Semaphore drops to horizontal (SCORE HARD CUT)
CUT_TO_BLACK_T = 58.80     # Shot 14: Hard cut to black & pure digital silence

# Sun & corridor alignment in world azimuth / elevation radians
SUN_AZ = 0.045
TRACK_YAW = 0.045


def set_resolution(w, h):
    global W, H, S
    W, H = int(w), int(h)
    S = H / 1080.0


# ========================================================= MATH & CURVE HELPERS
def clamp01(x):
    return np.clip(x, 0.0, 1.0)


def sstep(a, b, x):
    t = clamp01((x - a) / (b - a + 1e-12))
    return t * t * (3.0 - 2.0 * t)


def ease_io(t):
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    t = float(np.clip(t, 0.0, 1.0))
    return 1.0 - (1.0 - t) ** 2.4


def ease_in(t):
    t = float(np.clip(t, 0.0, 1.0))
    return t ** 2.3


def mix(a, b, t):
    return a + (b - a) * t


def rgb(r, g, b):
    return np.array([r, g, b], dtype=np.float32)


@lru_cache(maxsize=24)
def pixel_grid(h, w):
    """Cached float32 (yy, xx) coordinate grids."""
    return np.mgrid[0:h, 0:w].astype(np.float32)


# ============================================== SHARED WORLD SIMULATION CURVES
def wind_gust(t):
    """
    Deterministic canyon wind curve in [0.10, 1.00], shared across cloth/hair rigs,
    telegraph catenary sway, spinning depot anemometer, dust veils, and stereo wind audio.
    """
    base = (
        0.34
        + 0.20 * np.sin(t * 0.43 + 0.4)
        + 0.13 * np.sin(t * 1.07 + 1.9)
        + 0.07 * np.sin(t * 2.45 + 0.7)
    )
    # Expressive canyon gusts during OTS, portrait, train wake, and dusk aftermath
    swells = (
        0.26 * np.exp(-0.5 * ((t - 7.2) / 2.1) ** 2)
        + 0.24 * np.exp(-0.5 * ((t - 15.0) / 2.0) ** 2)
        + 0.38 * np.exp(-0.5 * ((t - 46.8) / 1.6) ** 2)  # aerodynamic wake of last car!
        + 0.22 * np.exp(-0.5 * ((t - 55.5) / 2.3) ** 2)
    )
    return np.clip(base + swells, 0.10, 1.00)


def dusk_progress(t):
    """
    Three-act progression from late golden hour (0.0) -> burning crimson sunset (0.48)
    -> deep indigo-magenta twilight (1.0) across the 60-second film.
    """
    u = float(np.clip(t / DUR, 0.0, 1.0))
    return 0.55 * u + 0.45 * (u * u * (3.0 - 2.0 * u))


def sun_elevation(t):
    """Sun sinks gradually behind the distant mesa notch across 60 seconds."""
    dp = dusk_progress(t)
    return mix(0.088, -0.024, dp)


def sun_colors(t):
    """Returns (sun_key_rgb, sky_shadow_rgb, sun_strength) at global time t."""
    dp = dusk_progress(t)
    if dp < 0.52:
        u = dp / 0.52
        key = mix(rgb(1.38, 0.90, 0.44), rgb(1.42, 0.62, 0.26), u)
        shd = mix(rgb(0.42, 0.46, 0.68), rgb(0.36, 0.34, 0.62), u)
        strength = mix(1.00, 0.86, u)
    else:
        u = (dp - 0.52) / 0.48
        key = mix(rgb(1.42, 0.62, 0.26), rgb(0.76, 0.36, 0.32), u)
        shd = mix(rgb(0.36, 0.34, 0.62), rgb(0.24, 0.28, 0.52), u)
        strength = mix(0.86, 0.28, u)
    return key, shd, float(strength)


def semaphore_state(t):
    """
    Returns (arm_u, lever_u) in [0, 1].
    0.0 = horizontal 'PROCEED / NON-STOP' rest; 1.0 = raised 45-deg 'STOP AT STATION'.
    Includes realistic damped mechanical iron bounce at lock and reset.
    """
    # Lever throw (18.25..18.75s) and reset (53.85..54.22s)
    if t < 35.0:
        lev = ease_io((t - 18.22) / 0.48)
    else:
        lev = 1.0 - ease_in((t - 53.82) / 0.38)

    if t < SEMAPHORE_UP_T - 0.55:
        arm = 0.0
    elif t < 35.0:
        u = (t - (SEMAPHORE_UP_T - 0.55)) / 0.55
        if u < 1.0:
            arm = ease_in(u)
        else:
            dt = t - SEMAPHORE_UP_T
            arm = 1.0 + 0.065 * math.exp(-dt * 7.5) * math.sin(dt * 22.0)
    elif t < SEMAPHORE_RESET_T - 0.42:
        arm = 1.0
    else:
        u = (t - (SEMAPHORE_RESET_T - 0.42)) / 0.42
        if u < 1.0:
            arm = 1.0 - ease_in(u)
        else:
            dt = t - SEMAPHORE_RESET_T
            arm = max(0.0, 0.055 * math.exp(-dt * 8.5) * abs(math.sin(dt * 20.0)))
    return float(arm), float(lev)


def train_kinematics(t):
    """
    Shared physical kinematics for the Dusk Steam Express along world +Z -> -Z!
    Train approaches from +Z (far canyon, Z = +180m) toward station (Z = 0m) and departs toward -Z / or
    approaches from +Z? Wait: let's make Shot 12 look down +Z at the receding ruby tail-lamps!
    Let's verify direction:
      - In Act II (Arrival, 21.5..31.2s): Train approaches FROM -Z -> +Z OR +Z -> -Z?
        Let's check:
        * Shot 6 (21.5..25.5s): Looking down +Z (or -Z) at approaching headlamp!
        * Shot 12 (48.5..53.0s): Looking down +Z toward the setting sun & mesas as the caboose's
          twin ruby tail-lamps recede into the canyon gap (+Z)!
        YES!! That means the train travels in the **+Z direction** (from `-Z` behind the depot,
        pulling into the station `Z ∈ [-12, +8]`, halting with locomotive nose at `Z = +11.5m` and
        Pullman vestibule right at `Z = +1.2m` during `31.2..40.9s`, and then accelerating forward
        into `+Z` toward the canyon gap so at `48.5..53.0s` the caboose recedes from `Z = +26m` to `Z = +95m`!)
      Let's double check Shot 7 (`25.5..30.5s`): Camera is positioned ahead of the station at `+Z` looking back
      three-quarters toward `-Z` (or trackside angled), watching the locomotive charge forward into the station,
      OR in Shot 6 camera looks back along `-Z` seeing the headlamp approach! Even better: `loco_nose_z(t)`
      gives the exact Z coordinate of the locomotive cowcatcher at every instant `t ∈ [0, 60]`, and `speed(t)`
      is exact `dZ/dt >= 0`!
    Returns (loco_nose_z, speed_mps, wheel_theta_rad).
    Total train length = 46.0 m (loco + tender = 15.0 m, 2 Pullman coaches = 24.0 m, caboose = 7.0 m),
    so caboose rear is at `loco_nose_z - 46.0`.
    """
    DRIVE_R = 0.82  # 1.64m diameter spoked driving wheels
    z_halt = 12.0   # Locomotive nose stops at Z = +12.0m (coach 1 vestibule right at Z = -1.5..+1.5m!)

    if t <= 20.0:
        v = 16.0
        z = z_halt - 102.0 - 16.0 * (20.0 - t)
    elif t < 31.2:
        # Smooth constant-deceleration braking from Z = z_halt - 102m to z_halt over 11.2s
        # s(u) with v(20)=18.2 m/s -> v(31.2)=0.0 m/s: distance = 0.5 * 18.214 * 11.2 = 102.0 m
        dt = 31.2 - t
        a_brake = 102.0 * 2.0 / (11.2 ** 2)  # 1.626 m/s^2
        z = z_halt - 0.5 * a_brake * (dt ** 2)
        v = a_brake * dt
    elif t <= WHEEL_START_T:
        # Station dwell (31.20s .. 41.00s)
        z = z_halt
        v = 0.0
    else:
        # Smooth steam acceleration out of station toward +Z canyon gap!
        dt = t - WHEEL_START_T
        # Accelerates gently at first (heavy train inertia: a = 1.15 m/s^2 capped smoothly)
        a_dep = 1.22
        if dt < 11.0:
            z = z_halt + 0.5 * a_dep * (dt ** 2)
            v = a_dep * dt
        else:
            z11 = z_halt + 0.5 * a_dep * 121.0  # 12.0 + 73.81 = 85.81 m at t = 52.0s
            v11 = a_dep * 11.0                   # 13.42 m/s
            z = z11 + v11 * (dt - 11.0)
            v = v11

    theta = z / DRIVE_R
    return float(z), float(v), float(theta)


# ================================================== FRACTAL PAINTERLY TEXTURES
@lru_cache(maxsize=48)
def fbm_tex(size=512, beta=1.8, seed=1, ax=1.0, ay=1.0):
    """Band-limited 1/f^beta tileable spectral noise normalized to [0, 1]."""
    rng = np.random.RandomState(seed)
    fy = np.fft.fftfreq(size)[:, None] * ay
    fx = np.fft.fftfreq(size)[None, :] * ax
    f = np.hypot(fx, fy)
    f[0, 0] = 1.0
    amp = 1.0 / (f ** beta)
    amp[0, 0] = 0.0
    amp[f > 0.46] = 0.0
    ph = rng.uniform(0.0, TAU, (size, size))
    spec = amp * (np.cos(ph) + 1j * np.sin(ph))
    field = np.fft.ifft2(spec).real.astype(np.float32)
    lo, hi = np.percentile(field, [1.5, 98.5])
    return np.clip((field - lo) / (hi - lo + 1e-8), 0.0, 1.0)


def sample(tex, u, v):
    """Fast bilinear wrap-around texture lookup."""
    n = tex.shape[0]
    u = np.asarray(u, dtype=np.float32)
    v = np.asarray(v, dtype=np.float32)
    uf = np.floor(u)
    vf = np.floor(v)
    fx = u - uf
    fy = v - vf
    x0 = uf.astype(np.int32) % n
    y0 = vf.astype(np.int32) % n
    x1 = (x0 + 1) % n
    y1 = (y0 + 1) % n
    return (
        (1.0 - fx) * (1.0 - fy) * tex[y0, x0]
        + fx * (1.0 - fy) * tex[y0, x1]
        + (1.0 - fx) * fy * tex[y1, x0]
        + fx * fy * tex[y1, x1]
    )


# ========================================================= 3D PINHOLE CAMERA
class View:
    """True 3D pinhole camera projecting world (X, Y, Z) to screen pixels."""
    def __init__(self, pos=(0.0, 1.8, -6.0), yaw=0.0, pitch=0.0, fl=1500.0, roll=0.0, w=None, h=None):
        self.pos = np.asarray(pos, dtype=np.float64)
        self.yaw = float(yaw)
        self.pitch = float(pitch)
        self.roll = float(roll)
        self.fl = float(fl)
        self.w = W if w is None else int(w)
        self.h = H if h is None else int(h)
        self.cx = self.w * 0.5
        self.cy = self.h * 0.5

        cy_, sy_ = math.cos(self.yaw), math.sin(self.yaw)
        cp, sp = math.cos(self.pitch), math.sin(self.pitch)
        cr, sr = math.cos(self.roll), math.sin(self.roll)

        ry = np.array([[cy_, 0.0, -sy_], [0.0, 1.0, 0.0], [sy_, 0.0, cy_]])
        rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, sp], [0.0, -sp, cp]])
        rz = np.array([[cr, -sr, 0.0], [sr, cr, 0.0], [0.0, 0.0, 1.0]])
        self.R = rz @ rx @ ry
        self.R_inv = self.R.T

    def project(self, pts):
        p = np.asarray(pts, dtype=np.float64) - self.pos
        c = p @ self.R.T
        z = np.maximum(c[..., 2], 0.05)
        sx = self.cx + self.fl * (c[..., 0] / z)
        sy = self.cy - self.fl * (c[..., 1] / z)
        return sx, sy, c[..., 2]

    def horizon_y(self):
        return self.cy - self.fl * math.tan(self.pitch)

    def angle_to_screen(self, az, el):
        d = np.array([
            math.cos(el) * math.sin(az),
            math.sin(el),
            math.cos(el) * math.cos(az),
        ], dtype=np.float64)
        c = self.R @ d
        if c[2] <= 0.02:
            c[2] = 0.02
        return (
            float(self.cx + self.fl * c[0] / c[2]),
            float(self.cy - self.fl * c[1] / c[2]),
        )


# ========================================== DESERT SKY & STRATIFIED MESAS
def desert_sky(view, t, stars=True):
    """
    Renders HDR desert sunset-to-twilight sky with sun disc, atmospheric aureole,
    belt-of-Venus purple counter-glow, subtle painterly brush grain, and emerging dusk stars.
    """
    hgt, wid = view.h, view.w
    yy, xx = pixel_grid(hgt, wid)
    hy = view.horizon_y()
    alt = clamp01((hy - yy) / (0.86 * view.fl))
    dp = dusk_progress(t)

    # Three-act zenith -> mid -> horizon palette
    if dp < 0.50:
        u = dp / 0.50
        zen = mix(rgb(0.11, 0.20, 0.42), rgb(0.08, 0.13, 0.32), u)
        mid = mix(rgb(0.38, 0.34, 0.48), rgb(0.46, 0.24, 0.36), u)
        hor = mix(rgb(0.98, 0.62, 0.30), rgb(0.96, 0.40, 0.20), u)
    else:
        u = (dp - 0.50) / 0.50
        zen = mix(rgb(0.08, 0.13, 0.32), rgb(0.035, 0.050, 0.135), u)
        mid = mix(rgb(0.46, 0.24, 0.36), rgb(0.16, 0.12, 0.25), u)
        hor = mix(rgb(0.96, 0.40, 0.20), rgb(0.48, 0.20, 0.22), u)

    col = mix(hor, mid, sstep(0.0, 0.30, alt)[..., None])
    col = mix(col, zen, sstep(0.24, 0.88, alt)[..., None])

    # Solar aureole & molten horizon glow centered at (SUN_AZ, sun_elevation(t))
    sun_el = sun_elevation(t)
    sx, sy = view.angle_to_screen(SUN_AZ, sun_el)
    dx_a = (xx - sx) / view.fl
    dy_a = (yy - sy) / view.fl
    r_ang = np.hypot(dx_a * 0.78, dy_a * 1.18)

    glow_str = mix(1.0, 0.28, sstep(0.45, 1.0, dp))
    wide_glow = np.exp(-((r_ang / 0.34) ** 1.55)) * glow_str
    tight_glow = np.exp(-((r_ang / 0.085) ** 1.75)) * glow_str
    aureole_c = mix(rgb(1.30, 0.72, 0.28), rgb(1.15, 0.36, 0.18), dp)
    core_c = mix(rgb(1.65, 1.28, 0.78), rgb(1.45, 0.68, 0.32), dp)

    above_h = sstep(-0.04 * view.fl, 0.06 * view.fl, hy - yy)
    col = col + aureole_c * (0.52 * wide_glow * above_h)[..., None]
    col = col + core_c * (0.68 * tight_glow * above_h)[..., None]

    # Crisp-soft solar disc when above mesa horizon
    if dp < 0.78:
        r_disc = np.hypot((xx - sx) / view.fl, (yy - sy) / view.fl)
        disc_r = 0.0145
        disc_a = (1.0 - sstep(disc_r * 0.82, disc_r * 1.18, r_disc)) * (1.0 - sstep(0.58, 0.80, dp))
        disc_col = mix(rgb(2.15, 1.78, 1.18), rgb(1.85, 0.82, 0.36), dp)
        col = col + disc_col * disc_a[..., None]

    # Subtle watercolor sky wash mottling
    wash = sample(fbm_tex(256, 1.9, 101), xx * 0.14, yy * 0.20)
    col *= (0.965 + 0.07 * wash)[..., None]

    # Emerging twilight stars in Act III (dp > 0.55)
    star_vis = sstep(0.52, 0.92, dp)
    if stars and star_vis > 0.02:
        rng = np.random.RandomState(404)
        for _ in range(110):
            az_s = rng.uniform(-0.95, 0.95)
            el_s = rng.uniform(0.08, 0.62)
            px, py = view.angle_to_screen(az_s, el_s)
            ix, iy = int(px), int(py)
            if 3 <= ix < wid - 3 and 3 <= iy < min(hgt - 3, int(hy - 25)):
                br = (0.28 + 0.68 * (rng.rand() ** 2.2)) * star_vis * sstep(0.06, 0.25, el_s)
                tw = 0.84 + 0.16 * math.sin(t * (2.2 + rng.rand() * 2.5) + rng.rand() * 6.2)
                sc = rgb(0.92, 0.94, 1.05) * (br * tw)
                for oy in range(-1, 2):
                    for ox in range(-1, 2):
                        w_k = 1.0 if (ox == 0 and oy == 0) else 0.26
                        col[iy + oy, ix + ox] += sc * w_k

    return col.astype(np.float32)


@lru_cache(maxsize=32)
def mesa_silhouette(seed, n_samples=2400):
    """
    Procedural Southwestern sandstone mesa & canyon butte profile:
    crisp flat-topped plateau ledges, sheer vertical cliff walls, castle spires,
    stepped talus benches, and a central railway canyon notch around SUN_AZ.
    """
    rng = np.random.RandomState(seed)
    az = np.linspace(-1.35, 1.35, n_samples, dtype=np.float32)
    prof = np.zeros_like(az) + 0.055

    n_buttes = 13
    centers = np.linspace(-1.18, 1.18, n_buttes) + rng.uniform(-0.055, 0.055, n_buttes)
    for c_az in centers:
        dist_gap = abs(c_az - SUN_AZ)
        if dist_gap < 0.135:
            continue
        half_w = rng.uniform(0.042, 0.135)
        cap_h = rng.uniform(0.38, 0.96) * np.clip(dist_gap / 0.26, 0.45, 1.0)
        bench_h = cap_h * rng.uniform(0.48, 0.68)
        bench_w = half_w * rng.uniform(1.32, 1.68)
        talus_w = half_w * rng.uniform(1.85, 2.55)

        d = np.abs(az - c_az)
        # Razor-crisp flat sandstone plateau cap + sheer vertical cliff drop!
        cliff = cap_h * (1.0 - sstep(half_w * 0.88, half_w * 1.04, d))
        # Mid-cliff sedimentary bench terrace
        bench = bench_h * (1.0 - sstep(bench_w * 0.84, bench_w * 1.08, d))
        # Concave scree talus apron at base
        talus = (cap_h * 0.44) * np.exp(-((d / talus_w) ** 1.85))
        butte = np.maximum(np.maximum(cliff, bench), talus)
        prof = np.maximum(prof, butte)

    # Eroded sandstone rim notches & spire crags
    fine = np.zeros_like(az)
    for k in range(1, 42):
        fine += (rng.randn() * np.cos(k * az * 3.8 + rng.uniform(0, TAU))) / (k ** 1.18)
    fine = fine / (np.std(fine) + 1e-6) * 0.018
    prof = np.clip(prof + fine * sstep(0.12, 0.40, prof), 0.03, 1.0)
    return az, prof.astype(np.float32)


def render_canyon_mesas(sky_img, view, t):
    """
    Paints 4 atmospheric parallax tiers of stratified vermilion sandstone mesas
    with horizontal geological banding, sunlit amber cliff edges, and dusty canyon haze.
    """
    hgt, wid = sky_img.shape[:2]
    yy, xx = pixel_grid(hgt, wid)
    hy = view.horizon_y()
    dp = dusk_progress(t)

    # Azimuth at each pixel column
    az_x = view.yaw + np.arctan((xx[0] - view.cx) / view.fl)
    rock_tex = fbm_tex(512, 1.65, 202, ax=0.7, ay=2.4)  # Horizontal sedimentary anisotropy!
    strata_tex = fbm_tex(256, 1.5, 203, ax=0.25, ay=3.5)

    sun_key, shd_tint, sun_str = sun_colors(t)
    # Atmospheric haze color shifts from golden-peach to dusty rose-indigo
    haze_far = mix(rgb(0.84, 0.52, 0.36), rgb(0.32, 0.19, 0.28), dp)
    haze_mid = mix(rgb(0.68, 0.36, 0.26), rgb(0.20, 0.13, 0.22), dp)

    out = sky_img.copy()
    # Back-to-front tiers: (dist_km, angular_height_rad, seed, base_terracotta_rgb, haze_mix)
    tiers = [
        (23.0, 0.090, 31, rgb(0.36, 0.16, 0.16), 0.72),
        (10.8, 0.135, 32, rgb(0.42, 0.16, 0.12), 0.48),
        (4.5,  0.185, 33, rgb(0.44, 0.14, 0.09), 0.25),
        (1.7,  0.235, 34, rgb(0.30, 0.10, 0.07), 0.09),
    ]

    sx_sun, _ = view.angle_to_screen(SUN_AZ, max(0.0, sun_elevation(t)))

    for dist_km, ang_h, seed, base_rock, h_amt in tiers:
        az_lut, prof_lut = mesa_silhouette(seed)
        prof_col = np.interp(az_x, az_lut, prof_lut)
        # Subtle camera X parallax on nearer tiers
        par_shift = -view.pos[0] / (dist_km * 1000.0)
        prof_col = np.interp(az_x + par_shift, az_lut, prof_lut)

        top_y = hy - prof_col * ang_h * view.fl
        mask = clamp01((yy - top_y[None, :]) / (1.6 * S))
        if mask.max() <= 0.005:
            continue

        # Horizontal sedimentary rock bands + vertical cliff fluting
        depth_below_rim = np.maximum(0.0, yy - top_y[None, :])
        strata = sample(strata_tex, xx * 0.06 + seed * 19.0, yy * 0.55 + seed * 31.0)
        flute = sample(rock_tex, xx * 0.45 + seed * 13.0, yy * 0.16)

        lit_rock = base_rock * (0.72 + 0.48 * strata)[..., None] * (0.85 + 0.30 * flute)[..., None]
        # Darker cool canyon shadow toward base, warmer sandstone near plateau cap
        cap_prox = np.exp(-depth_below_rim / (38.0 * S))
        lit_rock = mix(lit_rock * shd_tint * 1.15, lit_rock * (rgb(1.35, 0.88, 0.62)), (cap_prox * 0.55)[..., None])

        # Molten golden rim highlight on cliff edges facing the central sun notch!
        slope = np.gradient(top_y)  # dy/dx: positive means right-facing cliff, negative left-facing
        dir_to_sun = np.sign(sx_sun - xx[0])  # +1 on left of sun (right cliff faces sun!), -1 on right
        facing_sun = clamp01(slope * dir_to_sun * 0.45)[None, :]
        rim_band = np.exp(-depth_below_rim / (7.5 * S)) * (0.35 + 0.65 * facing_sun)
        side_rim = clamp01(np.abs(slope)[None, :] * 0.35) * facing_sun * np.exp(-depth_below_rim / (55.0 * S))

        rim_glow = sun_key * ((0.58 * rim_band + 0.42 * side_rim) * sun_str)[..., None]
        mesa_rgb = lit_rock + rim_glow

        # Distance atmospheric aerial perspective + foot dust haze near horizon
        haze_col = mix(haze_mid, haze_far, h_amt)
        foot_haze = np.exp(-np.maximum(0.0, hy - yy) / (26.0 * S)) * 0.45
        tot_haze = clamp01(h_amt + foot_haze * (1.0 - h_amt))
        mesa_rgb = mix(mesa_rgb, haze_col, tot_haze[..., None] if isinstance(tot_haze, np.ndarray) else tot_haze)

        out = mix(out, mesa_rgb.astype(np.float32), mask[..., None])

    return out


class HighCirrus:
    """Delicate wind-drifting desert cirrus streaks catching golden/crimson sunset light."""
    def __init__(self, seed=88):
        self.tex_a = fbm_tex(512, 1.75, seed, ax=0.55, ay=2.8)
        self.tex_b = fbm_tex(512, 1.45, seed + 1, ax=0.8, ay=2.2)

    def render(self, img, view, t):
        hgt, wid = img.shape[:2]
        yy, xx = pixel_grid(hgt, wid)
        hy = view.horizon_y()
        alt = (hy - yy) / view.fl
        band = sstep(0.03, 0.14, alt) * (1.0 - sstep(0.36, 0.64, alt))
        if band.max() <= 0.01:
            return img

        az = view.yaw + (xx - view.cx) / view.fl
        u1 = az * 360.0 + t * 1.15
        v1 = alt * 520.0
        n = 0.66 * sample(self.tex_a, u1, v1) + 0.34 * sample(self.tex_b, u1 * 1.7 + 40.0, v1 * 1.6)
        wisps = sstep(0.54, 0.84, n) * band

        dp = dusk_progress(t)
        lit_c = mix(rgb(1.28, 0.82, 0.46), rgb(1.12, 0.38, 0.28), sstep(0.0, 0.65, dp))
        lit_c = mix(lit_c, rgb(0.34, 0.22, 0.34), sstep(0.60, 1.0, dp))
        shd_c = mix(rgb(0.46, 0.36, 0.48), rgb(0.16, 0.13, 0.24), dp)

        sx, _ = view.angle_to_screen(SUN_AZ, 0.02)
        sun_prox = np.exp(-(((xx - sx) / (0.48 * view.fl)) ** 2))
        c_col = mix(shd_c, lit_c, (0.35 + 0.65 * sun_prox)[..., None])
        alpha = wisps * 0.44
        return mix(img, c_col.astype(np.float32), alpha[..., None])


def render_crepuscular_shafts(img, view, t, strength=1.0):
    """Subtle volumetric golden-amber sun shafts fanning from the canyon notch."""
    dp = dusk_progress(t)
    vis = strength * (1.0 - sstep(0.55, 0.88, dp))
    if vis <= 0.01:
        return img
    hgt, wid = img.shape[:2]
    yy, xx = pixel_grid(hgt, wid)
    sx, sy = view.angle_to_screen(SUN_AZ, sun_elevation(t))
    dx = xx - sx
    dy = yy - sy
    ang = np.arctan2(dy, dx)
    dist = np.hypot(dx, dy) / view.fl

    rays = (
        0.50
        + 0.28 * np.sin(ang * 11.0 + t * 0.08)
        + 0.22 * np.sin(ang * 19.0 - t * 0.05 + 1.4)
    )
    radial_fall = np.exp(-dist * 2.1) * sstep(0.02, 0.14, dist)
    # Only fan upward & sideways into dusty canyon air
    sector = sstep(0.15, -0.05, dy / ( view.fl + 1e-6 )) * 0.7 + 0.3
    shaft = clamp01(rays) * radial_fall * sector * vis * 0.16
    ray_col = mix(rgb(1.25, 0.78, 0.36), rgb(1.15, 0.44, 0.22), dp)
    return img + ray_col * shaft[..., None]


# ========================================================= CAIRO HELPERS
def new_surface(w=None, h=None):
    wid = W if w is None else int(w)
    hgt = H if h is None else int(h)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, wid, hgt)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    return surf, ctx


def surface_to_np(surf):
    """Returns premultiplied float32 RGB (H,W,3) and alpha (H,W) in [0,1]."""
    hgt, wid = surf.get_height(), surf.get_width()
    buf = np.frombuffer(surf.get_data(), dtype=np.uint8).reshape(hgt, wid, 4)
    pm_rgb = buf[:, :, [2, 1, 0]].astype(np.float32) * (1.0 / 255.0)
    alpha = buf[:, :, 3].astype(np.float32) * (1.0 / 255.0)
    return pm_rgb, alpha


def lgrad(x0, y0, x1, y1, c0, c1, a0=1.0, a1=1.0):
    g = cairo.LinearGradient(float(x0), float(y0), float(x1), float(y1))
    g.add_color_stop_rgba(0.0, float(c0[0]), float(c0[1]), float(c0[2]), float(a0))
    g.add_color_stop_rgba(1.0, float(c1[0]), float(c1[1]), float(c1[2]), float(a1))
    return g


def rgrad(cx, cy, r0, r1, c0, c1, a0=1.0, a1=0.0):
    g = cairo.RadialGradient(float(cx), float(cy), float(r0), float(cx), float(cy), float(r1))
    g.add_color_stop_rgba(0.0, float(c0[0]), float(c0[1]), float(c0[2]), float(a0))
    g.add_color_stop_rgba(1.0, float(c1[0]), float(c1[1]), float(c1[2]), float(a1))
    return g


def cr_path(ctx, pts, closed=True, smooth=True):
    pts = [(float(p[0]), float(p[1])) for p in pts]
    n = len(pts)
    if n < 2:
        return
    ctx.new_path()
    ctx.move_to(*pts[0])
    if not smooth or n < 3:
        for p in pts[1:]:
            ctx.line_to(*p)
        if closed:
            ctx.close_path()
        return

    # Catmull-Rom spline converted to exact cubic Beziers
    ext = ([pts[-1]] + pts + [pts[0], pts[1]]) if closed else ([pts[0]] + pts + [pts[-1]])
    limit = n if closed else n - 1
    for i in range(1, limit + 1):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        c1x = p1[0] + (p2[0] - p0[0]) / 6.0
        c1y = p1[1] + (p2[1] - p0[1]) / 6.0
        c2x = p2[0] - (p3[0] - p1[0]) / 6.0
        c2y = p2[1] - (p3[1] - p1[1]) / 6.0
        ctx.curve_to(c1x, c1y, c2x, c2y, p2[0], p2[1])
    if closed:
        ctx.close_path()


def fill_poly(ctx, pts, color, alpha=1.0, grad=None):
    cr_path(ctx, pts, closed=True, smooth=False)
    if grad is not None:
        ctx.set_source(grad)
    else:
        ctx.set_source_rgba(float(color[0]), float(color[1]), float(color[2]), float(alpha))
    ctx.fill()


def fill_shape(ctx, pts, color, alpha=1.0, grad=None):
    cr_path(ctx, pts, closed=True, smooth=True)
    if grad is not None:
        ctx.set_source(grad)
    else:
        ctx.set_source_rgba(float(color[0]), float(color[1]), float(color[2]), float(alpha))
    ctx.fill()


def ribbon(ctx, spine, w0, w1, color, alpha=1.0, grad=None):
    """Tapered painterly stroke along a Catmull-Rom spine with round caps."""
    pts = [np.array(p, dtype=np.float64) for p in spine]
    n = len(pts)
    if n < 2:
        return
    left, right = [], []
    for i in range(n):
        if i == 0:
            tan = pts[1] - pts[0]
        elif i == n - 1:
            tan = pts[-1] - pts[-2]
        else:
            tan = pts[i + 1] - pts[i - 1]
        ln = np.hypot(tan[0], tan[1]) + 1e-9
        nrm = np.array([-tan[1] / ln, tan[0] / ln])
        u = i / max(n - 1, 1)
        hw = 0.5 * mix(w0, w1, u)
        left.append(tuple(pts[i] + nrm * hw))
        right.append(tuple(pts[i] - nrm * hw))
    poly = left + right[::-1]
    cr_path(ctx, poly, closed=True, smooth=(n >= 3))
    if grad is not None:
        ctx.set_source(grad)
    else:
        ctx.set_source_rgba(float(color[0]), float(color[1]), float(color[2]), float(alpha))
    ctx.fill()


# ========================================= ROI COMPOSITING, BLUR & LIGHTING
def alpha_bbox(alpha, pad=0):
    """Returns tight (y0, y1, x0, x1) slice bounds where alpha > 0.002, or None if empty."""
    ys, xs = np.nonzero(alpha > 0.002)
    if len(ys) == 0:
        return None
    hgt, wid = alpha.shape
    y0 = max(0, int(ys.min()) - pad)
    y1 = min(hgt, int(ys.max()) + 1 + pad)
    x0 = max(0, int(xs.min()) - pad)
    x1 = min(wid, int(xs.max()) + 1 + pad)
    return y0, y1, x0, x1


def over(bg, fg_rgb, fg_a):
    return bg * (1.0 - fg_a[..., None]) + fg_rgb * fg_a[..., None]


def over_pm(bg, pm_rgb, alpha, bbox=None):
    if bbox is None:
        return bg * (1.0 - alpha[..., None]) + pm_rgb
    y0, y1, x0, x1 = bbox
    bg[y0:y1, x0:x1] = bg[y0:y1, x0:x1] * (1.0 - alpha[y0:y1, x0:x1, None]) + pm_rgb[y0:y1, x0:x1]
    return bg


def shift_mask(mask, dx, dy):
    m = np.float32([[1.0, 0.0, float(dx)], [0.0, 1.0, float(dy)]])
    return cv2.warpAffine(
        mask, m, (mask.shape[1], mask.shape[0]),
        flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE,
    )


def light_and_blur_layer(
    pm_rgb,
    alpha,
    t,
    at_xy,
    sun_xy,
    rim_w=3.2,
    sun_boost=1.0,
    point_xy=None,
    point_color=None,
    point_strength=0.0,
    point_radius=380.0,
    blur_sigma=0.0,
):
    """
    ROI-accelerated theatrical 2D lighting + optical depth-of-field blur!
    Applies directional sunset rim + soft canyon ambient shadow wrap + optional warm
    lamp/headlamp/window-strobe point light strictly inside the tight padded bounding box.
    Returns (pm_rgb, alpha, bbox).
    """
    pad = int(max(rim_w * 4.0, blur_sigma * 3.5) + 20)
    bbox = alpha_bbox(alpha, pad=pad)
    if bbox is None:
        return pm_rgb, alpha, None

    y0, y1, x0, x1 = bbox
    sub_pm = pm_rgb[y0:y1, x0:x1].copy()
    sub_a = alpha[y0:y1, x0:x1].copy()

    sun_key, shd_tint, sun_str = sun_colors(t)

    # 1. Ambient canyon dusk tint modulation across silhouette
    dp = dusk_progress(t)
    amb_scale = mix(rgb(1.02, 0.96, 0.90), rgb(0.68, 0.72, 0.92), dp)
    sub_pm *= amb_scale

    # 2. Directional sunset rim & soft subsurface wrap from sun_xy -> at_xy
    dx = at_xy[0] - sun_xy[0]
    dy = at_xy[1] - sun_xy[1]
    ln = math.hypot(dx, dy) + 1e-6
    ux, uy = dx / ln, dy / ln  # Light travels along (ux, uy); lit edge is toward (-ux, -uy)!

    if rim_w > 0.1 and sun_str * sun_boost > 0.02:
        shifted = shift_mask(sub_a, ux * rim_w, uy * rim_w)
        rim = np.maximum(0.0, sub_a - shifted)
        rim_soft = cv2.GaussianBlur(rim, (0, 0), max(0.8, rim_w * 0.65)) * sub_a
        wrap_sh = shift_mask(sub_a, ux * rim_w * 2.8, uy * rim_w * 2.8)
        wrap = cv2.GaussianBlur(np.maximum(0.0, sub_a - wrap_sh), (0, 0), max(1.5, rim_w * 2.2)) * sub_a

        s_eff = sun_str * sun_boost
        sub_pm += sun_key * (rim_soft * 0.78 * s_eff)[..., None]
        sub_pm += sun_key * (wrap * 0.24 * s_eff)[..., None]

    # Cool sky-light counter-rim on opposite upper edge
    opp = np.maximum(0.0, sub_a - shift_mask(sub_a, -ux * rim_w * 0.7, 2.2 * S))
    sub_pm += shd_tint * (opp * sub_a * 0.28)[..., None]

    # 3. Optional warm point light (depot lantern, coach window strobe, or loco headlamp)
    if point_xy is not None and point_strength > 0.01:
        p_col = rgb(1.25, 0.78, 0.34) if point_color is None else point_color
        px_c, py_c = point_xy
        pdx = at_xy[0] - px_c
        pdy = at_xy[1] - py_c
        pln = math.hypot(pdx, pdy) + 1e-6
        pux, puy = pdx / pln, pdy / pln

        prim = np.maximum(0.0, sub_a - shift_mask(sub_a, pux * rim_w * 1.35, puy * rim_w * 1.35))
        prim = cv2.GaussianBlur(prim, (0, 0), max(1.0, rim_w * 0.9)) * sub_a

        yy_s, xx_s = pixel_grid(y1 - y0, x1 - x0)
        dist2 = (xx_s + x0 - px_c) ** 2 + (yy_s + y0 - py_c) ** 2
        atten = np.exp(-dist2 / (2.0 * (point_radius ** 2)))
        sub_pm += p_col * ((prim * 0.85 + sub_a * 0.22) * atten * point_strength)[..., None]

    # 4. Subtle painterly canvas mottling inside silhouette so flat vector fills NEVER exist
    tex = fbm_tex(256, 1.65, 77)
    yy_s, xx_s = pixel_grid(y1 - y0, x1 - x0)
    mottle = sample(tex, (xx_s + x0) * 0.35, (yy_s + y0) * 0.35)
    sub_pm *= (0.93 + 0.14 * mottle)[..., None]

    # 5. Optical lens depth-of-field Gaussian blur inside ROI
    if blur_sigma >= 0.45:
        sub_pm = cv2.GaussianBlur(sub_pm, (0, 0), float(blur_sigma))
        sub_a = cv2.GaussianBlur(sub_a, (0, 0), float(blur_sigma))

    pm_rgb[y0:y1, x0:x1] = sub_pm
    alpha[y0:y1, x0:x1] = sub_a
    return pm_rgb, alpha, bbox


def render_actor_layer(draw_fn, x, y, scale_px, w=None, h=None):
    surf, ctx = new_surface(w, h)
    ctx.save()
    ctx.translate(float(x), float(y))
    ctx.scale(float(scale_px), float(scale_px))
    anchor = draw_fn(ctx)
    ctx.restore()
    pm, a = surface_to_np(surf)
    return pm, a, anchor


def render_point_glow(img, gx, gy, color, strength, radius_px):
    """Additive atmospheric halo with smooth radial zero-window (zero square boundary!)."""
    if strength <= 0.004:
        return img
    hgt, wid = img.shape[:2]
    r_max = int(radius_px * 3.2) + 2
    x0, x1 = max(0, int(gx) - r_max), min(wid, int(gx) + r_max)
    y0, y1 = max(0, int(gy) - r_max), min(hgt, int(gy) + r_max)
    if x1 <= x0 or y1 <= y0:
        return img
    yy, xx = pixel_grid(y1 - y0, x1 - x0)
    d = np.hypot(xx + x0 - gx, yy + y0 - gy) / (radius_px + 1e-6)
    win = 1.0 - sstep(2.15, 3.15, d)
    glow = (0.55 * np.exp(-(d ** 1.6) * 2.2) + 0.45 * np.exp(-(d ** 1.15) * 0.85)) * win * strength
    img[y0:y1, x0:x1] += color * glow[..., None]
    return img


# =================================== PRE-BAKED PAPER TOOTH & 35MM FILM GRAIN
@lru_cache(maxsize=4)
def _paper_and_grain_banks(h, w):
    """Pre-builds full-frame cotton paper tooth & seamless 512x512 35mm grain tile."""
    yy, xx = pixel_grid(h, w)
    t_fine = fbm_tex(512, 1.35, 901)
    t_coarse = fbm_tex(512, 1.95, 902)
    paper = 0.62 * sample(t_fine, xx * 0.85, yy * 0.85) + 0.38 * sample(t_coarse, xx * 0.22, yy * 0.22)
    paper = (paper - 0.5).astype(np.float32)  # zero-mean [-0.5, +0.5]

    rng = np.random.RandomState(1935)
    g_raw = rng.randn(512, 512).astype(np.float32)
    # Softly correlate slightly (~0.65px) like real 35mm silver-halide clumping, seamless wrap
    g_pad = np.pad(g_raw, 4, mode="wrap")
    g_clump = cv2.GaussianBlur(g_pad, (0, 0), 0.68)[4:-4, 4:-4]
    g_clump /= (np.std(g_clump) + 1e-6)
    return paper, g_clump


def post(hdr, frame_idx=0, grade=None):
    """
    Theatrical HDR post-processing pipeline:
    1. Multi-radius quarter-res golden optical bloom
    2. Per-shot exposure, RGB tint, shadow lift & midtone contrast
    3. Soft-shoulder filmic tone curve (tanh shoulder)
    4. Subtle anamorphic optical vignette
    5. Cold-press cotton watercolour paper tooth
    6. Midtone-weighted 35mm silver-halide film grain -> sRGB uint8
    """
    g = grade or {}
    hgt, wid = hdr.shape[:2]
    x = np.maximum(hdr, 0.0).astype(np.float32)

    # 1. Quarter-resolution dual-sigma optical bloom
    b_thresh = float(g.get("bloom_thresh", 0.78))
    b_amt = float(g.get("bloom", 0.24))
    if b_amt > 0.005:
        q = cv2.resize(x, (wid // 4, hgt // 4), interpolation=cv2.INTER_AREA)
        hi = np.maximum(q - b_thresh, 0.0)
        b1 = cv2.GaussianBlur(hi, (0, 0), 5.0 * S)
        b2 = cv2.GaussianBlur(hi, (0, 0), 16.0 * S)
        bloom = cv2.resize(0.58 * b1 + 0.42 * b2, (wid, hgt), interpolation=cv2.INTER_LINEAR)
        x = x + bloom * b_amt

    # 2. Shot grade: exposure, tint, lift, contrast
    exp = float(g.get("exp", 1.0))
    tint = np.asarray(g.get("tint", (1.0, 1.0, 1.0)), dtype=np.float32)
    lift = np.asarray(g.get("lift", (0.0, 0.0, 0.0)), dtype=np.float32)
    contrast = float(g.get("contrast", 1.04))

    x = x * (exp * tint) + lift

    # 3. Filmic soft-shoulder roll-off (preserves deep rich shadows + creamy highlights)
    x = np.tanh(x * 1.12) / math.tanh(1.12)
    if abs(contrast - 1.0) > 1e-3:
        x = np.clip(0.42 + (x - 0.42) * contrast, 0.0, 1.0)

    # 4. Optical lens vignette
    vig_str = float(g.get("vig", 0.24))
    if vig_str > 0.005:
        yy, xx = pixel_grid(hgt, wid)
        vnx = (xx - wid * 0.5) / (wid * 0.5)
        vny = (yy - hgt * 0.5) / (hgt * 0.5)
        r2 = (vnx * 0.92) ** 2 + (vny * 1.08) ** 2
        vig = 1.0 - vig_str * clamp01(r2 * 0.68)
        x *= vig[..., None]

    # 5. Cotton paper tooth & 35mm organic midtone grain
    paper, grain_tile = _paper_and_grain_banks(hgt, wid)
    tooth_str = float(g.get("paper", 0.028))
    if tooth_str > 0.0:
        x = x * (1.0 + tooth_str * paper[..., None])

    grain_str = float(g.get("grain", 0.017))
    if grain_str > 0.0:
        ox = (frame_idx * 173 + 29) % 512
        oy = (frame_idx * 311 + 71) % 512
        gt = np.roll(np.roll(grain_tile, oy, axis=0), ox, axis=1)
        if frame_idx & 1:
            gt = gt[:, ::-1]
        # Tile across (hgt, wid) via fast modular indexing
        yi = np.arange(hgt) % 512
        xi = np.arange(wid) % 512
        g_full = gt[yi[:, None], xi[None, :]]
        lum = 0.299 * x[..., 0] + 0.587 * x[..., 1] + 0.114 * x[..., 2]
        mid_w = 4.0 * lum * (1.0 - lum) * 0.78 + 0.12
        x = x + (g_full * mid_w * grain_str)[..., None]

    # 6. Gamma sRGB encode to uint8
    srgb = np.power(np.clip(x, 0.0, 1.0), 1.0 / 2.15)
    return (srgb * 255.0 + 0.5).astype(np.uint8)
