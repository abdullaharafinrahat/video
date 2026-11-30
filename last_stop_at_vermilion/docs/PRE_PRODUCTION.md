# PRE-PRODUCTION BIBLE — *LAST STOP AT VERMILION*

## 1. Overview & Technical Lock
- **Title**: *Last Stop at Vermilion* (`last_stop_at_vermilion`)
- **Format**: `1920 × 1080` Full HD, `24.000 fps`, **60.000 seconds (`1,440` frames)**
- **Audio**: `44,100 Hz` 16-bit True Stereo procedural foley & three-movement chamber score
- **Medium**: 100% pure-Python 2D multi-plane theatrical animation (`PyCairo`, `NumPy`, `OpenCV`, `SciPy`); zero external images, fonts, audio samples, or AI generative models.

---

## 2. World Coordinate System & Shared Geography
Right-handed 3D pinhole camera space (`+X` right / canyon east, `+Y` up, `+Z` down the railway corridor toward the setting sun):
- **Desert FloorPlane**: `Y = 0.00 m` (red-ochre hardpan, salt-alkali patches, desert scrub).
- **Ballast & Twin Steel Rails**: Raised crushed-stone ballast berm (`Y = 0.22 m`), weathered creosote sleepers every `0.68 m`, twin standard-gauge steel rails at `X = ±0.717 m` (`Y = 0.34 m`) vanishing toward `(az = +0.04, el = 0.00)`.
- **Whistle-Stop Wooden Platform**: `X ∈ [-4.40, -1.35] m`, `Z ∈ [-8.0, +10.0] m`, deck elevation `Y = 0.78 m`, timber fascia & pilings, wooden depot awning (`X ∈ [-4.4, -2.5] m`), warm porch lantern, rooftop spinning cup-anemometer.
- **Mechanical Semaphore Signal Tower**: `X = -1.85 m, Z = +9.20 m`, `6.8 m` lattice/iron mast with red-and-white enameled blade & spectacle lenses controlled by trackside cast-iron lever at `(-1.68, +2.40)`.
- **Telegraph Line**: Weathered cedar poles at `X = +2.85 m` spaced every `14.0 m` along `+Z`, carrying 3 wind-swaying catenary copper wires.
- **Four Canyon Mesa Strata**: Sculpted flat-topped sandstone mesas & spires at `1.6 km`, `4.5 km`, `10.8 km`, and `23.0 km` with horizontal sedimentary banding and sunlit amber cliff rims.
- **Characters**:
  - **Elias (`E`, `1.77 m`)**: Aging desert stationmaster — sun-weathered skin, silver mustache, wire spectacles, peaked stationmaster cap, rolled white linen shirt sleeves, dark slate waistcoat with brass watch chain, dark trousers, leather boots.
  - **Clara (`M`, `1.65 m`)**: Young departing traveler — warm ivory-sand linen trench coat, terracotta-rust silk neck scarf stirred by `wind_gust(t)`, dark chestnut hair in a loose low chignon with wind-swept wisps, weathered brass-latched leather suitcase.

---

## 3. 14-Shot Picture Lock (`00.000s – 60.000s`, `1,440` Frames)

### ACT I — THE FORGOTTEN WHISTLE-STOP (`00.0s – 21.5s`, Golden-Apricot Late Sun)
1. **Shot 1 (`00.0 – 05.0s`, f `000–120`, ~32mm Crane Push)**: High wide establishing crane push descending toward the lonely wooden whistle-stop platform, twin steel rails glinting gold into the four vermilion mesa ranges, telegraph wires swaying in warm dust haze, E and M waiting beside her leather suitcase.
2. **Shot 2 (`05.0 – 09.5s`, f `120–228`, ~52mm OTS Two-Shot)**: Over E's softly blurred shoulder (`6.8 px` lens blur) past his waistcoat & brass watch chain toward M standing in crisp focus near the platform edge, wind tugging her terracotta scarf and spinning the depot weathervane.
3. **Shot 3 (`09.5 – 13.5s`, f `228–324`, ~85mm Macro Insert — Brass Pocket Watch)**: Tight close-up of E's weathered hand holding open his antique railroad pocket watch; blued-steel hands tick precisely across `04:59:56 -> 05:00:00` (`10.0, 11.0, 12.0, 13.0s` escapement ticks) as warm sunlight glints across the beveled crystal.
4. **Shot 4 (`13.5 – 17.5s`, f `324–420`, ~80mm Portrait Close-Up — M)**: Intimate close-up of M rimmed in molten golden sunlight on her right and cool canyon shadow on her left; wind stirs her temple locks as she glances down at her paper ticket, inhales softly, blinks (`15.2 – 16.1s`), and looks up with quiet resolve.
5. **Shot 5 (`17.5 – 21.5s`, f `420–516`, ~42mm Low-Angle Lever & Semaphore)**: E grips the trackside iron lever and hauls it back at **`18.40s`**; cable tension pulls the tall semaphore blade upward at **`19.05s`** against the burning apricot sky to flag down the non-stop dusk express.

### ACT II — TREMOR ON THE RAILS & ARRIVAL (`21.5s – 43.5s`, Burning Crimson Sunset)
6. **Shot 6 (`21.5 – 25.5s`, f `516–612`, ~85mm Extreme Low Macro on Steel Rail)**: Camera inches above the gleaming steel railhead and creosote tie; at **`22.40s`**, grains of red sand and three small quartz pebbles begin chattering and dancing on the vibrating iron plate as a distant locomotive headlamp blooms down the track blur.
7. **Shot 7 (`25.5 – 30.5s`, f `612–732`, ~30mm Dramatic Trackside Arrival)**: The dark-iron vintage steam locomotive charges out of the sunlit canyon dust, piston rods cycling, billowing backlit amber-and-ivory steam plumes, showering tiny orange brake sparks as it slows alongside the wooden platform.
8. **Shot 8 (`30.5 – 35.0s`, f `732–840`, ~50mm Platform Through Parting Steam)**: At **`31.00s`**, a warm white cloud of cylinder steam washes across the platform planks; as it parts, M lifts her leather suitcase toward the open Pullman vestibule while E tips his cap in a quiet farewell.
9. **Shot 9 (`35.0 – 39.5s`, f `840–948`, ~85mm Through the Coach Glass)**: Seen from outside through the brass-framed Pullman window: M sits in the warm tungsten glow inside, resting her fingertips lightly near the glass while E's small silhouette and red canyon mesas shimmer in subtle double reflection across the pane.
10. **Shot 10 (`39.5 – 43.5s`, f `948–1044`, ~45mm Low Driving-Wheel Kinematics)**: Double canyon steam whistle at **`40.10s`**; tight mechanical view of the massive red-rimmed spoked driving wheel, crankpin, and steel connecting rod lurching into rotation at **`41.00s`** amid surging cylinder steam.

### ACT III — THE CRIMSON AFTERGLOW & ECHO (`43.5s – 60.0s`, Deep Twilight Indigo)
11. **Shot 11 (`43.5 – 48.5s`, f `1044–1164`, ~55mm Strobing Portrait on E)**: Close medium shot of E standing on the darkening platform as the illuminated coach windows accelerate past camera-right, casting rhythmic **strobing rectangles of golden light** across his face (`43.8 – 47.0s`) until the last car clears, leaving him in cool twilight as a dry red leaf/ticket stub swirls past.
12. **Shot 12 (`48.5 – 53.0s`, f `1164–1272`, ~35mm Symmetrical Down-the-Tracks Wide)**: Symmetrical one-point perspective down the twin steel rails as the dark caboose shrinks toward the mesa gap, its **twin ruby-red tail lanterns** glinting along the polished steel rails under a deep magenta-indigo dusk sky.
13. **Shot 13 (`53.0 – 56.5s`, f `1272–1356`, ~65mm Semaphore Reset against First Stars)**: Against emerging twilight stars, the semaphore blade drops cleanly back to horizontal rest with a sharp iron latch **CLACK at `54.200s`** — **instantaneous hard cut of the musical score**.
14. **Shot 14 (`56.5 – 60.0s`, f `1356–1440`, ~32mm Final Master & Cut to Black)**: Static wide lock-off of the silent whistle-stop depot under its lone amber porch lamp; E stands a final beat before turning slowly toward the depot door. **Hard cut to black and pure `0.000000` silence at `58.80s`** (`1.20s` silent black tail to `60.000s`).
