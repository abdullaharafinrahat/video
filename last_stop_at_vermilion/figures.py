"""
LAST STOP AT VERMILION — expressive multi-angle character & performance rigs.

Characters:
  - Elias (E, 1.77m): Aging desert whistle-stop stationmaster (peaked cap, silver mustache,
    wire spectacles, rolled ivory linen sleeves, slate waistcoat, brass watch chain).
  - Clara (M, 1.65m): Young departing traveler (warm sand-ivory linen coat, wind-tossed
    terracotta silk scarf, dark chestnut low chignon, leather satchel & suitcase).
"""
import math
import cairo
import numpy as np
from core import (
    TAU, clamp01, sstep, mix, lgrad, rgrad,
    cr_path, fill_poly, fill_shape, ribbon,
)
from props import draw_pocket_watch, draw_suitcase

# ========================================================= PALETTES
E_CAP = (0.12, 0.15, 0.22)
E_CAP_BAND = (0.58, 0.16, 0.12)
E_BRASS = (0.88, 0.70, 0.34)
E_VEST = (0.17, 0.18, 0.22)
E_VEST_DK = (0.10, 0.11, 0.14)
E_SHIRT = (0.90, 0.85, 0.76)
E_SHIRT_SHD = (0.64, 0.59, 0.54)
E_PANTS = (0.15, 0.15, 0.18)
E_BOOT = (0.16, 0.10, 0.07)
E_HAIR = (0.76, 0.75, 0.77)
E_SKIN = (0.74, 0.53, 0.40)
E_SKIN_SHD = (0.48, 0.32, 0.25)

M_COAT = (0.82, 0.74, 0.62)
M_COAT_HI = (0.94, 0.86, 0.72)
M_COAT_DK = (0.52, 0.44, 0.38)
M_SCARF = (0.78, 0.27, 0.16)
M_SCARF_HI = (0.94, 0.42, 0.24)
M_SCARF_DK = (0.50, 0.15, 0.10)
M_STRAP = (0.34, 0.19, 0.10)
M_HAIR = (0.14, 0.09, 0.08)
M_BOOT = (0.19, 0.11, 0.08)
M_SKIN = (0.80, 0.59, 0.46)
M_SKIN_SHD = (0.52, 0.36, 0.29)


def _sh(c, k):
    return (min(1.3, c[0] * k), min(1.3, c[1] * k), min(1.3, c[2] * k))


# ========================================== ELIAS (E) — BACK VIEW
def draw_E_back(ctx, t, g, step_phase=0.0, head_tilt=0.0, detail=1.0):
    """
    Stationmaster Elias from behind. Anchor (0, 0) between boots, top of cap at y = -1.0.
    """
    br = 0.003 * math.sin(t * 1.65)
    sway = 0.005 * g
    bob = abs(math.sin(step_phase)) * 0.014 if step_phase > 0.0 else 0.0
    st_l = math.sin(step_phase) * 0.025 if step_phase > 0.0 else 0.0
    st_r = -st_l

    # Boots & dark trousers
    for sgn, dy_st in ((-1.0, st_l), (1.0, st_r)):
        lx = sgn * 0.056 + sway * 0.3
        ribbon(ctx, [(lx, -0.44 - bob), (lx, -0.14 + dy_st)], 0.068, 0.056, E_PANTS)
        fill_shape(
            ctx,
            [(lx - 0.033, -0.15 + dy_st), (lx + 0.033, -0.15 + dy_st),
             (lx + 0.036, dy_st), (lx - 0.036, dy_st)],
            E_BOOT,
        )

    # Rolled-sleeve ivory linen arms at sides
    for sgn in (-1.0, 1.0):
        sh_x = sgn * 0.132 + sway
        sh_y = -0.785 + br - bob
        el_x = sgn * 0.156 + sway * 1.1
        el_y = -0.625 + br - bob
        wr_x = sgn * 0.148 + sway * 1.2
        wr_y = -0.485 + br - bob
        # Upper linen sleeve
        ribbon(ctx, [(sh_x, sh_y), (el_x, el_y)], 0.064, 0.054, E_SHIRT if sgn > 0 else E_SHIRT_SHD)
        # Rolled cuff band at elbow
        ribbon(ctx, [(el_x - 0.005, el_y - 0.012), (el_x + 0.005, el_y + 0.012)], 0.060, 0.058, E_SHIRT)
        # Sun-weathered forearm & hand
        ribbon(ctx, [(el_x, el_y + 0.01), (wr_x, wr_y)], 0.044, 0.034, E_SKIN if sgn > 0 else E_SKIN_SHD)
        ctx.arc(wr_x, wr_y + 0.012, 0.020, 0.0, TAU)
        ctx.set_source_rgb(*(E_SKIN if sgn > 0 else E_SKIN_SHD))
        ctx.fill()

    # Tailored dark slate waistcoat torso + back cinch strap
    vest_pts = [
        (-0.115 + sway * 0.6, -0.43 - bob),
        (-0.142 + sway, -0.79 + br - bob),
        (-0.055 + sway, -0.835 + br - bob),
        (0.055 + sway, -0.835 + br - bob),
        (0.142 + sway, -0.79 + br - bob),
        (0.115 + sway * 0.6, -0.43 - bob),
    ]
    fill_shape(ctx, vest_pts, E_VEST, grad=lgrad(-0.14, -0.65, 0.14, -0.65, E_VEST_DK, _sh(E_VEST, 1.28)))
    if detail > 0.4:
        # Back waist cinch strap & brass buckle
        ribbon(ctx, [(-0.085 + sway * 0.7, -0.52 - bob), (0.085 + sway * 0.7, -0.52 - bob)], 0.018, 0.018, E_VEST_DK)
        fill_poly(ctx, [(-0.014 + sway * 0.7, -0.532 - bob), (0.014 + sway * 0.7, -0.532 - bob),
                        (0.014 + sway * 0.7, -0.508 - bob), (-0.014 + sway * 0.7, -0.508 - bob)], E_BRASS)

    # White linen shirt collar
    fill_shape(
        ctx,
        [(-0.058 + sway, -0.832 + br - bob), (0.058 + sway, -0.832 + br - bob),
         (0.048 + sway, -0.860 + br - bob), (-0.048 + sway, -0.860 + br - bob)],
        E_SHIRT,
    )

    # Neck, silver hair nape & peaked stationmaster cap
    hx = sway * 1.1 + head_tilt * 0.02
    hy = -0.915 + br - bob
    fill_shape(ctx, [(hx - 0.046, hy + 0.055), (hx + 0.046, hy + 0.055), (hx + 0.052, hy - 0.01), (hx - 0.052, hy - 0.01)], E_SKIN_SHD)
    # Silver hair below cap band
    fill_shape(ctx, [(hx - 0.056, hy + 0.028), (hx + 0.056, hy + 0.028), (hx + 0.060, hy - 0.022), (hx - 0.060, hy - 0.022)], E_HAIR)
    # Crimson cap band & flared navy crown
    fill_poly(ctx, [(hx - 0.060, hy - 0.018), (hx + 0.060, hy - 0.018), (hx + 0.062, hy - 0.038), (hx - 0.062, hy - 0.038)], E_CAP_BAND)
    fill_shape(
        ctx,
        [(hx - 0.062, hy - 0.036), (hx - 0.074, hy - 0.072), (hx, hy - 0.090),
         (hx + 0.074, hy - 0.072), (hx + 0.062, hy - 0.036)],
        E_CAP, grad=lgrad(hx - 0.07, hy - 0.07, hx + 0.07, hy - 0.07, E_CAP, _sh(E_CAP, 1.45)),
    )


# ========================================== ELIAS (E) — SIDE / ACTION RIG
def draw_E_side(ctx, t, g, pull_lever=0.0, lever_grip_xy=None, cap_tip=0.0, facing=1.0, detail=1.0):
    """
    Stationmaster Elias in side profile (+X when facing=+1.0).
    Supports two-handed lever hauling (`pull_lever` in [0,1] + `lever_grip_xy`)
    and respectful cap-tipping farewell (`cap_tip` in [0,1])!
    """
    ctx.save()
    ctx.scale(facing, 1.0)

    lean = -0.10 * pull_lever + 0.015 * cap_tip
    br = 0.003 * math.sin(t * 1.7)

    # Legs & leather boots (braced wide when hauling lever!)
    b_back_x = -0.045 - 0.065 * pull_lever
    b_front_x = 0.035 + 0.065 * pull_lever
    hip_x = lean * 0.45
    hip_y = -0.44 + 0.025 * pull_lever

    # Far leg & heeled leather work-boot
    ribbon(ctx, [(hip_x - 0.01, hip_y), (b_back_x, -0.22), (b_back_x - 0.008, -0.075)], 0.070, 0.052, _sh(E_PANTS, 0.78))
    fill_poly(
        ctx,
        [(b_back_x - 0.032, -0.085), (b_back_x + 0.024, -0.085), (b_back_x + 0.034, -0.038),
         (b_back_x + 0.068, -0.016), (b_back_x + 0.066, 0.0), (b_back_x - 0.034, 0.0)],
        _sh(E_BOOT, 0.80),
    )

    # Near leg & heeled leather work-boot
    ribbon(ctx, [(hip_x + 0.015, hip_y), (b_front_x, -0.22), (b_front_x, -0.075)], 0.074, 0.054, E_PANTS)
    fill_poly(
        ctx,
        [(b_front_x - 0.030, -0.085), (b_front_x + 0.028, -0.085), (b_front_x + 0.038, -0.038),
         (b_front_x + 0.074, -0.016), (b_front_x + 0.072, 0.0), (b_front_x - 0.032, 0.0)],
        E_BOOT,
    )

    # Far arm (if reaching for lever)
    sh_x = lean + 0.005
    sh_y = -0.785 + br + 0.03 * pull_lever
    if lever_grip_xy is not None:
        gx, gy = lever_grip_xy[0] * facing, lever_grip_xy[1]
        el_far = (mix(sh_x, gx, 0.48) - 0.03, mix(sh_y, gy, 0.55) + 0.05)
        ribbon(ctx, [(sh_x + 0.02, sh_y), el_far], 0.058, 0.048, E_SHIRT_SHD)
        ribbon(ctx, [el_far, (gx, gy + 0.02)], 0.042, 0.032, E_SKIN_SHD)

    # Waistcoat & linen torso
    torso_pts = [
        (hip_x - 0.085, hip_y + 0.01),
        (sh_x - 0.095, sh_y - 0.01),
        (sh_x + 0.075, sh_y - 0.02),
        (hip_x + 0.092, hip_y + 0.01),
    ]
    fill_shape(ctx, torso_pts, E_VEST, grad=lgrad(sh_x - 0.09, sh_y, sh_x + 0.09, sh_y, E_VEST_DK, _sh(E_VEST, 1.3)))

    # Antique gold pocket-watch chain catenary on side of waistcoat!
    if detail > 0.4:
        ctx.set_source_rgb(*E_BRASS)
        ctx.set_line_width(0.0055)
        cr_path(
            ctx,
            [(hip_x + 0.02, hip_y - 0.14), (hip_x + 0.055, hip_y - 0.09), (hip_x + 0.082, hip_y - 0.13)],
            closed=False,
        )
        ctx.stroke()

    # Collar, weathered profile head, silver mustache, spectacles & stationmaster cap
    hx = sh_x + 0.018 + 0.015 * cap_tip
    hy = sh_y - 0.120 + 0.012 * cap_tip
    # Neck column + crisp folded linen shirt collar
    fill_poly(ctx, [(hx - 0.028, sh_y + 0.01), (hx + 0.026, sh_y + 0.01), (hx + 0.024, hy + 0.040), (hx - 0.026, hy + 0.040)], E_SKIN_SHD)
    fill_poly(ctx, [(sh_x - 0.032, sh_y + 0.015), (sh_x + 0.048, sh_y + 0.015), (hx + 0.034, hy + 0.058), (hx - 0.030, hy + 0.058)], E_SHIRT)

    # Head silhouette with nose & chin
    head_pts = [
        (hx - 0.048, hy + 0.045), (hx - 0.052, hy - 0.035), (hx + 0.015, hy - 0.052),
        (hx + 0.048, hy - 0.015), (hx + 0.064, hy + 0.008), (hx + 0.048, hy + 0.022),
        (hx + 0.045, hy + 0.052), (hx + 0.008, hy + 0.056),
    ]
    fill_shape(ctx, head_pts, E_SKIN)
    # Silver hair at back/temple & full silver handlebar mustache
    fill_shape(ctx, [(hx - 0.054, hy + 0.032), (hx - 0.056, hy - 0.030), (hx + 0.005, hy - 0.028), (hx - 0.018, hy + 0.028)], E_HAIR)
    fill_shape(ctx, [(hx + 0.028, hy + 0.020), (hx + 0.058, hy + 0.024), (hx + 0.052, hy + 0.038), (hx + 0.022, hy + 0.034)], E_HAIR)

    # Profile eye, silver brow & gold-wire spectacles glint
    if detail > 0.45:
        ribbon(ctx, [(hx + 0.026, hy - 0.014), (hx + 0.046, hy - 0.013)], 0.006, 0.004, E_HAIR)
        ctx.arc(hx + 0.038, hy - 0.004, 0.0045, 0.0, TAU)
        ctx.set_source_rgb(0.16, 0.14, 0.12)
        ctx.fill()
        ctx.set_source_rgb(*E_BRASS)
        ctx.set_line_width(0.004)
        ctx.arc(hx + 0.042, hy - 0.004, 0.011, 0.0, TAU)
        ctx.stroke()
        ctx.move_to(hx + 0.002, hy - 0.004)
        ctx.line_to(hx + 0.031, hy - 0.004)
        ctx.stroke()

    # Peaked stationmaster cap (tilts slightly with cap_tip!)
    ctx.save()
    ctx.translate(hx, hy - 0.038)
    ctx.rotate(0.16 * cap_tip)
    fill_poly(ctx, [(-0.056, 0.008), (0.052, 0.008), (0.054, -0.012), (-0.058, -0.012)], E_CAP_BAND)
    fill_shape(ctx, [(-0.060, -0.010), (-0.068, -0.044), (0.015, -0.058), (0.068, -0.034), (0.054, -0.010)], E_CAP)
    # Glossy black visor bill
    ribbon(ctx, [(0.042, 0.004), (0.088, 0.014)], 0.014, 0.006, (0.06, 0.06, 0.08))
    ctx.restore()

    # Near arm: either gripping lever, tipping cap, or relaxed at side
    if lever_grip_xy is not None:
        gx, gy = lever_grip_xy[0] * facing, lever_grip_xy[1]
        el_pt = (mix(sh_x, gx, 0.44) - 0.04, mix(sh_y, gy, 0.56) + 0.065)
        wr_pt = (gx, gy)
    elif cap_tip > 0.02:
        el_pt = mix(np.array([sh_x - 0.01, sh_y + 0.16]), np.array([sh_x + 0.11, sh_y + 0.04]), cap_tip)
        wr_pt = mix(np.array([sh_x + 0.02, sh_y + 0.30]), np.array([hx + 0.075, hy - 0.032]), cap_tip)
        el_pt, wr_pt = tuple(el_pt), tuple(wr_pt)
    else:
        el_pt = (sh_x - 0.012, sh_y + 0.16)
        wr_pt = (sh_x + 0.022, sh_y + 0.30)

    ribbon(ctx, [(sh_x, sh_y + 0.015), el_pt], 0.066, 0.054, E_SHIRT)
    ribbon(ctx, [(el_pt[0] - 0.005, el_pt[1] - 0.008), (el_pt[0] + 0.008, el_pt[1] + 0.008)], 0.060, 0.058, E_SHIRT)
    ribbon(ctx, [el_pt, wr_pt], 0.045, 0.034, E_SKIN)
    ctx.arc(wr_pt[0], wr_pt[1], 0.022, 0.0, TAU)
    ctx.set_source_rgb(*E_SKIN)
    ctx.fill()

    ctx.restore()


# ========================================== ELIAS (E) — SHOT 3 WATCH MACRO HAND
def draw_E_watch_macro_hand(ctx, t, g):
    """
    85mm Macro of Elias's sun-weathered left hand cradling his open brass railroad pocket watch.
    Origin (0, 0) is watch center; scale = ~0.76 * H.
    Sleeve enters from far beyond bottom-left (-1.45, +1.05) so zero cutoff can occur!
    """
    # 1. Rolled ivory shirt cuff & dark vest edge entering from bottom-left
    ribbon(ctx, [(-1.45, 0.98), (-0.88, 0.62), (-0.48, 0.34)], 0.38, 0.28, E_SHIRT_SHD)
    ribbon(ctx, [(-0.54, 0.38), (-0.44, 0.31)], 0.30, 0.29, E_SHIRT)

    # 2. Sun-weathered palm & thumb cradling the brass pocket watch
    palm_pts = [
        (-0.50, 0.34), (-0.34, 0.06), (-0.06, 0.02), (0.28, 0.12),
        (0.32, 0.38), (0.04, 0.48), (-0.32, 0.44),
    ]
    fill_shape(ctx, palm_pts, E_SKIN_SHD, grad=lgrad(-0.45, 0.40, 0.28, 0.12, E_SKIN_SHD, E_SKIN))

    # Antique brass watch chain looping gracefully off bottom-right toward waistcoat
    chain_pts = [(0.0, -0.62), (0.16, -0.58), (0.42, -0.22), (0.64, 0.36), (0.95, 0.95)]
    ctx.set_source_rgb(0.76, 0.56, 0.22)
    ctx.set_line_width(0.022)
    cr_path(ctx, chain_pts, closed=False)
    ctx.stroke()
    ctx.set_source_rgba(1.0, 0.86, 0.48, 0.65)
    ctx.set_line_width(0.007)
    cr_path(ctx, chain_pts, closed=False)
    ctx.stroke()

    # 3. Open antique brass railroad pocket watch
    draw_pocket_watch(ctx, t, dusk_u=0.18, detail=1.0)

    # 4. Curled weathered fingers & thumb overlapping lower/left rim of watch case
    # Thumb resting along left brass bezel
    ribbon(ctx, [(-0.42, 0.22), (-0.43, -0.02), (-0.36, -0.20)], 0.125, 0.092, E_SKIN)
    # Warm fingernail highlight on thumb
    ctx.arc(-0.365, -0.185, 0.028, 0.0, TAU)
    ctx.set_source_rgba(0.92, 0.74, 0.60, 0.55)
    ctx.fill()

    # Three fingertips supporting bottom-right edge of brass bezel
    for k, (fx, fy) in enumerate(((0.16, 0.41), (0.29, 0.33), (0.37, 0.21))):
        ribbon(
            ctx,
            [(fx + 0.10, fy + 0.10), (fx + 0.03, fy + 0.03), (fx, fy)],
            0.092 - k * 0.008, 0.074 - k * 0.006,
            _sh(E_SKIN, 0.94 - k * 0.07),
        )


# ========================================== ELIAS (E) — SHOT 11 STROBING PORTRAIT
def draw_E_portrait_strobe(ctx, t, g, strobe_int=0.0, look_follow=0.0):
    """
    55mm Three-Quarter Close-Up Portrait of Stationmaster Elias on the darkening platform
    as illuminated golden Pullman coach windows rush past to camera-right (+X)!
    Origin (0, 0) at head center; shoulders extend past y = +1.85 below frame bottom.
    """
    # Dynamic skin/fabric shading driven by passing golden coach window rectangles!
    warm = np.array([1.08, 0.72, 0.34])
    cool_sk = np.array([0.46, 0.36, 0.38])
    sk_lit = tuple(mix(cool_sk * 1.18, warm * 0.92, strobe_int))
    sk_shd = tuple(mix(cool_sk * 0.72, warm * 0.46, strobe_int * 0.45))
    shirt_lit = tuple(mix(np.array([0.48, 0.48, 0.56]), np.array([0.98, 0.84, 0.58]), strobe_int))
    vest_lit = tuple(mix(np.array(E_VEST), np.array([0.36, 0.28, 0.22]), strobe_int * 0.65))

    br = 0.006 * math.sin(t * 1.6)
    turn_dx = 0.028 * look_follow

    # 1. Weathered neck anchored deep below shirt collar (drawn FIRST so collar & vest overlap cleanly!)
    fill_poly(ctx, [(-0.20, 0.82), (0.20, 0.82), (0.16, 0.24), (-0.18, 0.24)], sk_shd)
    # Subtle sternocleidomastoid shadow under chin
    fill_poly(ctx, [(-0.16, 0.46), (0.12, 0.44), (0.06, 0.34), (-0.14, 0.34)], _sh(sk_shd, 0.76))

    # Shoulders, waistcoat & crisp folded linen shirt collar extending well past bottom (y = 1.90)
    fill_shape(
        ctx,
        [(-0.92, 1.90), (-0.80, 0.82 + br), (-0.36, 0.62 + br),
         (0.36, 0.64 + br), (0.76, 0.86 + br), (0.88, 1.90)],
        vest_lit, grad=lgrad(-0.75, 0.9, 0.75, 0.9, E_VEST_DK, vest_lit),
    )
    # V-opening of ivory linen shirt + crisp folded collar wings hugging neck!
    fill_poly(
        ctx,
        [(-0.22, 0.56 + br), (0.24, 0.56 + br), (0.06, 1.32), (-0.04, 1.32)],
        shirt_lit,
    )
    fill_poly(ctx, [(-0.22, 0.48 + br), (-0.02, 0.64 + br), (-0.12, 0.76 + br), (-0.28, 0.60 + br)], _sh(shirt_lit, 0.86))
    fill_poly(ctx, [(0.22, 0.48 + br), (0.04, 0.64 + br), (0.14, 0.76 + br), (0.28, 0.60 + br)], shirt_lit)

    # Brass waistcoat buttons & watch-chain glint
    for by in (1.38, 1.56):
        ctx.arc(0.02, by, 0.020, 0.0, TAU)
        ctx.set_source_rgb(*(mix(np.array([0.45, 0.38, 0.26]), np.array([1.0, 0.84, 0.42]), strobe_int)))
        ctx.fill()

    # 2. Three-quarter face facing slightly right (+X toward passing train)

    face_pts = [
        (-0.28, -0.18), (-0.24, -0.40), (0.04 + turn_dx, -0.43),
        (0.24 + turn_dx, -0.30), (0.27 + turn_dx, -0.10),
        (0.33 + turn_dx, 0.03),   # bridge/tip of nose
        (0.26 + turn_dx, 0.11),
        (0.25 + turn_dx, 0.31),   # jaw/chin
        (0.06 + turn_dx, 0.41),
        (-0.18, 0.34), (-0.29, 0.12),
    ]
    fill_shape(ctx, face_pts, sk_lit, grad=lgrad(-0.28, 0.0, 0.32, 0.0, sk_shd, sk_lit))

    # Left ear
    fill_shape(ctx, [(-0.27, -0.08), (-0.34, -0.05), (-0.33, 0.12), (-0.26, 0.14)], sk_shd)

    # Silver sideburns & temple hair stirred gently by train slipstream!
    slip = 0.022 * math.sin(t * 7.5) * g
    fill_shape(
        ctx,
        [(-0.31, 0.10), (-0.34 - slip, -0.18), (-0.20, -0.28), (-0.16, -0.06), (-0.22, 0.12)],
        E_HAIR,
    )

    # Expressive weathered brow creases & eyes tracking the train
    ctx.set_source_rgba(0.22, 0.15, 0.14, 0.45)
    ctx.set_line_width(0.008)
    for fy in (-0.25, -0.21):
        cr_path(ctx, [(-0.02 + turn_dx, fy), (0.14 + turn_dx, fy - 0.01), (0.24 + turn_dx, fy + 0.01)], closed=False)
        ctx.stroke()

    # Silver eyebrows
    ribbon(ctx, [(-0.06 + turn_dx, -0.135), (0.08 + turn_dx, -0.150), (0.15 + turn_dx, -0.135)], 0.026, 0.016, E_HAIR)
    ribbon(ctx, [(0.19 + turn_dx, -0.138), (0.26 + turn_dx, -0.146)], 0.022, 0.014, E_HAIR)

    # Eyes + pupil gaze shifting gently with look_follow
    for ex, ey, er in ((0.06 + turn_dx, -0.085, 0.036), (0.22 + turn_dx, -0.088, 0.026)):
        fill_shape(ctx, [(ex - er, ey), (ex, ey - er * 0.48), (ex + er, ey), (ex, ey + er * 0.42)], (0.88, 0.86, 0.84))
        px_ = ex + 0.008 * look_follow
        ctx.arc(px_, ey, er * 0.46, 0.0, TAU)
        ctx.set_source_rgb(0.20, 0.16, 0.13)
        ctx.fill()
        # Specular coach-window reflection dot in eye!
        if strobe_int > 0.08:
            ctx.arc(px_ + 0.006, ey - 0.005, 0.006, 0.0, TAU)
            ctx.set_source_rgba(1.0, 0.88, 0.58, 0.85 * strobe_int)
            ctx.fill()

    # Gold-wire spectacles with warm amber window glint across lenses!
    spec_col = tuple(mix(np.array([0.52, 0.44, 0.30]), np.array([1.0, 0.86, 0.46]), strobe_int))
    ctx.set_source_rgb(*spec_col)
    ctx.set_line_width(0.010)
    for lx, ly, rx_r, ry_r in ((0.06 + turn_dx, -0.082, 0.058, 0.046), (0.225 + turn_dx, -0.085, 0.044, 0.042)):
        ctx.save()
        ctx.translate(lx, ly)
        ctx.scale(rx_r, ry_r)
        ctx.arc(0.0, 0.0, 1.0, 0.0, TAU)
        ctx.restore()
        ctx.stroke()
        if strobe_int > 0.05:
            ctx.save()
            ctx.translate(lx, ly)
            ctx.scale(rx_r * 0.88, ry_r * 0.88)
            ctx.arc(0.0, 0.0, 1.0, 0.0, TAU)
            ctx.restore()
            ctx.set_source_rgba(1.0, 0.82, 0.44, 0.24 * strobe_int)
            ctx.fill()
            ctx.set_source_rgb(*spec_col)
    # Bridge & earpiece wire
    ctx.move_to(0.118 + turn_dx, -0.088)
    ctx.line_to(0.181 + turn_dx, -0.088)
    ctx.move_to(-0.27, -0.06)
    ctx.line_to(0.002 + turn_dx, -0.082)
    ctx.stroke()

    # Full silver handlebar mustache stirred slightly by slipstream
    must_pts = [
        (0.03 + turn_dx, 0.18), (0.15 + turn_dx, 0.145), (0.27 + turn_dx, 0.155),
        (0.32 + turn_dx, 0.215), (0.24 + turn_dx, 0.235), (0.16 + turn_dx, 0.215),
        (0.02 + turn_dx, 0.245), (-0.04 + turn_dx, 0.225),
    ]
    fill_shape(ctx, must_pts, tuple(mix(np.array([0.62, 0.62, 0.68]), np.array([0.96, 0.84, 0.66]), strobe_int * 0.65)))

    # 3. Peaked Stationmaster Cap with brass badge & glossy black visor
    fill_poly(ctx, [(-0.31, -0.26), (0.26 + turn_dx * 0.5, -0.27), (0.27 + turn_dx * 0.5, -0.35), (-0.32, -0.34)], E_CAP_BAND)
    fill_shape(
        ctx,
        [(-0.32, -0.34), (-0.37, -0.50), (0.0, -0.58), (0.31 + turn_dx * 0.5, -0.47), (0.27 + turn_dx * 0.5, -0.34)],
        E_CAP,
    )
    # Visor bill
    fill_shape(
        ctx,
        [(-0.08, -0.27), (0.26 + turn_dx * 0.5, -0.27), (0.40 + turn_dx * 0.6, -0.20), (0.10 + turn_dx * 0.4, -0.20)],
        (0.07, 0.07, 0.10),
    )
    # Brass stationmaster cap emblem
    ctx.arc(0.11 + turn_dx * 0.4, -0.41, 0.028, 0.0, TAU)
    ctx.set_source_rgb(*spec_col)
    ctx.fill()


# ========================================== CLARA (M) — BACK VIEW
def draw_M_back(ctx, t, g, with_suitcase=True, detail=1.0):
    """
    Traveler Clara from behind. Anchor (0, 0) between ankle boots, crown at y = -1.0.
    """
    br = 0.003 * math.sin(t * 1.9 + 0.5)
    sway = 0.007 * g

    # Optional cognac leather suitcase resting on platform beside her right boot
    if with_suitcase:
        ctx.save()
        ctx.translate(0.22, 0.0)
        ctx.scale(0.46, 0.46)
        draw_suitcase(ctx, detail=detail)
        ctx.restore()

    # Legs & dark leather ankle boots
    for sgn in (-1.0, 1.0):
        lx = sgn * 0.046 + sway * 0.3
        ribbon(ctx, [(lx, -0.34), (lx, -0.11)], 0.044, 0.036, (0.20, 0.18, 0.20))
        fill_shape(ctx, [(lx - 0.027, -0.12), (lx + 0.027, -0.12), (lx + 0.030, 0.0), (lx - 0.030, 0.0)], M_BOOT)

    # Tailored sand-ivory linen coat with wind-blown A-line flare
    hem_wind = 0.028 * g + 0.008 * math.sin(t * 3.8) * g
    coat_pts = [
        (-0.155 + hem_wind * 0.5, -0.23),
        (-0.105 + sway * 0.7, -0.56),
        (-0.128 + sway, -0.79 + br),
        (0.0 + sway, -0.835 + br),
        (0.128 + sway, -0.79 + br),
        (0.105 + sway * 0.7, -0.56),
        (0.168 + hem_wind, -0.225),
    ]
    fill_shape(ctx, coat_pts, M_COAT, grad=lgrad(-0.15, -0.55, 0.16, -0.55, M_COAT_DK, M_COAT_HI))

    # Coat arms & cross-body leather satchel
    for sgn in (-1.0, 1.0):
        sx = sgn * 0.118 + sway
        sy = -0.78 + br
        wx = sgn * 0.132 + sway * 1.2 + (0.01 * g if sgn > 0 else 0.0)
        wy = -0.50 + br
        ribbon(ctx, [(sx, sy), (wx, wy)], 0.052, 0.038, M_COAT_HI if sgn > 0 else M_COAT_DK)

    if detail > 0.35:
        # Back waist belt tab & diagonal leather satchel strap
        ribbon(ctx, [(-0.085 + sway * 0.7, -0.56), (0.085 + sway * 0.7, -0.56)], 0.020, 0.020, M_COAT_DK)
        ribbon(ctx, [(0.085 + sway, -0.815 + br), (-0.115 + sway * 0.6, -0.48)], 0.018, 0.018, M_STRAP)
        fill_shape(
            ctx,
            [(-0.155 + sway * 0.5, -0.50), (-0.095 + sway * 0.5, -0.49),
             (-0.090 + sway * 0.5, -0.37), (-0.160 + sway * 0.5, -0.38)],
            M_STRAP,
        )

    # Terracotta-vermilion silk scarf collar + wind-streaming scarf tail!
    fill_shape(
        ctx,
        [(-0.092 + sway, -0.81 + br), (0.092 + sway, -0.81 + br),
         (0.068 + sway, -0.855 + br), (-0.068 + sway, -0.855 + br)],
        M_SCARF, grad=lgrad(-0.09, -0.83, 0.09, -0.83, M_SCARF_DK, M_SCARF_HI),
    )
    tail_pts = [
        (0.042 + sway, -0.818 + br),
        (0.095 + 0.045 * g, -0.768 + 0.010 * math.sin(t * 5.2) * g),
        (0.145 + 0.088 * g, -0.728 - 0.014 * math.sin(t * 5.2 - 0.8) * g),
        (0.195 + 0.130 * g, -0.692 + 0.020 * math.sin(t * 5.2 - 1.6) * g),
    ]
    ribbon(ctx, tail_pts, 0.034, 0.018, M_SCARF_HI)

    # Dark chestnut head & low chignon bun + wind wisps
    hx = sway * 1.15
    hy = -0.922 + br
    ctx.save()
    ctx.translate(hx, hy)
    ctx.scale(0.054, 0.066)
    ctx.arc(0.0, 0.0, 1.0, 0.0, TAU)
    ctx.restore()
    ctx.set_source_rgb(*M_HAIR)
    ctx.fill()

    # Low chignon bun at nape
    ctx.arc(hx, hy + 0.036, 0.034, 0.0, TAU)
    ctx.fill()
    if detail > 0.45:
        for k in range(3):
            wy_ = hy + 0.015 + k * 0.014
            ribbon(
                ctx,
                [(hx + 0.03, wy_), (hx + 0.07 + 0.04 * g, wy_ + 0.012 * math.sin(t * 5.8 + k))],
                0.008, 0.0015, M_HAIR,
            )


# ========================================== CLARA (M) — SIDE BOARDING RIG
def draw_M_side(ctx, t, g, lift_case=0.0, step_up=0.0, facing=1.0, detail=1.0):
    """
    Traveler Clara in side profile (+X when facing=+1) lifting her suitcase to board in Shot 8.
    """
    ctx.save()
    ctx.scale(facing, 1.0)
    dy_up = -0.09 * step_up
    br = 0.003 * math.sin(t * 2.0)

    # Boots & legs (front leg stepping onto coach step as step_up increases)
    ribbon(ctx, [(-0.015, -0.36 + dy_up), (-0.025, -0.10 + dy_up * 0.4)], 0.044, 0.035, (0.20, 0.18, 0.20))
    fill_shape(ctx, [(-0.05, -0.11 + dy_up * 0.4), (0.01, -0.11 + dy_up * 0.4), (0.04, dy_up * 0.4), (-0.05, dy_up * 0.4)], _sh(M_BOOT, 0.82))

    fx = 0.02 + 0.07 * step_up
    fy = dy_up - 0.07 * step_up
    ribbon(ctx, [(0.015, -0.36 + dy_up), (fx, -0.11 + fy)], 0.046, 0.036, (0.23, 0.20, 0.22))
    fill_shape(ctx, [(fx - 0.025, -0.12 + fy), (fx + 0.03, -0.12 + fy), (fx + 0.065, fy), (fx - 0.025, fy)], M_BOOT)

    # Flowing sand-ivory linen coat
    coat = [
        (-0.13 - 0.03 * g, -0.22 + dy_up),
        (-0.08, -0.56 + dy_up),
        (-0.065, -0.79 + br + dy_up),
        (0.055, -0.79 + br + dy_up),
        (0.075, -0.55 + dy_up),
        (0.115, -0.22 + dy_up),
    ]
    fill_shape(ctx, coat, M_COAT, grad=lgrad(-0.12, -0.5, 0.12, -0.5, M_COAT_DK, M_COAT_HI))

    # Terracotta scarf & trailing silk ribbon
    fill_shape(ctx, [(-0.06, -0.79 + dy_up), (0.065, -0.79 + dy_up), (0.055, -0.845 + dy_up), (-0.05, -0.845 + dy_up)], M_SCARF)
    ribbon(
        ctx,
        [(-0.04, -0.81 + dy_up), (-0.13 - 0.07 * g, -0.75 + dy_up + 0.015 * math.sin(t * 5.0))],
        0.032, 0.010, M_SCARF_HI,
    )

    # Head, profile nose/chin, eye/lash & low chignon
    hx, hy = 0.01, -0.915 + br + dy_up
    fill_shape(
        ctx,
        [(hx - 0.038, hy + 0.04), (hx - 0.042, hy - 0.04), (hx + 0.028, hy - 0.048),
         (hx + 0.045, hy - 0.012), (hx + 0.056, hy + 0.004), (hx + 0.044, hy + 0.018),
         (hx + 0.042, hy + 0.045)],
        M_SKIN,
    )
    # Profile brow, dark iris & delicate eyelash
    ribbon(ctx, [(hx + 0.018, hy - 0.018), (hx + 0.038, hy - 0.016)], 0.005, 0.003, M_HAIR)
    ctx.arc(hx + 0.031, hy - 0.007, 0.0045, 0.0, TAU)
    ctx.set_source_rgb(0.22, 0.14, 0.10)
    ctx.fill()
    ribbon(ctx, [(hx + 0.024, hy - 0.010), (hx + 0.040, hy - 0.009)], 0.004, 0.002, M_HAIR)
    ribbon(ctx, [(hx + 0.030, hy + 0.024), (hx + 0.043, hy + 0.024)], 0.0045, 0.003, (0.74, 0.38, 0.34))

    fill_shape(ctx, [(hx - 0.048, hy + 0.035), (hx - 0.052, hy - 0.045), (hx + 0.032, hy - 0.052), (hx - 0.005, hy + 0.01)], M_HAIR)
    ctx.arc(hx - 0.056, hy + 0.018, 0.030, 0.0, TAU)
    ctx.set_source_rgb(*M_HAIR)
    ctx.fill()
    ribbon(ctx, [(hx - 0.072, hy + 0.005), (hx - 0.042, hy + 0.030)], 0.006, 0.003, (0.74, 0.44, 0.20))

    # Near arm + carried saddle-leather suitcase!
    sh_pt = (0.01, -0.76 + dy_up)
    wr_pt = (0.06 + 0.05 * lift_case, -0.48 - 0.07 * lift_case + dy_up)
    ribbon(ctx, [sh_pt, (0.025, -0.62 + dy_up), wr_pt], 0.050, 0.036, M_COAT_HI)
    ctx.save()
    ctx.translate(wr_pt[0], wr_pt[1] + 0.17)
    ctx.rotate(-0.06 * lift_case)
    ctx.scale(0.42, 0.42)
    draw_suitcase(ctx, detail=detail)
    ctx.restore()
    ctx.arc(wr_pt[0], wr_pt[1], 0.018, 0.0, TAU)
    ctx.set_source_rgb(*M_SKIN)
    ctx.fill()

    ctx.restore()


# ========================================== CLARA (M) — SHOT 4 PROFILE CLOSE-UP
def draw_M_profile_closeup(ctx, t, g, blink=0.0, glance_down=0.0, nod=0.0):
    """
    80mm Intimate Profile Close-Up of Clara facing right (+X) toward the golden canyon sun!
    Origin (0, 0) at head center; coat shoulders extend past y = +1.88 below frame bottom.
    """
    br = 0.007 * math.sin(t * 1.95)
    gg = float(g)

    ctx.save()
    ctx.rotate(0.038 * nod)  # gentle resolving nod

    # 1. Sand-ivory linen coat shoulders & collar extending cleanly off bottom of screen
    coat_pts = [
        (-0.96, 1.88), (-0.84, 0.88 + br), (-0.54, 0.67 + br), (-0.18, 0.62 + br),
        (0.14, 0.68 + br), (0.32, 0.88 + br), (0.44, 1.88),
    ]
    fill_shape(ctx, coat_pts, M_COAT, grad=lgrad(-0.80, 0.95, 0.32, 0.95, M_COAT_DK, M_COAT_HI))
    ribbon(ctx, [(-0.44, 0.68 + br), (-0.24, 1.12), (-0.04, 1.84)], 0.082, 0.082, M_STRAP)

    # 2. Neck
    fill_shape(
        ctx,
        [(-0.28, 0.48), (-0.23, 0.12), (0.09, 0.16), (0.06, 0.48)],
        M_SKIN_SHD, grad=lgrad(-0.26, 0.30, 0.11, 0.30, M_SKIN_SHD, M_SKIN),
    )

    # 3. Sculpted profile face (forehead, nose bridge, tip, philtrum, lips, chin, jaw)
    face_pts = [
        (0.145, -0.340),
        (0.196, -0.220),
        (0.194, -0.130),
        (0.278, 0.015),   # nose tip
        (0.222, 0.052),
        (0.244, 0.094),   # upper lip
        (0.214, 0.122),
        (0.236, 0.150),   # lower lip
        (0.200, 0.198),
        (0.218, 0.258),   # chin
        (0.140, 0.302),
        (-0.080, 0.252),
        (-0.235, 0.090),
        (-0.255, -0.200),
        (-0.050, -0.395),
    ]
    fill_shape(ctx, face_pts, M_SKIN, grad=lgrad(-0.24, -0.05, 0.27, 0.04, M_SKIN_SHD, M_SKIN))

    # Warm golden sunlit blush on cheek & ear curve
    cheek_g = rgrad(0.12, 0.06, 0.01, 0.15, (0.94, 0.56, 0.42), M_SKIN, a0=0.30, a1=0.0)
    ctx.arc(0.12, 0.06, 0.15, 0.0, TAU)
    ctx.set_source(cheek_g)
    ctx.fill()

    ctx.set_source_rgba(0.36, 0.22, 0.18, 0.45)
    ctx.set_line_width(0.010)
    cr_path(ctx, [(-0.145, -0.045), (-0.168, -0.010), (-0.150, 0.048)], closed=False)
    ctx.stroke()

    # Lips & subtle nostril shadow
    fill_shape(ctx, [(0.244, 0.094), (0.210, 0.122), (0.162, 0.122), (0.205, 0.096)], (0.66, 0.36, 0.32))
    fill_shape(ctx, [(0.210, 0.122), (0.236, 0.150), (0.195, 0.162), (0.162, 0.122)], (0.76, 0.44, 0.39))
    ctx.arc(0.238, 0.036, 0.008, 0.0, TAU)
    ctx.set_source_rgba(0.30, 0.16, 0.13, 0.55)
    ctx.fill()

    # 4. Expressive profile eye, iris, golden catchlight & blink lid
    ex, ey = 0.148, -0.105
    open_amt = clamp01(1.0 - blink)
    ribbon(ctx, [(0.068, -0.176), (0.138, -0.188), (0.192, -0.170)], 0.020, 0.009, M_HAIR)

    if open_amt > 0.08:
        eh = 0.027 * open_amt
        fill_shape(ctx, [(ex - 0.042, ey + 0.004), (ex + 0.005, ey - eh), (ex + 0.038, ey + 0.002), (ex + 0.004, ey + eh * 0.85)], (0.94, 0.93, 0.92))
        ix = ex + 0.015 - 0.006 * glance_down
        iy = ey + 0.007 * glance_down
        ctx.save()
        ctx.translate(ix, iy)
        ctx.scale(0.68, 1.0)
        ctx.arc(0.0, 0.0, 0.020 * min(1.0, open_amt * 1.25), 0.0, TAU)
        ctx.restore()
        ctx.set_source_rgb(0.32, 0.20, 0.13)  # warm amber-hazel iris!
        ctx.fill()

        ctx.save()
        ctx.translate(ix + 0.002, iy)
        ctx.scale(0.62, 1.0)
        ctx.arc(0.0, 0.0, 0.009 * min(1.0, open_amt * 1.25), 0.0, TAU)
        ctx.restore()
        ctx.set_source_rgb(0.06, 0.05, 0.06)
        ctx.fill()

        # Golden sunset catchlight
        ctx.arc(ix + 0.006, iy - 0.006, 0.005, 0.0, TAU)
        ctx.set_source_rgba(1.0, 0.94, 0.76, 0.95)
        ctx.fill()

        # Upper lash line & delicate outward eyelashes
        ribbon(ctx, [(ex - 0.045, ey + 0.005), (ex + 0.005, ey - eh - 0.003), (ex + 0.044, ey + 0.001)], 0.011, 0.007, M_HAIR)
        for lx0, ly0, lx1, ly1 in ((ex + 0.028, ey - eh * 0.5, ex + 0.052, ey - eh * 0.95),
                                   (ex + 0.038, ey - eh * 0.1, ex + 0.060, ey - eh * 0.35)):
            ribbon(ctx, [(lx0, ly0), (lx1, ly1)], 0.006, 0.0015, M_HAIR)
    else:
        ribbon(ctx, [(ex - 0.044, ey + 0.006), (ex + 0.006, ey + 0.015), (ex + 0.044, ey + 0.006)], 0.012, 0.008, M_HAIR)
        for lx0, lx1 in ((ex + 0.020, ex + 0.042), (ex + 0.034, ex + 0.056)):
            ribbon(ctx, [(lx0, ey + 0.012), (lx1, ey + 0.024)], 0.006, 0.0015, M_HAIR)

    # 5. Sleek dark chestnut hair, low chignon bun & swept-back wind locks
    w1 = 0.020 * math.sin(t * 4.5) * gg
    hair_mass = [
        (0.148, -0.340), (0.068, -0.478), (-0.13, -0.532), (-0.36, -0.492),
        (-0.50 - 0.03 * gg, -0.35 + w1), (-0.52 - 0.03 * gg, -0.14 + w1),
        (-0.48, 0.12), (-0.46, 0.46), (-0.25, 0.46), (-0.24, 0.14),
        (-0.215, -0.055), (-0.165, -0.095), (-0.125, -0.035), (-0.090, 0.028),
        (-0.068, 0.006), (-0.058, -0.148), (0.025, -0.265), (0.112, -0.312),
    ]
    fill_shape(ctx, hair_mass, M_HAIR)

    # Full chignon bun resting at nape + subtle tortoiseshell hair-pin!
    ctx.arc(-0.50 - 0.02 * gg, 0.05 + w1 * 0.5, 0.145, 0.0, TAU)
    ctx.set_source_rgb(*M_HAIR)
    ctx.fill()
    ribbon(ctx, [(-0.62 - 0.02 * gg, -0.04), (-0.38 - 0.02 * gg, 0.12)], 0.018, 0.008, (0.72, 0.42, 0.18))

    # Wind-swept loose strands streaming back from chignon & crown
    rng = np.random.RandomState(23)
    for k in range(18):
        u = rng.rand()
        rx = -0.44 - 0.08 * u
        ry = mix(-0.34, 0.18, u)
        ln = 0.14 + 0.18 * rng.rand()
        ph = t * (4.1 + 1.9 * rng.rand()) + rng.rand() * 6.2
        pts = [
            (rx - ln * (j / 4.0) * (0.8 + 0.2 * gg),
             ry + ln * (j / 4.0) * 0.14 + 0.022 * math.sin(ph - j * 0.8) * (j / 4.0) * gg)
            for j in range(5)
        ]
        ribbon(ctx, pts, 0.018, 0.002, M_HAIR)

    # Soft swept-back side-parted temple locks
    for k, (bx, by, lx_e, ly_e, wd) in enumerate((
        (0.118, -0.325, -0.025, -0.145, 0.030),
        (0.068, -0.285, -0.082, -0.065, 0.024),
    )):
        sw_y = 0.010 * math.sin(t * 4.4 + k) * gg
        ribbon(ctx, [(bx, by), (mix(bx, lx_e, 0.48), mix(by, ly_e, 0.52) + 0.020), (lx_e - 0.012 * gg, ly_e + sw_y)], wd, 0.0025, M_HAIR)

    # 6. Terracotta-vermilion silk scarf wrapped softly around neck + fluttering tail
    for i, (y0, y1, col) in enumerate(((0.34, 0.48, M_SCARF_HI), (0.45, 0.60, M_SCARF), (0.56, 0.71, M_SCARF_DK))):
        pts = [(-0.46 - 0.02 * i, y0 + 0.02), (-0.12, y0), (0.16 + 0.02 * i, y0 + 0.04),
               (0.18 + 0.02 * i, y1 + 0.05), (-0.14, y1), (-0.50 - 0.02 * i, y1 + 0.02)]
        fill_shape(ctx, pts, col, grad=lgrad(-0.45, y0, 0.18, y1, _sh(col, 0.72), _sh(col, 1.15)))

    # Fluttering S-curved terracotta silk scarf tail streaming left in canyon breeze
    ribbon(
        ctx,
        [(-0.42, 0.52),
         (-0.66 - 0.08 * gg, 0.55 + 0.024 * math.sin(t * 5.1) * gg),
         (-0.88 - 0.15 * gg, 0.63 - 0.026 * math.sin(t * 5.1 - 0.9) * gg),
         (-1.10 - 0.22 * gg, 0.67 + 0.040 * math.sin(t * 5.1 - 1.8) * gg)],
        0.096, 0.044, M_SCARF,
    )
    ctx.restore()


# ========================================== SHOT 9 — CLARA THROUGH COACH WINDOW
def draw_coach_window_closeup(ctx, w, h, t, g, hand_to_glass=0.0):
    """
    Full-frame painterly composition for Shot 9 (85mm seen from outside through the
    brass-trimmed arched Pullman passenger window):
      - Exterior dark Pullman olive-green steel/wood paneling & gold pin-striping
      - Warm tungsten compartment interior with mahogany paneling, brass sconce & plush seat
      - Clara seated inside in three-quarter view looking out gently, raising her fingertips
        near the glass (`hand_to_glass` in [0, 1])
      - Exterior double-pane glass reflection of sunset canyon mesas & distant Elias silhouette!
    """
    # 1. Warm tungsten coach interior background inside window aperture
    win_w, win_h = 0.62 * w, 0.80 * h
    wx0, wy0 = (w - win_w) * 0.5, 0.12 * h

    int_grad = cairo.RadialGradient(w * 0.34, h * 0.30, 10.0, w * 0.45, h * 0.48, win_w * 0.85)
    int_grad.add_color_stop_rgba(0.0, 0.92, 0.62, 0.28, 1.0)
    int_grad.add_color_stop_rgba(0.55, 0.48, 0.26, 0.13, 1.0)
    int_grad.add_color_stop_rgba(1.0, 0.18, 0.09, 0.06, 1.0)
    ctx.rectangle(wx0 - 20, wy0 - 20, win_w + 40, win_h + 40)
    ctx.set_source(int_grad)
    ctx.fill()

    # Mahogany interior wall paneling & warm brass wall sconce on left
    fill_poly(ctx, [(wx0, wy0), (wx0 + 0.18 * win_w, wy0), (wx0 + 0.18 * win_w, wy0 + win_h), (wx0, wy0 + win_h)], (0.26, 0.12, 0.07))
    sx_l, sy_l = wx0 + 0.11 * win_w, wy0 + 0.28 * win_h
    sconce_glow = rgrad(sx_l, sy_l, 4.0, 0.22 * win_w, (1.0, 0.88, 0.54), (1.0, 0.62, 0.22), a0=0.92, a1=0.0)
    ctx.arc(sx_l, sy_l, 0.22 * win_w, 0.0, TAU)
    ctx.set_source(sconce_glow)
    ctx.fill()
    ctx.arc(sx_l, sy_l, 0.022 * win_w, 0.0, TAU)
    ctx.set_source_rgb(1.0, 0.94, 0.74)
    ctx.fill()

    # Deep crimson-velvet Pullman seatback & heavy pleated window drapery with gold tie-backs
    fill_shape(
        ctx,
        [(wx0 + 0.68 * win_w, wy0 + win_h), (wx0 + 0.72 * win_w, wy0 + 0.34 * win_h),
         (wx0 + 0.96 * win_w, wy0 + 0.34 * win_h), (wx0 + 0.98 * win_w, wy0 + win_h)],
        (0.34, 0.10, 0.11),
    )
    # Left & right velvet Pullman curtains inside window frame
    fill_shape(
        ctx,
        [(wx0, wy0), (wx0 + 0.13 * win_w, wy0), (wx0 + 0.08 * win_w, wy0 + 0.56 * win_h),
         (wx0 + 0.12 * win_w, wy0 + win_h), (wx0, wy0 + win_h)],
        (0.38, 0.12, 0.12), grad=lgrad(wx0, wy0, wx0 + 0.13 * win_w, wy0, (0.22, 0.07, 0.08), (0.52, 0.18, 0.15)),
    )
    fill_shape(
        ctx,
        [(wx0 + win_w, wy0), (wx0 + 0.87 * win_w, wy0), (wx0 + 0.92 * win_w, wy0 + 0.56 * win_h),
         (wx0 + 0.89 * win_w, wy0 + win_h), (wx0 + win_w, wy0 + win_h)],
        (0.32, 0.09, 0.10), grad=lgrad(wx0 + 0.87 * win_w, wy0, wx0 + win_w, wy0, (0.44, 0.14, 0.13), (0.18, 0.05, 0.06)),
    )

    # 2. Clara seated inside compartment looking out toward platform (-X / viewer)
    ctx.save()
    cx_m, cy_m = w * 0.53, h * 0.50 + 3.0 * math.sin(t * 1.8)
    sc_m = 0.44 * h
    ctx.translate(cx_m, cy_m)
    ctx.scale(sc_m, sc_m)

    # Coat shoulders & terracotta scarf lit warmly from left sconce
    fill_shape(
        ctx,
        [(-0.56, 1.15), (-0.48, 0.48), (-0.18, 0.35), (0.24, 0.38), (0.48, 0.56), (0.56, 1.15)],
        (0.84, 0.68, 0.48), grad=lgrad(-0.48, 0.6, 0.48, 0.6, (0.96, 0.78, 0.54), (0.44, 0.32, 0.24)),
    )
    fill_shape(ctx, [(-0.24, 0.28), (0.20, 0.30), (0.24, 0.46), (-0.28, 0.44)], M_SCARF,
               grad=lgrad(-0.26, 0.35, 0.22, 0.35, M_SCARF_HI, M_SCARF_DK))

    # Neck & three-quarter face looking slightly left & out the window
    fill_poly(ctx, [(-0.09, 0.30), (0.09, 0.30), (0.08, 0.14), (-0.08, 0.14)], M_SKIN_SHD)
    # Dark hair & chignon behind right side of head
    ctx.arc(0.06, -0.05, 0.24, 0.0, TAU)
    ctx.set_source_rgb(*M_HAIR)
    ctx.fill()
    ctx.arc(0.24, 0.06, 0.10, 0.0, TAU)
    ctx.fill()

    face_3q = [
        (-0.18, -0.10), (-0.15, -0.24), (0.04, -0.26), (0.18, -0.14),
        (0.17, 0.08), (0.04, 0.20), (-0.11, 0.18), (-0.19, 0.04),
    ]
    fill_shape(ctx, face_3q, M_SKIN, grad=lgrad(-0.19, 0.0, 0.18, 0.0, (0.92, 0.68, 0.48), M_SKIN_SHD))

    # Swept hair part across forehead
    fill_shape(
        ctx,
        [(-0.18, -0.09), (-0.17, -0.26), (0.06, -0.29), (0.21, -0.18),
         (0.20, 0.04), (0.14, -0.08), (-0.02, -0.20), (-0.14, -0.12)],
        M_HAIR,
    )

    # Gentle eyes, eyebrows, nose bridge & soft wistful expression
    ribbon(ctx, [(-0.15, -0.085), (-0.07, -0.095)], 0.014, 0.010, M_HAIR)
    ribbon(ctx, [(0.01, -0.088), (0.10, -0.080)], 0.014, 0.010, M_HAIR)
    for ex_, ey_, rx_ in ((-0.11, -0.048, 0.026), (0.05, -0.045, 0.028)):
        fill_shape(ctx, [(ex_ - rx_, ey_), (ex_, ey_ - 0.013), (ex_ + rx_, ey_), (ex_, ey_ + 0.011)], (0.94, 0.92, 0.90))
        ctx.arc(ex_ - 0.005, ey_, 0.012, 0.0, TAU)
        ctx.set_source_rgb(0.26, 0.16, 0.11)
        ctx.fill()
        ctx.arc(ex_ - 0.009, ey_ - 0.004, 0.004, 0.0, TAU)
        ctx.set_source_rgb(1.0, 0.92, 0.72)
        ctx.fill()

    ctx.set_source_rgba(0.45, 0.26, 0.20, 0.48)
    ctx.set_line_width(0.008)
    cr_path(ctx, [(-0.04, -0.04), (-0.065, 0.04), (-0.035, 0.055)], closed=False)
    ctx.stroke()
    ribbon(ctx, [(-0.08, 0.105), (-0.03, 0.112), (0.02, 0.106)], 0.016, 0.012, (0.72, 0.38, 0.34))

    # Clara's left hand rising gently in slight side-angle against the inside of the glass!
    hy_hand = mix(0.76, 0.36, hand_to_glass)
    hx_hand = mix(-0.30, -0.35, hand_to_glass)
    ribbon(ctx, [(-0.26, 0.94), (-0.33, mix(0.86, 0.64, hand_to_glass)), (hx_hand, hy_hand + 0.09)], 0.125, 0.088, (0.88, 0.72, 0.50))
    # Graceful tapered palm + thumb + delicately arched fingers resting lightly on glass
    fill_shape(
        ctx,
        [(hx_hand - 0.042, hy_hand + 0.095), (hx_hand - 0.052, hy_hand - 0.012),
         (hx_hand + 0.036, hy_hand - 0.018), (hx_hand + 0.048, hy_hand + 0.055),
         (hx_hand + 0.032, hy_hand + 0.095)],
        (0.90, 0.66, 0.48),
    )
    # Soft thumb curve on inner right edge of palm
    ribbon(ctx, [(hx_hand + 0.034, hy_hand + 0.048), (hx_hand + 0.068, hy_hand - 0.008), (hx_hand + 0.072, hy_hand - 0.042)], 0.022, 0.013, (0.88, 0.63, 0.45))
    # Four slightly converged, naturally arched fingers
    finger_specs = (
        (-0.042, -0.036, -0.092),
        (-0.016, -0.014, -0.112),
        (0.010,  0.010, -0.106),
        (0.032,  0.030, -0.084),
    )
    for fx_b, fx_t, fy_t in finger_specs:
        ribbon(
            ctx,
            [(hx_hand + fx_b, hy_hand - 0.006),
             (hx_hand + mix(fx_b, fx_t, 0.55) - 0.004, hy_hand + fy_t * 0.52),
             (hx_hand + fx_t, hy_hand + fy_t)],
            0.021, 0.012, (0.92, 0.68, 0.50),
        )
        # Subtle warm breath/contact halo where fingertips meet glass!
        if hand_to_glass > 0.72:
            ctx.arc(hx_hand + fx_t, hy_hand + fy_t + 0.005, 0.015, 0.0, TAU)
            ctx.set_source_rgba(1.0, 0.92, 0.76, 0.34 * (hand_to_glass - 0.72) / 0.28)
            ctx.fill()

    ctx.restore()

    # 3. Translucent exterior window-glass reflection: crimson canyon horizon, mesa silhouette & faint Elias!
    ctx.save()
    ctx.rectangle(wx0, wy0, win_w, win_h)
    ctx.clip()

    sky_ref = cairo.LinearGradient(wx0, wy0, wx0, wy0 + win_h)
    sky_ref.add_color_stop_rgba(0.0, 0.22, 0.24, 0.46, 0.18)
    sky_ref.add_color_stop_rgba(0.48, 0.96, 0.48, 0.24, 0.22)
    sky_ref.add_color_stop_rgba(0.56, 0.32, 0.14, 0.12, 0.16)
    sky_ref.add_color_stop_rgba(1.0, 0.10, 0.08, 0.14, 0.12)
    ctx.rectangle(wx0, wy0, win_w, win_h)
    ctx.set_source(sky_ref)
    ctx.fill()

    # Diagonal specular sunset glass sheen bands
    sheen = cairo.LinearGradient(wx0, wy0, wx0 + win_w, wy0 + win_h * 0.8)
    sheen.add_color_stop_rgba(0.0, 1.0, 0.75, 0.45, 0.0)
    sheen.add_color_stop_rgba(0.28, 1.0, 0.78, 0.48, 0.16)
    sheen.add_color_stop_rgba(0.38, 1.0, 0.85, 0.60, 0.02)
    sheen.add_color_stop_rgba(0.72, 0.55, 0.62, 0.88, 0.10)
    sheen.add_color_stop_rgba(1.0, 0.55, 0.62, 0.88, 0.0)
    ctx.rectangle(wx0, wy0, win_w, win_h)
    ctx.set_source(sheen)
    ctx.fill()

    # Faint reflected silhouette of Elias standing on platform in lower-left corner of glass!
    ctx.save()
    ctx.translate(wx0 + 0.24 * win_w, wy0 + 0.92 * win_h)
    ctx.scale(0.32 * h, 0.32 * h)
    # Soft ghostly reflection
    fill_shape(ctx, [(-0.14, 0.0), (-0.13, -0.78), (0.0, -0.84), (0.13, -0.78), (0.14, 0.0)], (0.14, 0.13, 0.20), alpha=0.26)
    ctx.arc(0.0, -0.91, 0.06, 0.0, TAU)
    ctx.set_source_rgba(0.14, 0.13, 0.20, 0.26)
    ctx.fill()
    ctx.restore()
    ctx.restore()

    # 4. Exterior Pullman olive-green carbody mask around the arched brass-framed window!
    ctx.save()
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.rectangle(-10, -10, w + 20, h + 20)
    # Arched Pullman window cutout
    arch_h = 0.12 * win_h
    ctx.move_to(wx0, wy0 + win_h)
    ctx.line_to(wx0, wy0 + arch_h)
    ctx.curve_to(wx0, wy0 - arch_h * 0.2, wx0 + win_w, wy0 - arch_h * 0.2, wx0 + win_w, wy0 + arch_h)
    ctx.line_to(wx0 + win_w, wy0 + win_h)
    ctx.close_path()
    ext_grad = lgrad(0, 0, 0, h, (0.16, 0.20, 0.17), (0.08, 0.10, 0.09))
    ctx.set_source(ext_grad)
    ctx.fill()
    ctx.restore()

    # Polished brass window frame molding & rivets + gold Pullman pinstripe above window
    brass_g = lgrad(wx0, wy0, wx0 + win_w, wy0 + win_h, (0.94, 0.76, 0.38), (0.48, 0.34, 0.14))
    ctx.set_source(brass_g)
    ctx.set_line_width(0.016 * h)
    ctx.move_to(wx0, wy0 + win_h)
    ctx.line_to(wx0, wy0 + arch_h)
    ctx.curve_to(wx0, wy0 - arch_h * 0.2, wx0 + win_w, wy0 - arch_h * 0.2, wx0 + win_w, wy0 + arch_h)
    ctx.line_to(wx0 + win_w, wy0 + win_h)
    ctx.close_path()
    ctx.stroke()

    # Wooden windowsill ledge at bottom of window
    fill_poly(
        ctx,
        [(wx0 - 0.03 * w, wy0 + win_h), (wx0 + win_w + 0.03 * w, wy0 + win_h),
         (wx0 + win_w + 0.04 * w, wy0 + win_h + 0.035 * h), (wx0 - 0.04 * w, wy0 + win_h + 0.035 * h)],
        (0.22, 0.16, 0.12),
    )
    # Gold exterior pinstripe along top letterboard
    ctx.set_source_rgba(0.88, 0.70, 0.34, 0.78)
    ctx.set_line_width(0.005 * h)
    ctx.move_to(0, 0.055 * h)
    ctx.line_to(w, 0.055 * h)
    ctx.stroke()
