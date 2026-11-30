"""
LAST STOP AT VERMILION — articulated mechanical, architectural & railway prop rigs.

Includes:
  - Open antique brass railroad pocket watch (Shot 3 macro)
  - Cast-iron trackside signal lever & tall enameled semaphore tower (Shots 1, 2, 5, 13, 14)
  - Vintage saddle-leather suitcase (Shots 1, 2, 8)
  - Whistle-stop wooden depot, porch lamp & wind-driven anemometer (Shots 1, 2, 8, 11, 14)
  - True crank-slider locomotive driving-wheel & piston kinematics (Shots 7, 10)
  - Vintage steam locomotive, Pullman coaches & ruby-lantern caboose (Shots 7, 8, 9, 10, 11, 12)
  - Painterly backlit steam & smoke billow renderer
"""
import math
import cairo
import numpy as np
from core import (
    TAU, clamp01, sstep, mix, lgrad, rgrad,
    cr_path, fill_poly, fill_shape, ribbon,
)


def _sh(c, k):
    return (min(1.4, c[0] * k), min(1.4, c[1] * k), min(1.4, c[2] * k))


# ========================================== 1. ANTIQUE BRASS POCKET WATCH
def draw_pocket_watch(ctx, t, dusk_u=0.18, detail=1.0):
    """
    Open brass railroad pocket watch centered at (0, 0) with case radius ~0.42.
    Displays 4:59:50 + (t - 9.5) so the blued-steel second hand ticks steadily toward 5:00!
    """
    b_hi = (0.98, 0.80, 0.44)
    b_mid = (0.76, 0.56, 0.24)
    b_dk = (0.36, 0.24, 0.09)

    # Top bow ring & knurled winding crown at 12 o'clock
    ctx.save()
    ctx.set_line_width(0.032)
    ctx.set_source_rgb(*b_mid)
    ctx.arc(0.0, -0.525, 0.105, 0.0, TAU)
    ctx.stroke()
    ctx.set_line_width(0.010)
    ctx.set_source_rgba(*b_hi, 0.75)
    ctx.arc(-0.006, -0.530, 0.105, -2.5, -0.6)
    ctx.stroke()
    ctx.restore()

    # Crown neck & knurled crown disc
    fill_poly(ctx, [(-0.042, -0.445), (0.042, -0.445), (0.036, -0.395), (-0.036, -0.395)], b_dk)
    fill_shape(
        ctx,
        [(-0.072, -0.468), (0.072, -0.468), (0.080, -0.432), (-0.080, -0.432)],
        b_mid, grad=lgrad(-0.08, -0.45, 0.08, -0.45, b_hi, b_dk),
    )
    if detail > 0.5:
        ctx.set_source_rgba(*b_dk, 0.75)
        ctx.set_line_width(0.006)
        for kx in np.linspace(-0.062, 0.062, 9):
            ctx.move_to(kx, -0.466)
            ctx.line_to(kx, -0.434)
        ctx.stroke()

    # Outer stepped brass case rim
    ctx.arc(0.0, 0.0, 0.415, 0.0, TAU)
    ctx.set_source(lgrad(-0.38, -0.35, 0.38, 0.35, b_hi, b_dk))
    ctx.fill()

    ctx.arc(0.0, 0.0, 0.382, 0.0, TAU)
    ctx.set_source(lgrad(-0.32, 0.32, 0.32, -0.32, b_dk, b_hi))
    ctx.fill()

    ctx.arc(0.0, 0.0, 0.356, 0.0, TAU)
    ctx.set_source_rgb(0.24, 0.16, 0.07)
    ctx.fill()

    # Warm aged ivory porcelain enamel dial
    dial_grad = cairo.RadialGradient(-0.08, -0.08, 0.02, 0.0, 0.0, 0.355)
    dial_grad.add_color_stop_rgba(0.0, 0.99, 0.96, 0.88, 1.0)
    dial_grad.add_color_stop_rgba(0.78, 0.95, 0.89, 0.77, 1.0)
    dial_grad.add_color_stop_rgba(1.0, 0.82, 0.73, 0.58, 1.0)
    ctx.arc(0.0, 0.0, 0.346, 0.0, TAU)
    ctx.set_source(dial_grad)
    ctx.fill()

    # Railroad outer chapter ring & 60 crisp minute/hour ticks
    ink = (0.11, 0.10, 0.12)
    ctx.set_source_rgb(*ink)
    ctx.set_line_width(0.0045)
    ctx.arc(0.0, 0.0, 0.318, 0.0, TAU)
    ctx.stroke()
    ctx.arc(0.0, 0.0, 0.296, 0.0, TAU)
    ctx.stroke()

    for m in range(60):
        ang = m * (TAU / 60.0) - math.pi * 0.5
        ca, sa = math.cos(ang), math.sin(ang)
        is_hr = (m % 5 == 0)
        r0 = 0.272 if is_hr else 0.296
        r1 = 0.318
        ctx.set_line_width(0.011 if is_hr else 0.004)
        ctx.move_to(ca * r0, sa * r0)
        ctx.line_to(ca * r1, sa * r1)
        ctx.stroke()

        # Classic diamond / bar hour markers inside chapter ring
        if is_hr and detail > 0.5:
            r_m = 0.242
            if m in (0, 15, 30, 45):
                # Double baton cardinal marker
                nx, ny = -sa * 0.010, ca * 0.010
                for sgn in (-1.0, 1.0):
                    ctx.set_line_width(0.008)
                    ctx.move_to(ca * 0.222 + nx * sgn, sa * 0.222 + ny * sgn)
                    ctx.line_to(ca * 0.264 + nx * sgn, sa * 0.264 + ny * sgn)
                    ctx.stroke()
            else:
                ctx.arc(ca * r_m, sa * r_m, 0.009, 0.0, TAU)
                ctx.fill()

    # Recessed sub-dial circle & delicate crosshair filigree
    if detail > 0.45:
        ctx.set_source_rgba(0.78, 0.70, 0.56, 0.45)
        ctx.set_line_width(0.0035)
        ctx.arc(0.0, 0.0, 0.185, 0.0, TAU)
        ctx.stroke()

    # Mechanical escapement tick motion: crisp 1-Hz steps with tiny damped balance overshoot!
    elapsed = t - 9.5
    sec_whole = math.floor(elapsed)
    frac = elapsed - sec_whole
    # Step happens in first 0.09s of each second with micro-rebound
    if frac < 0.11:
        u_s = frac / 0.11
        step_pos = sec_whole - 1.0 + u_s + 0.10 * math.sin(u_s * math.pi * 2.0) * (1.0 - u_s)
    else:
        step_pos = float(sec_whole)

    total_sec = 55.0 + step_pos  # 4:59:55 -> 4:59:59 -> 5:00:00!
    min_val = 59.0 + total_sec / 60.0
    hr_val = 4.0 + min_val / 60.0

    blued = (0.10, 0.16, 0.30)
    # Hour hand (approaching 5 o'clock)
    hr_ang = (hr_val / 12.0) * TAU - math.pi * 0.5
    ctx.save()
    ctx.rotate(hr_ang)
    ribbon(ctx, [(-0.038, 0.0), (0.115, 0.0), (0.182, 0.0)], 0.022, 0.005, blued)
    ctx.arc(0.125, 0.0, 0.017, 0.0, TAU)
    ctx.set_source_rgb(*blued)
    ctx.fill()
    ctx.restore()

    # Minute hand (sweeping right onto 12 o'clock)
    mn_ang = (min_val / 60.0) * TAU - math.pi * 0.5
    ctx.save()
    ctx.rotate(mn_ang)
    ribbon(ctx, [(-0.048, 0.0), (0.185, 0.0), (0.278, 0.0)], 0.017, 0.004, blued)
    ctx.restore()

    # Sweep railway second hand with counterbalance tail
    sc_ang = (total_sec / 60.0) * TAU - math.pi * 0.5
    ctx.save()
    ctx.rotate(sc_ang)
    ctx.set_source_rgb(0.62, 0.16, 0.12)  # vermilion-crimson sweep second hand!
    ctx.set_line_width(0.0055)
    ctx.move_to(-0.075, 0.0)
    ctx.line_to(0.292, 0.0)
    ctx.stroke()
    ctx.arc(-0.052, 0.0, 0.012, 0.0, TAU)
    ctx.fill()
    ctx.restore()

    # Polished brass center arbor pin
    ctx.arc(0.0, 0.0, 0.018, 0.0, TAU)
    ctx.set_source_rgb(*b_hi)
    ctx.fill()
    ctx.arc(0.0, 0.0, 0.007, 0.0, TAU)
    ctx.set_source_rgb(*b_dk)
    ctx.fill()

    # Domed crystal sunset reflection band gliding subtly with hand breath
    ctx.save()
    ctx.arc(0.0, 0.0, 0.346, 0.0, TAU)
    ctx.clip()
    sh_x = 0.03 * math.sin(t * 0.9)
    glint = cairo.LinearGradient(-0.30 + sh_x, -0.30, 0.22 + sh_x, 0.22)
    glint.add_color_stop_rgba(0.0, 1.0, 0.85, 0.58, 0.0)
    glint.add_color_stop_rgba(0.36, 1.0, 0.86, 0.62, 0.24)
    glint.add_color_stop_rgba(0.46, 1.0, 0.95, 0.82, 0.04)
    glint.add_color_stop_rgba(0.62, 0.55, 0.65, 0.90, 0.10)
    glint.add_color_stop_rgba(1.0, 0.55, 0.65, 0.90, 0.0)
    ctx.arc(0.0, 0.0, 0.35, 0.0, TAU)
    ctx.set_source(glint)
    ctx.fill()
    ctx.restore()


# ========================================== 2. SEMAPHORE TOWER & TRACKSIDE LEVER
def draw_semaphore_tower(ctx, t, arm_u=0.0, dusk_u=0.2, mirror=1.0, detail=1.0):
    """
    Tall railroad semaphore signal mast anchored at ground (0, 0), rising to (0, -1.0).
    arm_u = 0.0 -> horizontal blade; arm_u = 1.0 -> raised +44 deg 'STOP' aspect.
    """
    ctx.save()
    ctx.scale(mirror, 1.0)
    iron_dk = (0.13, 0.13, 0.16)
    iron_hi = (0.30, 0.28, 0.31)

    # Concrete & riveted cast-iron base pedestal
    fill_poly(ctx, [(-0.055, 0.0), (0.055, 0.0), (0.044, -0.045), (-0.044, -0.045)], (0.34, 0.29, 0.26))
    fill_poly(ctx, [(-0.036, -0.045), (0.036, -0.045), (0.024, -0.135), (-0.024, -0.135)], iron_dk)

    # Tapered iron mast + finial spire
    fill_poly(
        ctx,
        [(-0.017, -0.13), (0.017, -0.13), (0.011, -0.94), (-0.011, -0.94)],
        iron_dk, grad=lgrad(-0.018, -0.5, 0.018, -0.5, iron_dk, iron_hi),
    )
    fill_poly(ctx, [(-0.022, -0.94), (0.022, -0.94), (0.0, -1.00)], iron_hi)

    # Maintenance ladder along left side of mast
    if detail > 0.35:
        ctx.set_source_rgb(*iron_dk)
        ctx.set_line_width(0.0045)
        ctx.move_to(-0.032, -0.05)
        ctx.line_to(-0.024, -0.86)
        ctx.stroke()
        ctx.set_line_width(0.0035)
        for ry in np.linspace(-0.09, -0.84, 18):
            lx = mix(-0.032, -0.024, (-ry - 0.05) / 0.81)
            ctx.move_to(lx, ry)
            ctx.line_to(-0.012, ry)
        ctx.stroke()

    # Vertical operating rod moving with arm_u
    rod_dy = arm_u * 0.025
    ctx.set_source_rgb(0.24, 0.23, 0.26)
    ctx.set_line_width(0.004)
    ctx.move_to(0.019, -0.08)
    ctx.line_to(0.016, -0.86 + rod_dy)
    ctx.stroke()

    # Signal lamp housing behind pivot at y = -0.875
    px, py = 0.0, -0.875
    fill_poly(ctx, [(-0.028, py + 0.025), (0.028, py + 0.025), (0.024, py - 0.032), (-0.024, py - 0.032)], iron_dk)

    # Pivoting semaphore blade + twin spectacle lenses!
    ctx.save()
    ctx.translate(px, py)
    # Pivot upward (+44 deg counterclockwise on right side -> -0.76 rad in Cairo +Y down!)
    ctx.rotate(-0.76 * arm_u)

    # Counterweight spectacle casting on left (-X) holding red & green glass roundels
    fill_shape(
        ctx,
        [(0.01, -0.022), (-0.068, -0.048), (-0.082, 0.018), (-0.048, 0.058), (0.01, 0.022)],
        iron_dk,
    )
    # Upper lens (Ruby-Red when horizontal STOP, arm_u=0) & lower lens (Emerald-Green when raised 45 deg, arm_u=1)
    ctx.arc(-0.048, -0.004, 0.017, 0.0, TAU)
    ctx.set_source_rgb(0.92, 0.16, 0.12)
    ctx.fill()
    ctx.arc(-0.044, 0.036, 0.017, 0.0, TAU)
    ctx.set_source_rgb(0.14, 0.82, 0.48)
    ctx.fill()

    # Iconic Vermilion-Red Enameled Semaphore Blade extending right (+X) with white band
    b_len = 0.275
    blade_pts = [(0.0, -0.018), (b_len, -0.030), (b_len, 0.030), (0.0, 0.018)]
    fill_poly(ctx, blade_pts, (0.78, 0.16, 0.11), grad=lgrad(0.0, -0.03, 0.0, 0.03, (0.92, 0.24, 0.15), (0.58, 0.10, 0.08)))
    # Crisp white railroad visibility stripe near tip
    s0, s1 = b_len * 0.66, b_len * 0.82
    fill_poly(ctx, [(s0, -0.026), (s1, -0.028), (s1, 0.028), (s0, 0.026)], (0.95, 0.92, 0.86))

    # Center iron hub & brass bolt
    ctx.arc(0.0, 0.0, 0.022, 0.0, TAU)
    ctx.set_source_rgb(*iron_hi)
    ctx.fill()
    ctx.arc(0.0, 0.0, 0.008, 0.0, TAU)
    ctx.set_source_rgb(0.82, 0.64, 0.30)
    ctx.fill()
    ctx.restore()

    # Illuminated signal lamp glow shining through the active spectacle roundel!
    lamp_col = mix(np.array([1.00, 0.22, 0.14]), np.array([0.22, 0.96, 0.56]), clamp01(arm_u))
    glow = rgrad(-0.046, py, 0.004, 0.065, lamp_col, lamp_col, a0=0.88, a1=0.0)
    ctx.arc(-0.046, py, 0.065, 0.0, TAU)
    ctx.set_source(glow)
    ctx.fill()

    ctx.restore()
    return (mirror * (-0.045), py), lamp_col


def draw_signal_lever(ctx, t, lever_u=0.0, detail=1.0):
    """
    Cast-iron trackside lever stand anchored at (0, 0), height ~0.95 units.
    lever_u = 0.0 -> leaned forward (+26 deg); lever_u = 1.0 -> hauled back (-26 deg).
    """
    iron_dk = (0.14, 0.14, 0.17)
    iron_mid = (0.27, 0.26, 0.30)
    # Heavy bolted base plate
    fill_poly(ctx, [(-0.22, 0.0), (0.22, 0.0), (0.19, -0.055), (-0.19, -0.055)], iron_dk)
    # Curved notched iron quadrant arc
    ctx.save()
    ctx.set_line_width(0.036)
    ctx.set_source_rgb(*iron_mid)
    ctx.arc(0.0, -0.08, 0.34, -math.pi * 0.76, -math.pi * 0.24)
    ctx.stroke()
    ctx.set_line_width(0.012)
    ctx.set_source_rgb(*iron_dk)
    ctx.arc(0.0, -0.08, 0.358, -math.pi * 0.76, -math.pi * 0.24)
    ctx.stroke()
    # Side A-frame struts
    ribbon(ctx, [(-0.15, -0.04), (-0.23, -0.32)], 0.032, 0.024, iron_dk)
    ribbon(ctx, [(0.15, -0.04), (0.23, -0.32)], 0.032, 0.024, iron_dk)
    ctx.restore()

    # Pivoting steel lever arm
    ang = mix(0.44, -0.44, lever_u)
    ctx.save()
    ctx.translate(0.0, -0.08)
    ctx.rotate(ang)
    # Lower steel bar
    ribbon(ctx, [(0.0, 0.04), (0.0, -0.64)], 0.040, 0.026, iron_mid)
    # Vermilion painted upper grip & brass squeeze latch
    ribbon(ctx, [(0.0, -0.62), (0.0, -0.86)], 0.032, 0.028, (0.76, 0.18, 0.12))
    ribbon(ctx, [(0.028, -0.58), (0.034, -0.80)], 0.010, 0.008, (0.86, 0.68, 0.32))
    ctx.arc(0.0, -0.87, 0.022, 0.0, TAU)
    ctx.set_source_rgb(0.88, 0.70, 0.34)
    ctx.fill()
    ctx.restore()

    # Pivot hub & taut steel wire running right toward semaphore tower
    ctx.arc(0.0, -0.08, 0.038, 0.0, TAU)
    ctx.set_source_rgb(*iron_mid)
    ctx.fill()
    hand_x = 0.0 + math.sin(ang) * 0.82
    hand_y = -0.08 - math.cos(ang) * 0.82
    return (hand_x, hand_y)


# ========================================== 3. SADDLE-LEATHER SUITCASE
def draw_suitcase(ctx, detail=1.0):
    """Vintage cognac leather suitcase resting on (0, 0), width ~0.56, height ~0.38."""
    l_mid = (0.44, 0.24, 0.12)
    l_hi = (0.62, 0.36, 0.18)
    l_dk = (0.24, 0.12, 0.06)
    strap = (0.20, 0.10, 0.05)
    brass = (0.88, 0.70, 0.34)

    # Rounded rectangular case body
    fill_shape(
        ctx,
        [(-0.27, -0.01), (-0.28, -0.34), (0.28, -0.34), (0.27, -0.01)],
        l_mid, grad=lgrad(-0.28, -0.35, 0.28, 0.0, l_hi, l_dk),
    )
    # Darker stitched leather corner caps
    for sx in (-1.0, 1.0):
        fill_poly(ctx, [(sx * 0.28, -0.34), (sx * 0.21, -0.34), (sx * 0.28, -0.26)], l_dk)
        fill_poly(ctx, [(sx * 0.27, -0.01), (sx * 0.20, -0.01), (sx * 0.27, -0.09)], l_dk)

    # Twin vertical leather straps & brass buckles
    for bx in (-0.145, 0.145):
        fill_poly(ctx, [(bx - 0.020, -0.345), (bx + 0.020, -0.345), (bx + 0.020, -0.008), (bx - 0.020, -0.008)], strap)
        if detail > 0.4:
            fill_poly(ctx, [(bx - 0.026, -0.23), (bx + 0.026, -0.23), (bx + 0.026, -0.19), (bx - 0.026, -0.19)], brass)

    # Arched top carry handle
    ctx.set_source_rgb(*l_dk)
    ctx.set_line_width(0.024)
    cr_path(ctx, [(-0.075, -0.34), (-0.055, -0.405), (0.055, -0.405), (0.075, -0.34)], closed=False)
    ctx.stroke()


# ========================================== 4. WHISTLE-STOP WOODEN DEPOT
def draw_depot_structure(ctx, t, gust, dusk_u=0.25, detail=1.0):
    """
    Weathered wooden whistle-stop shelter & depot anchored at platform deck (0, 0),
    height ~1.0 unit (representing ~3.4 m). Includes warm interior sash window,
    gooseneck porch lamp, wooden bench, and wind-spinning rooftop cup anemometer!
    """
    w_mid = (0.36, 0.22, 0.14)
    w_hi = (0.52, 0.32, 0.19)
    w_dk = (0.18, 0.11, 0.07)
    roof_c = (0.30, 0.17, 0.14)
    roof_hi = (0.54, 0.28, 0.19)

    # Main depot cabin wall
    fill_poly(
        ctx,
        [(-0.62, 0.0), (0.18, 0.0), (0.18, -0.74), (-0.62, -0.74)],
        w_mid, grad=lgrad(-0.62, -0.74, 0.18, 0.0, w_dk, w_hi),
    )
    # Vertical board-and-batten grooves
    if detail > 0.35:
        ctx.set_source_rgba(0.09, 0.05, 0.04, 0.55)
        ctx.set_line_width(0.004)
        for bx in np.linspace(-0.58, 0.14, 17):
            ctx.move_to(bx, 0.0)
            ctx.line_to(bx, -0.74)
        ctx.stroke()

    # Overhanging trackside canopy supported by timber post & knee braces
    # Front timber post at x = +0.52
    fill_poly(ctx, [(0.495, 0.0), (0.540, 0.0), (0.540, -0.68), (0.495, -0.68)], w_dk)
    ribbon(ctx, [(0.18, -0.54), (0.34, -0.68)], 0.028, 0.024, w_dk)
    ribbon(ctx, [(0.50, -0.54), (0.38, -0.68)], 0.024, 0.020, w_dk)

    # Sloping corrugated tin gable & porch roof
    fill_poly(
        ctx,
        [(-0.70, -0.70), (-0.22, -0.94), (0.64, -0.65), (-0.68, -0.68)],
        roof_c, grad=lgrad(-0.22, -0.94, 0.64, -0.65, roof_hi, roof_c),
    )
    # Sun-bleached station nameboard under eaves
    fill_poly(ctx, [(0.20, -0.66), (0.50, -0.66), (0.50, -0.60), (0.20, -0.60)], (0.82, 0.74, 0.58))
    fill_poly(ctx, [(0.22, -0.642), (0.48, -0.642), (0.48, -0.620), (0.22, -0.620)], (0.28, 0.16, 0.12))

    # Warm glowing 6-pane ticket-office window (brightens as twilight deepens!)
    win_warm = 0.45 + 0.55 * dusk_u
    win_c = mix(np.array([0.58, 0.44, 0.28]), np.array([1.00, 0.72, 0.30]), win_warm)
    fill_poly(ctx, [(-0.28, -0.52), (-0.02, -0.52), (-0.02, -0.24), (-0.28, -0.24)], tuple(win_c))
    # Window frame & mullions
    ctx.set_source_rgb(*w_dk)
    ctx.set_line_width(0.012)
    ctx.rectangle(-0.28, -0.52, 0.26, 0.28)
    ctx.stroke()
    ctx.set_line_width(0.007)
    ctx.move_to(-0.15, -0.52)
    ctx.line_to(-0.15, -0.24)
    ctx.move_to(-0.28, -0.38)
    ctx.line_to(-0.02, -0.38)
    ctx.stroke()

    # Wooden waiting bench against wall
    fill_poly(ctx, [(-0.34, -0.13), (0.12, -0.13), (0.14, -0.10), (-0.32, -0.10)], w_hi)
    for lx in (-0.28, 0.08):
        fill_poly(ctx, [(lx - 0.015, -0.10), (lx + 0.015, -0.10), (lx + 0.015, 0.0), (lx - 0.015, 0.0)], w_dk)

    # Gooseneck brass porch lamp at (+0.44, -0.58)
    lx, ly = 0.44, -0.56
    ctx.set_source_rgb(0.16, 0.14, 0.14)
    ctx.set_line_width(0.009)
    cr_path(ctx, [(0.50, -0.61), (0.46, -0.63), (lx, ly - 0.02)], closed=False)
    ctx.stroke()
    fill_shape(ctx, [(lx - 0.042, ly - 0.01), (lx, ly - 0.032), (lx + 0.042, ly - 0.01)], (0.22, 0.20, 0.18))
    bulb_a = 0.35 + 0.65 * dusk_u
    ctx.arc(lx, ly + 0.004, 0.016, 0.0, TAU)
    ctx.set_source_rgba(1.0, 0.84, 0.48, bulb_a)
    ctx.fill()

    # Rooftop iron weathervane & spinning 3-cup anemometer driven by wind_gust(t)!
    vx, vy = -0.22, -0.94
    ctx.set_source_rgb(0.15, 0.14, 0.16)
    ctx.set_line_width(0.007)
    ctx.move_to(vx, vy)
    ctx.line_to(vx, vy - 0.13)
    ctx.stroke()
    spin = t * (4.5 + 5.5 * gust)
    for k in range(3):
        a = spin + k * (TAU / 3.0)
        cx_ = vx + math.cos(a) * 0.048
        cy_ = vy - 0.118 + math.sin(a) * 0.011
        ctx.move_to(vx, vy - 0.118)
        ctx.line_to(cx_, cy_)
        ctx.stroke()
        ctx.arc(cx_, cy_, 0.010, 0.0, TAU)
        ctx.fill()

    return (lx, ly + 0.004)


# ========================================== 5. TRUE LOCOMOTIVE WHEEL KINEMATICS
def draw_spoked_driver(ctx, cx, cy, R, theta, detail=1.0):
    """Single spoked steam-locomotive driving wheel at (cx, cy) with radius R."""
    tire_col = (0.58, 0.56, 0.60)
    wheel_red = (0.52, 0.14, 0.11)
    iron_dk = (0.14, 0.13, 0.15)

    # Steel outer tire & dark inner rim
    ctx.arc(cx, cy, R, 0.0, TAU)
    ctx.set_source_rgb(*tire_col)
    ctx.fill()
    ctx.arc(cx, cy, R * 0.91, 0.0, TAU)
    ctx.set_source_rgb(*iron_dk)
    ctx.fill()
    ctx.arc(cx, cy, R * 0.84, 0.0, TAU)
    ctx.set_source_rgb(0.07, 0.07, 0.09)
    ctx.fill()

    # 14 radial vermilion-iron spokes rotating by theta
    if detail > 0.3:
        ctx.save()
        ctx.translate(cx, cy)
        ctx.rotate(theta)
        ctx.set_source_rgb(*wheel_red)
        ctx.set_line_width(R * 0.068)
        for k in range(14):
            a = k * (TAU / 14.0)
            ctx.move_to(math.cos(a) * R * 0.22, math.sin(a) * R * 0.22)
            ctx.line_to(math.cos(a) * R * 0.84, math.sin(a) * R * 0.84)
        ctx.stroke()

        # Crescent counterweight opposite the crankpin (at pi + 0.0)
        ctx.arc(0.0, 0.0, R * 0.82, math.pi - 0.68, math.pi + 0.68)
        ctx.arc_negative(0.0, 0.0, R * 0.44, math.pi + 0.52, math.pi - 0.52)
        ctx.close_path()
        ctx.set_source_rgb(*wheel_red)
        ctx.fill()
        ctx.restore()

    # Heavy cast-iron axle hub & crank boss
    pin_r = R * 0.42
    px = cx + math.cos(theta) * pin_r
    py = cy + math.sin(theta) * pin_r
    ribbon(ctx, [(cx, cy), (px, py)], R * 0.34, R * 0.24, wheel_red)
    ctx.arc(cx, cy, R * 0.18, 0.0, TAU)
    ctx.set_source_rgb(0.42, 0.40, 0.44)
    ctx.fill()
    return (px, py)


def draw_driving_gear(ctx, w1_xy, w2_xy, R, theta, facing=1.0, detail=1.0):
    """
    Coupled pair of spoked driving wheels + coupling rod + exact crank-slider main rod,
    crosshead, piston rod, and horizontal steam cylinder!
    `facing = +1.0` means locomotive faces right (+X).
    """
    ctx.save()
    if facing < 0:
        ctx.scale(-1.0, 1.0)
        w1_xy = (-w1_xy[0], w1_xy[1])
        w2_xy = (-w2_xy[0], w2_xy[1])

    p1 = draw_spoked_driver(ctx, w1_xy[0], w1_xy[1], R, theta, detail=detail)
    p2 = draw_spoked_driver(ctx, w2_xy[0], w2_xy[1], R, theta, detail=detail)

    steel_hi = (0.76, 0.72, 0.68)
    steel_dk = (0.34, 0.32, 0.35)

    # Horizontal coupling rod joining rear driver p1 and front driver p2
    ribbon(ctx, [p1, p2], R * 0.13, R * 0.13, steel_dk)
    ribbon(ctx, [p1, p2], R * 0.06, R * 0.06, steel_hi)

    # Exact crank-slider geometry from rear/main driver p2 forward to cylinder!
    # Cylinder centerline sits at y_cyl = w2_xy[1] - R * 0.08, x_cyl_center = w2_xy[0] + R * 2.95
    y_cyl = w2_xy[1] - R * 0.06
    L_rod = R * 2.25
    dy = p2[1] - y_cyl
    dx_rod = math.sqrt(max(0.01, L_rod * L_rod - dy * dy))
    xh_x = p2[0] + dx_rod
    xh_y = y_cyl

    # Guide slide bars & steam cylinder housing ahead of front driver
    cyl_x0 = w2_xy[0] + R * 2.55
    cyl_x1 = w2_xy[0] + R * 3.55
    # Slide bars
    ctx.set_source_rgb(*steel_dk)
    ctx.set_line_width(R * 0.055)
    for sgn in (-1.0, 1.0):
        ctx.move_to(w2_xy[0] + R * 1.45, y_cyl + sgn * R * 0.16)
        ctx.line_to(cyl_x0, y_cyl + sgn * R * 0.16)
    ctx.stroke()

    # Piston rod entering cylinder gland
    ctx.set_source_rgb(*steel_hi)
    ctx.set_line_width(R * 0.075)
    ctx.move_to(xh_x, xh_y)
    ctx.line_to(cyl_x0 + R * 0.1, y_cyl)
    ctx.stroke()

    # Main fluted steel connecting rod (p2 -> crosshead)
    ribbon(ctx, [p2, (xh_x, xh_y)], R * 0.16, R * 0.11, steel_dk)
    ribbon(ctx, [p2, (xh_x, xh_y)], R * 0.075, R * 0.05, steel_hi)

    # Crosshead block & brass crankpin bearings
    fill_poly(
        ctx,
        [(xh_x - R * 0.14, xh_y - R * 0.15), (xh_x + R * 0.14, xh_y - R * 0.15),
         (xh_x + R * 0.14, xh_y + R * 0.15), (xh_x - R * 0.14, xh_y + R * 0.15)],
        (0.24, 0.23, 0.26),
    )
    for px, py in (p1, p2):
        ctx.arc(px, py, R * 0.095, 0.0, TAU)
        ctx.set_source_rgb(0.86, 0.68, 0.34)
        ctx.fill()

    # Cast-iron horizontal steam cylinder with brass end-caps
    fill_shape(
        ctx,
        [(cyl_x0, y_cyl - R * 0.34), (cyl_x1, y_cyl - R * 0.34),
         (cyl_x1, y_cyl + R * 0.34), (cyl_x0, y_cyl + R * 0.34)],
        (0.14, 0.14, 0.17),
        grad=lgrad(cyl_x0, y_cyl - R * 0.34, cyl_x0, y_cyl + R * 0.34, (0.28, 0.27, 0.31), (0.09, 0.09, 0.11)),
    )
    for bx in (cyl_x0 + R * 0.04, cyl_x1 - R * 0.04):
        ctx.set_source_rgb(0.78, 0.58, 0.26)
        ctx.set_line_width(R * 0.045)
        ctx.move_to(bx, y_cyl - R * 0.32)
        ctx.line_to(bx, y_cyl + R * 0.32)
        ctx.stroke()

    ctx.restore()


# ========================================== 6. FULL VINTAGE STEAM LOCOMOTIVE & CARS
def draw_locomotive_side(
    ctx,
    t,
    wheel_theta,
    dusk_u=0.45,
    brake_sparks=0.0,
    facing=1.0,
    detail=1.0,
):
    """
    Full vintage 4-4-0 / 2-6-0 American Steam Locomotive + Coal Tender!
    Coordinate space: railhead y = 0.0, cowcatcher tip at x = +1.0 (when facing=+1),
    rear of tender at x = -1.35, boiler top around y = -0.72, stack top at y = -1.04.
    Returns (stack_xy, cylinder_xy, headlamp_xy) in local space!
    """
    ctx.save()
    ctx.scale(facing, 1.0)

    iron_body = (0.12, 0.12, 0.15)
    iron_hi = (0.28, 0.27, 0.32)
    iron_dk = (0.06, 0.06, 0.08)
    cab_red = (0.44, 0.12, 0.10)
    brass = (0.88, 0.68, 0.30)

    # --- 1. Underframe, firebox glow & coal tender (-1.34 .. -0.52) ---
    fill_poly(ctx, [(-1.32, -0.22), (0.78, -0.22), (0.78, -0.15), (-1.32, -0.15)], iron_dk)
    # Tender body
    fill_poly(
        ctx,
        [(-1.34, -0.56), (-0.58, -0.56), (-0.58, -0.21), (-1.34, -0.21)],
        iron_body, grad=lgrad(-0.95, -0.56, -0.95, -0.21, iron_hi, iron_dk),
    )
    # Mound of dark anthracite coal in tender
    fill_shape(ctx, [(-1.30, -0.56), (-1.12, -0.64), (-0.82, -0.65), (-0.62, -0.56)], (0.08, 0.08, 0.10))
    # Gold pinstripe on tender
    ctx.set_source_rgba(*brass, 0.80)
    ctx.set_line_width(0.010)
    ctx.rectangle(-1.30, -0.52, 0.68, 0.27)
    ctx.stroke()

    # Tender 4-wheel bogie trucks
    for tx in (-1.18, -0.98, -0.82, -0.64):
        ctx.arc(tx, -0.105, 0.105, 0.0, TAU)
        ctx.set_source_rgb(0.24, 0.23, 0.26)
        ctx.fill()
        ctx.arc(tx, -0.105, 0.075, 0.0, TAU)
        ctx.set_source_rgb(*iron_dk)
        ctx.fill()

    # --- 2. Engineer's Cab (-0.55 .. -0.14) with warm firebox/oil glow ---
    fill_poly(
        ctx,
        [(-0.55, -0.78), (-0.14, -0.78), (-0.14, -0.22), (-0.55, -0.22)],
        iron_body, grad=lgrad(-0.55, -0.78, -0.14, -0.22, iron_hi, iron_dk),
    )
    # Arched cab roof overhang in oxide red
    fill_shape(ctx, [(-0.62, -0.77), (-0.34, -0.82), (-0.10, -0.77), (-0.62, -0.75)], cab_red)
    # Glowing arched cab windows
    for wx0 in (-0.47, -0.29):
        fill_shape(
            ctx,
            [(wx0, -0.52), (wx0, -0.70), (wx0 + 0.12, -0.70), (wx0 + 0.12, -0.52)],
            (0.98, 0.62, 0.22), alpha=0.72 + 0.22 * dusk_u,
        )

    # --- 3. Cylindrical Boiler, Smokebox, Brass Bands, Domes & Tapered Stack ---
    fill_poly(
        ctx,
        [(-0.15, -0.69), (0.72, -0.69), (0.72, -0.34), (-0.15, -0.34)],
        iron_body, grad=lgrad(0.2, -0.70, 0.2, -0.34, iron_hi, iron_dk),
    )
    # Graphite smokebox front (0.52 .. 0.75)
    fill_shape(
        ctx,
        [(0.52, -0.695), (0.74, -0.695), (0.77, -0.52), (0.74, -0.34), (0.52, -0.34)],
        (0.20, 0.20, 0.23), grad=lgrad(0.6, -0.70, 0.6, -0.34, (0.36, 0.35, 0.39), iron_dk),
    )
    # Polished brass boiler bands
    ctx.set_source_rgb(*brass)
    ctx.set_line_width(0.011)
    for bx in (-0.02, 0.18, 0.36, 0.52):
        ctx.move_to(bx, -0.69)
        ctx.line_to(bx, -0.34)
    ctx.stroke()

    # Steam dome (brass) & sand dome (iron) + brass steam whistle!
    fill_shape(ctx, [(0.02, -0.68), (0.04, -0.83), (0.15, -0.83), (0.17, -0.68)], brass,
               grad=lgrad(0.02, -0.76, 0.17, -0.76, (1.0, 0.84, 0.45), (0.55, 0.38, 0.14)))
    fill_shape(ctx, [(0.29, -0.68), (0.31, -0.81), (0.42, -0.81), (0.44, -0.68)], iron_hi)
    # Brass whistle behind steam dome
    fill_poly(ctx, [(-0.04, -0.69), (-0.02, -0.69), (-0.02, -0.79), (-0.04, -0.79)], (0.98, 0.80, 0.40))

    # Tall classic flared diamond/capped smokestack at x = 0.62
    fill_shape(
        ctx,
        [(0.575, -0.69), (0.555, -0.99), (0.535, -1.04), (0.705, -1.04), (0.685, -0.99), (0.665, -0.69)],
        iron_body, grad=lgrad(0.55, -0.88, 0.69, -0.88, iron_hi, iron_dk),
    )

    # Box headlamp ahead of stack at (0.79, -0.66)
    fill_poly(ctx, [(0.73, -0.73), (0.83, -0.73), (0.83, -0.60), (0.73, -0.60)], iron_body)
    ctx.arc(0.835, -0.665, 0.052, -math.pi * 0.5, math.pi * 0.5)
    ctx.set_source_rgb(1.0, 0.94, 0.76)
    ctx.fill()

    # Vermilion running board & brass handrail
    ribbon(ctx, [(-0.14, -0.37), (0.74, -0.37)], 0.020, 0.020, cab_red)
    ctx.set_source_rgb(*brass)
    ctx.set_line_width(0.007)
    ctx.move_to(-0.12, -0.58)
    ctx.line_to(0.68, -0.58)
    ctx.stroke()

    # --- 4. Coupled Spoked Driving Wheels + Exact Crank-Slider Piston Rod + Pilot Truck ---
    R_drv = 0.215
    draw_driving_gear(ctx, (-0.24, -R_drv), (0.24, -R_drv), R_drv, wheel_theta, facing=1.0, detail=detail)

    # Front 2-wheel pilot truck & slatted iron cowcatcher (0.68 .. 1.00)
    for px in (0.62, 0.82):
        ctx.arc(px, -0.095, 0.095, 0.0, TAU)
        ctx.set_source_rgb(0.28, 0.27, 0.30)
        ctx.fill()
        ctx.arc(px, -0.095, 0.062, 0.0, TAU)
        ctx.set_source_rgb(*iron_dk)
        ctx.fill()

    # Slatted cowcatcher wedge
    fill_poly(ctx, [(0.78, -0.20), (1.02, -0.02), (0.78, -0.02)], cab_red)
    if detail > 0.35:
        ctx.set_source_rgb(*iron_dk)
        ctx.set_line_width(0.008)
        for u in np.linspace(0.15, 0.85, 6):
            ctx.move_to(0.79, -0.19)
            ctx.line_to(mix(0.80, 1.00, u), -0.022)
        ctx.stroke()

    # --- 5. Glowing orange-gold brake-shoe sparks along railhead when decelerating! ---
    if brake_sparks > 0.02:
        rng = np.random.RandomState(int(t * 24.0) + 71)
        for wx in (-0.24, 0.24, -0.98):
            n_sp = int(10 * brake_sparks)
            for _ in range(n_sp):
                ang = rng.uniform(2.55, 3.12)
                ln = rng.uniform(0.05, 0.24) * brake_sparks
                sx0, sy0 = wx - 0.04, -0.015
                sx1 = sx0 + math.cos(ang) * ln
                sy1 = min(-0.002, sy0 - abs(math.sin(ang)) * ln * 0.45)
                ctx.set_source_rgba(1.0, 0.72 + 0.25 * rng.rand(), 0.26, 0.85 * brake_sparks)
                ctx.set_line_width(0.007)
                ctx.move_to(sx0, sy0)
                ctx.line_to(sx1, sy1)
                ctx.stroke()

    ctx.restore()
    return (facing * 0.62, -1.04), (facing * 0.84, -0.22), (facing * 0.84, -0.665)


def draw_pullman_coach_side(ctx, t, dusk_u=0.5, detail=1.0):
    """
    Vintage Pullman passenger coach side elevation: railhead y = 0, x in [-1.15, +1.15], roof y = -0.82.
    """
    body_dk = (0.11, 0.14, 0.12)     # Deep Pullman forest-olive
    body_hi = (0.20, 0.25, 0.20)
    roof_c = (0.14, 0.12, 0.13)
    brass = (0.86, 0.68, 0.32)

    # Bogie trucks
    for tx in (-0.88, -0.68, 0.68, 0.88):
        ctx.arc(tx, -0.095, 0.095, 0.0, TAU)
        ctx.set_source_rgb(0.22, 0.22, 0.25)
        ctx.fill()
    fill_poly(ctx, [(-0.95, -0.14), (-0.61, -0.14), (-0.61, -0.09), (-0.95, -0.09)], (0.08, 0.08, 0.10))
    fill_poly(ctx, [(0.61, -0.14), (0.95, -0.14), (0.95, -0.09), (0.61, -0.09)], (0.08, 0.08, 0.10))

    # Coach body & clerestory roof (using crisp polygon so long roof span never overshoots!)
    fill_poly(
        ctx,
        [(-1.12, -0.70), (1.12, -0.70), (1.12, -0.19), (-1.12, -0.19)],
        body_dk, grad=lgrad(0.0, -0.70, 0.0, -0.19, body_hi, body_dk),
    )
    fill_poly(ctx, [(-1.14, -0.70), (-1.06, -0.77), (1.06, -0.77), (1.14, -0.70)], roof_c)
    fill_poly(ctx, [(-0.92, -0.82), (0.92, -0.82), (0.96, -0.76), (-0.96, -0.76)], (0.18, 0.15, 0.16))

    # Gold letterboard & belt rail
    ctx.set_source_rgba(*brass, 0.82)
    ctx.set_line_width(0.008)
    ctx.move_to(-1.10, -0.65)
    ctx.line_to(1.10, -0.65)
    ctx.move_to(-1.10, -0.37)
    ctx.line_to(1.10, -0.37)
    ctx.stroke()

    # End vestibule doors & boarding steps at x = -1.04 and +1.04
    for sgn in (-1.0, 1.0):
        vx0 = sgn * 0.94
        vx1 = sgn * 1.10
        fill_poly(ctx, [(vx0, -0.64), (vx1, -0.64), (vx1, -0.19), (vx0, -0.19)], (0.07, 0.09, 0.08))
        # Iron boarding steps descending below vestibule
        fill_poly(ctx, [(vx0, -0.19), (vx1, -0.19), (vx1, -0.08), (vx0, -0.08)], (0.12, 0.12, 0.14))
        ctx.set_source_rgb(*brass)
        ctx.set_line_width(0.009)
        ctx.move_to(vx0, -0.54)
        ctx.line_to(vx0, -0.12)
        ctx.stroke()

    # 7 Illuminated arched Pullman passenger windows!
    win_int = 0.55 + 0.45 * dusk_u
    for wx in np.linspace(-0.76, 0.76, 7):
        w_grad = lgrad(wx, -0.60, wx, -0.40, (1.0, 0.84, 0.44), (0.94, 0.56, 0.20), a0=win_int, a1=win_int * 0.92)
        fill_shape(
            ctx,
            [(wx - 0.082, -0.40), (wx - 0.082, -0.57), (wx, -0.60), (wx + 0.082, -0.57), (wx + 0.082, -0.40)],
            (1.0, 0.75, 0.35), grad=w_grad,
        )
        ctx.set_source_rgb(*brass)
        ctx.set_line_width(0.007)
        cr_path(
            ctx,
            [(wx - 0.082, -0.40), (wx - 0.082, -0.57), (wx, -0.60), (wx + 0.082, -0.57), (wx + 0.082, -0.40)],
            closed=True,
        )
        ctx.stroke()


def draw_caboose_rear(ctx, t, dusk_u=0.75):
    """
    Symmetrical rear elevation of the departing caboose (Shot 12),
    anchored between rails at (0, 0), height = 1.0 unit (~3.9 m).
    Returns twin ruby tail-lantern local coords [(-0.34, -0.46), (+0.34, -0.46)].
    """
    body_dk = (0.16, 0.08, 0.09)
    body_hi = (0.28, 0.12, 0.13)
    iron = (0.08, 0.08, 0.11)

    # Rear truck wheels on rails (±0.185)
    for rx in (-0.185, 0.185):
        fill_poly(ctx, [(rx - 0.024, 0.0), (rx + 0.024, 0.0), (rx + 0.024, -0.17), (rx - 0.024, -0.17)], iron)
    fill_poly(ctx, [(-0.28, -0.19), (0.28, -0.19), (0.28, -0.12), (-0.28, -0.12)], iron)

    # Caboose carbody & raised lookout cupola
    fill_poly(
        ctx,
        [(-0.34, -0.78), (0.34, -0.78), (0.34, -0.19), (-0.34, -0.19)],
        body_dk, grad=lgrad(-0.34, -0.78, 0.34, -0.19, body_hi, body_dk),
    )
    fill_shape(ctx, [(-0.37, -0.78), (0.0, -0.83), (0.37, -0.78)], iron)
    # Cupola
    fill_poly(ctx, [(-0.21, -0.96), (0.21, -0.96), (0.21, -0.80), (-0.21, -0.80)], body_dk)
    fill_shape(ctx, [(-0.24, -0.96), (0.0, -1.00), (0.24, -0.96)], iron)

    # Warm amber rear door glass & cupola lookout slits
    for wx0, wy0, ww, wh in [(-0.055, -0.64, 0.11, 0.20), (-0.14, -0.92, 0.10, 0.06), (0.04, -0.92, 0.10, 0.06)]:
        ctx.rectangle(wx0, wy0, ww, wh)
        ctx.set_source_rgba(0.98, 0.64, 0.24, 0.78)
        ctx.fill()

    # Rear iron platform railing & brake wheel
    ctx.set_source_rgb(*iron)
    ctx.set_line_width(0.012)
    ctx.rectangle(-0.32, -0.44, 0.64, 0.25)
    ctx.stroke()
    for sx in np.linspace(-0.24, 0.24, 5):
        ctx.move_to(sx, -0.44)
        ctx.line_to(sx, -0.19)
    ctx.stroke()
    ctx.arc(0.18, -0.50, 0.048, 0.0, TAU)
    ctx.stroke()

    # Twin ruby-red bullseye marker tail-lanterns mounted on rear corners!
    ruby_pts = [(-0.355, -0.66), (0.355, -0.66)]
    for lx, ly in ruby_pts:
        fill_poly(ctx, [(lx - 0.026, ly - 0.032), (lx + 0.026, ly - 0.032),
                        (lx + 0.026, ly + 0.032), (lx - 0.026, ly + 0.032)], iron)
        ctx.arc(lx, ly, 0.020, 0.0, TAU)
        ctx.set_source_rgb(1.0, 0.14, 0.12)
        ctx.fill()
        ctx.arc(lx, ly, 0.009, 0.0, TAU)
        ctx.set_source_rgb(1.0, 0.72, 0.58)
        ctx.fill()

    return ruby_pts


# ========================================== 7. PAINTERLY BACKLIT STEAM BILLOWS
def draw_steam_plume(ctx, origin_xy, drift_vec, age_span, t, n_puffs=18, base_r=14.0, dusk_u=0.45, alpha_scale=1.0, seed=5):
    """
    Renders a volumetric multi-layered steam/smoke plume in screen pixels:
    dark violet-slate underside + warm sunset-amber sunlit upper crown!
    """
    ox, oy = origin_xy
    vx, vy = drift_vec
    rng = np.random.RandomState(seed)

    # Lit top color & shadow belly color evolve with dusk_u
    top_c = mix(np.array([1.00, 0.86, 0.68]), np.array([0.92, 0.54, 0.38]), clamp01(dusk_u * 1.4))
    shd_c = mix(np.array([0.44, 0.40, 0.50]), np.array([0.24, 0.22, 0.34]), dusk_u)

    for i in range(n_puffs):
        phase = (t * 1.35 + i / float(n_puffs) * age_span) % age_span
        u = phase / age_span  # 0 (fresh nozzle) -> 1 (dissipated)
        fade = sstep(0.0, 0.10, u) * (1.0 - sstep(0.55, 1.0, u)) * alpha_scale
        if fade <= 0.01:
            continue

        jit_x = (rng.rand() - 0.5) * base_r * 1.8 * (u ** 0.7)
        jit_y = (rng.rand() - 0.5) * base_r * 1.2 * (u ** 0.7)
        px = ox + vx * phase + jit_x + math.sin(t * 2.1 + i * 1.7) * base_r * 0.35 * u
        py = oy + vy * phase - (u ** 1.25) * base_r * 2.4 + jit_y
        rad = base_r * (0.55 + 2.85 * (u ** 0.72))

        # Shadow underside puff
        g_shd = rgrad(px, py + rad * 0.16, rad * 0.08, rad, shd_c, shd_c, a0=0.48 * fade, a1=0.0)
        ctx.arc(px, py + rad * 0.16, rad, 0.0, TAU)
        ctx.set_source(g_shd)
        ctx.fill()

        # Sunlit golden-ivory upper crown puff
        g_lit = rgrad(px - rad * 0.14, py - rad * 0.18, rad * 0.05, rad * 0.92, top_c, shd_c, a0=0.62 * fade, a1=0.0)
        ctx.arc(px - rad * 0.10, py - rad * 0.14, rad * 0.92, 0.0, TAU)
        ctx.set_source(g_lit)
        ctx.fill()
