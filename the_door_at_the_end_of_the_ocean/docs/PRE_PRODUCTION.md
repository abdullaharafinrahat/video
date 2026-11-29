# THE DOOR AT THE END OF THE OCEAN — Pre-Production Director's Package

**Format:** 60.0s (1440 frames @ 24 FPS) · 1920×1080 (16:9) · 100% Procedural Python  
**Deliverable:** `THE_DOOR_AT_THE_END_OF_THE_OCEAN.mp4` (H.264 High Profile + 192 kbps AAC Stereo)

---

## 1. Character Design Sheets

### Character A — The Man (Protagonist, Age ~28)
- **Proportions:** 1.76 m tall, slender, observant posture (7.5 heads tall).
- **Hair:** Slightly windswept dark espresso-charcoal hair (`#181518`) with layered locks and a signature parted forelock that reacts to the ocean breeze.
- **Outerwear:** Long charcoal-grey wool overcoat (`#2B2D34` base, `#3D404A` lit edge, `#1A1B20` shadow fold) reaching mid-calf, with structured lapels, subtle seam lines, and an articulated multi-segment lower hem that billows in the wind.
- **Clothing & Footwear:** Muted warm-brown trousers (`#3E3229`), dark leather shoes (`#181412`) submerged in ankle-deep water (`y = 0.055 m`), darkened at the waterline.
- **Prop:** Holds a small, slightly weathered white folded paper boat (`0.14 m` long) in his left hand throughout Shots 01–07, releasing it onto the water in Shot 08.

### Character B — The Child (Younger Self, Age ~8)
- **Proportions:** 1.28 m standing height (seated at a `0.54 m` wooden chair beside a `0.72 m` table); softer, rounder facial contour but unmistakable visual continuity with The Man.
- **Shared Identity Markers:** Identical dark hair color and parted forelock silhouette; matching warm ivory-ochre skin tone; rolled-up warm cream shirt sleeves (`#D8CBB8`) under a charcoal-slate waistcoat/cardigan (`#32353D`) that visually echoes the older man's charcoal coat; muted brown trousers (`#4A3B2F`).
- **Action:** Seated at the wooden table folding a crisp white paper boat, looking up in quiet recognition, placing the boat on the table, and meeting the older man's gaze.

---

## 2. Character Rig Architecture (`figures.py`)
- **3D Forward-Kinematics (FK) Articulated Skeleton:**
  - Root (`pelvis`) in 3D world space `(x, y, z)` with yaw, pitch, roll.
  - Articulated joints: `pelvis -> spine -> chest -> neck -> head (skull, jaw, nose, ears, hair locks)`, `clavicle -> shoulder -> upper_arm -> forearm -> wrist -> articulated_hand (palm + 5 fingers)`, `hip -> upper_leg -> knee -> lower_leg -> ankle -> foot`, plus 4 dynamic `coat_panels` driven by wind phase and stride velocity.
- **Dual-Mode Painterly Projection:**
  - **3D Perspective Painterly Renderer:** Projects 3D tapered capsules, torso rings, coat panels, hair locks, facial features, and paper boat through the pinhole camera with three-tone cel/painterly shading (shadow, midtone, rim highlight) and atmospheric depth fog.
  - **High-Detail Close-Up / Profile Renderer:** Used in Shot 04 (hand hesitation on the brass door handle) and Shot 06 (intimate profile close-up of facial recognition and hand extension), rendering fine anatomical linework, iris/cornea light catch, subtle brow/lip micro-movements, and paper creases.

---

## 3. Ocean Environment Concept & Geographical Layout (`ocean.py`, `world.py`)
- **World Coordinate System:**
  - `Y = 0.0` is the mean ocean surface plane. `+Y` is up, `+Z` is forward toward the horizon and the door, `+X` is right.
  - **The Door Position:** Fixed at `(X = 0.0, Y = 0.0, Z = 0.0)`.
  - **Protagonist Path:** Walks along `+Z` from `Z = -22.0 m` (Shot 01) -> `Z = -13.5 m` (stops in Shot 02) -> walks from `Z = -13.0 m` to `Z = -0.78 m` (Shot 03–04), standing directly before the door (`Z = -0.72 m`) during Shots 04–08.
- **Horizon & Scale:** Infinite plane intersection (`dy < 0`) with curvature-inspired atmospheric blending at the horizon line.

---

## 4. Procedural Water Simulation (`ocean.py`)
- **Multi-Frequency Wave Spectrum:**
  - Layer 1: Long ocean swell (`lambda = 6.5 m`, slow phase).
  - Layer 2: Diagonal wind chop (`lambda = 1.8 m`, 28° azimuth).
  - Layer 3: Cross-wave interference (`lambda = 0.75 m`, -34° azimuth).
  - Layer 4: Fine capillary surface shimmer (`lambda = 0.22 m`).
- **Fresnel & Depth Optics:**
  - Schlick-inspired Fresnel term `F = F0 + (1 - F0) * (1 - N·V)^4`.
  - Near field (steep viewing angle): reveals shallow water translucency (`#1D333D` to `#2A4752`) and submerged shoe shadows.
  - Far field (grazing angle): approaches mirror reflection of the evolving sky dome, seamlessly merging ocean and horizon.
- **Interactive Ripples & Reflections:**
  - Expanding circular wave packets spawned at each footstep timestamp `(t_step, x_step, z_step)`, around the door jambs, and trailing the drifting paper boat.
  - Real-time vertically stretched, wave-displaced reflections of the sky, clouds, sun path, wooden door, warm interior light spill, protagonist silhouette, and paper boat.

---

## 5. Wooden Door Design (`door.py`)
- **Dimensions:** `0.92 m` wide × `2.08 m` tall × `0.065 m` thick, surrounded by a `0.075 m` weathered timber outer frame standing vertically in the water with no surrounding wall.
- **Surface Details:**
  - Precomputed procedural wood grain texture (`512×256`) with organic growth rings, four recessed panel moldings, horizontal rail joints, fine scratches, and dark capillary water-wicking along the bottom `0.08 m`.
  - Aged brass/iron lever handle and lock escutcheon on the right stile (`x = +0.38 m, y = 0.98 m`).
  - Hinged on the left stile (`x = -0.46 m`), rotating smoothly from `0°` to `78°` open in Shot 04.

---

## 6. Interior Environment Concept (`interior.py`)
- **Visual Contrast:** The ocean is vast, cool-toned, and boundless; the interior room behind the door is small (`3.8 m × 4.2 m`), warm, golden, and intimate.
- **Elements:**
  - Honey-amber oak floorboards with perspective seams.
  - Warm cream-ochre sunlit walls with a framed childhood sea drawing and a small wooden shelf holding books.
  - Left wall window overlooking a sunlit green hillside, with translucent curtains swaying gently and diagonal volumetric sunbeams illuminating floating dust motes.
  - Small wooden table (`x = 0.12 m, z = 1.85 m`) with two wooden chairs, a sheet of paper, and the child's folded paper boat.

---

## 7. Color Script Across Three Acts (`world.py`)
1. **Act I — Wonder & Solitude (Shots 01–02, 00:00–00:14):**
   - Sky: Muted slate-grey zenith, soft dusty rose mid-sky, pale apricot-orange horizon.
   - Water: Cool slate-teal near field reflecting pale salmon-grey clouds.
2. **Act II — Hope, Approach & Recognition (Shots 03–06, 00:14–00:47):**
   - Sky: Richer golden-amber sun glow, deeper twilight indigo upper sky, warm bronze-gold water reflections.
   - Interior (Shots 04–06): Radiant honey-gold, warm amber shadows, sunlit ivory highlights.
3. **Act III — Loss & Quiet Acceptance (Shots 07–08, 00:47–01:00):**
   - Dissolution (Shot 07): Golden interior cools and disperses into silver-blue ripples and rose-violet mist.
   - Finale (Shot 08): Restrained pastel twilight—soft lilac-grey sky, tranquil mirror-like water, luminous white paper boat drifting toward a quiet pale-gold horizon.

---

## 8. Eight-Shot Storyboard, Camera Plan & Timing Sheet (`shots.py`)

| Shot | Time | Frames | Camera Framing & Movement | Narrative & Animation Action |
|---|---|---|---|---|
| **01 — An Endless Place** | `00:00–00:07` | `0–167` | Extreme wide (`FOV 46°`), high atmospheric scale; slow dolly forward from `Z=-31.5` to `Z=-28.0`. | Man walks slowly through ankle-deep water (`Z=-22.0` to `-15.5`), tiny against the vast horizon, holding the paper boat. |
| **02 — Something in the Distance** | `00:07–00:14` | `168–335` | Medium-wide (`FOV 34°`), controlled push-in past the man toward the distant vertical door at `Z=0`. | Man takes 4 steps, slows to a halt at `Z=-13.2`, gazes toward the isolated wooden door in the mist. |
| **03 — The Journey** | `00:14–00:22` | `336–527` | Side-tracking profile/three-quarter shot (`FOV 38°`), gliding alongside the man (`Z=-11.5` to `-2.4`). | Man walks steadily; footsteps spawn expanding concentric ripples; charcoal coat billows in the wind; door grows larger. |
| **04 — The Door** | `00:22–00:30` | `528–719` | Low-angle medium-close (`FOV 35°`), slow push-in capturing wood grain, water reflection, and brass handle. | Man stops at door (`23.2s`); right hand rises (`24.0s`), hesitates (`25.2–26.4s`), grasps handle, opens door (`27.2–29.8s`); warm golden light spills onto the water. |
| **05 — The Other Side** | `00:30–00:39` | `720–935` | Over-the-shoulder (`FOV 36°`), man in foreground left silhouette, framing the glowing room through the doorway. | Child sits at wooden table folding paper boat (`30.0–34.8s`), pauses, looks up at the man (`35.0–39.0s`); curtains sway in sunbeams; man freezes. |
| **06 — The Recognition** | `00:39–00:47` | `936–1127` | Intimate close-up (`FOV 28°`), gentle push-in on the man's profile, his paper boat, and the child across the threshold. | Man looks at child, looks down at the paper boat in his left hand (`41.2–43.0s`), looks back; child sets boat on table (`42.0–43.8s`); man slowly reaches his right hand forward (`44.2–47.0s`). |
| **07 — The Memory Disappears** | `00:47–00:55` | `1128–1319` | Controlled pullback (`FOV 36° -> 42°`) preserving spatial continuity across the threshold. | Floor turns into ocean ripples; curtains dissolve into mist ribbons; table fractures into water reflections; child fades into warm golden light (`47.2–53.5s`) before the man can touch him; only the open door in the ocean remains. |
| **08 — The Paper Boat** | `00:55–01:00` | `1320–1439` | Extreme wide high crane pullback (`FOV 48°`), rising from `Y=1.2` to `Y=5.8`, `Z=-4.5` to `-14.5`. | Man looks at paper boat, kneels and sets it on the water (`56.6s`); boat drifts toward the horizon (`56.8–59.6s`); cut to black (`59.6–60.0s`). |

---

## 9. Procedural Sound Design & Score (`audio.py`)
- **44.1 kHz Stereo Synthesized in NumPy:**
  - **Ocean Waves & Lapping Water:** Dual-channel decorrelated pink/brown noise filtered through slow rhythmic surf envelopes (`0.14 Hz` swell) + high-frequency capillary shimmer.
  - **Footstep Water Splashes:** Synchronized to exact gait foot-strike timestamps in Shots 01, 02, 03, and 04 (band-passed water transient + droplet resonance).
  - **Wind & Coat Rustle:** Modulated by the global `wind_gust(t)` function.
  - **Door Foley:** Metallic latch click (`26.6s`), aged wooden hinge creak (`27.4–29.5s` via FM-modulated woody resonances).
  - **Paper Foley:** Delicate crisp paper crease sounds at `31.2s`, `33.0s`, `42.5s`, and water placement at `56.7s`.
  - **Musical Score:**
    - `00:00–00:14`: Sparse, felt-piano notes in D minor / F major9 with long reverberant tail.
    - `00:14–00:30`: Warm cello/viola harmonic pad enters beneath the walking motif.
    - `00:30–00:47`: Intimate nostalgia theme (delicate high-register piano + warm chamber strings) as the child looks up.
    - `00:47–00:55`: Harmonic voices progressively filter down and dissolve into glassy shimmer as the room vanishes.
    - `00:55–01:00`: Solo piano plays a quiet, unresolved suspended 9th interval (`E4 -> A4 -> B4`) over gentle ocean surf, fading into silence at `59.6s`.
