# Last Stop at Vermilion

A **60.0-second (`1,440` frames @ `24.0 fps`, `1920 × 1080`)** pure-Python 2D multi-plane animated short film with a procedural `44.1 kHz` true-stereo soundscape and three-movement chamber score.

Built entirely from scratch in Python (`PyCairo` + `NumPy` + `OpenCV` + `SciPy`) — **zero external images, fonts, audio samples, 3D engines, or generative AI image/video models**.

## Story
At a forgotten desert whistle-stop framed by towering vermilion sandstone mesas, aging stationmaster **Elias** pulls the iron semaphore arm one rare evening to halt the non-stop dusk steam express for a lone departing traveler, **Clara** — then resets the signal as the train's twin ruby tail-lamps vanish into twilight.

## Studio Architecture
- `core.py` — 3D pinhole camera (`View`) & ray-plane solver, three-act golden-hour-to-twilight sky progression, 4-tier stratified sandstone mesas, drifting cirrus & crepuscular sun shafts, Cairo painterly geometry helpers, ROI-accelerated directional sun/lantern/window-strobe rim lighting, and HDR filmic post-processing (`tanh` shoulder, bloom, cotton paper tooth, 35mm midtone grain).
- `props.py` — Articulated mechanical & prop rigs: open brass railroad pocket watch with ticking escapement hands, trackside iron signal lever & tall enameled semaphore tower, vintage steam locomotive with true crank-slider driving-wheel kinematics, Pullman passenger coaches & caboose with ruby tail-lanterns, wooden whistle-stop depot & spinning anemometer, and vibrating rail pebbles.
- `figures.py` — Multi-angle character rigs for Elias (`E`) and Clara (`M`) across back, side, three-quarter, lever-pull, close-up portrait, and coach-window interior views, driven by shared `wind_gust(t)` curves.
- `world.py` — Pre-baked + dynamic `CanyonBackdrop`, 3D perspective `RailwayCorridor` (ballast, creosote sleepers, glinting steel rails, ruby rail reflections), catenary `TelegraphLine`, `WhistleStopPlatform`, drifting `desert_dust_veil`, and multi-plane depth-sorted compositor.
- `shots.py` — All 14 shots (`Shot1`–`Shot14`, `00.0s – 60.0s`) and per-shot HDR color grades.
- `audio.py` — Procedural `44.1 kHz` stereo sound design (desert wind & singing telegraph wires, pocket-watch escapement ticks, iron semaphore clacks, chattering rail pebbles, steam locomotive piston chuffs, flange squeal, cylinder steam hiss, canyon double-whistle, Doppler coach clack) and a 3-movement F-Lydian / D-Aeolian chamber score (fingerpicked guitar, felt piano, viola, solo cello) hard-cutting on the `54.20s` semaphore reset clack, followed by pure silence at `58.80s`.
- `render.py` — Memory-safe isolated per-shot subprocess master video renderer (`last_stop.mp4`).
- `finalize.py` — Muxes master video + stereo WAV into `last_stop_final.mp4` and builds the 20-panel `docs/contact_sheet.png`.
- `qc.py` — Automated video & stereo audio quality-control gate suite.
- `tests/inspect_shots.py` — Renders full-HD `1920 × 1080` inspection frames across all 14 shots.

## Reproducing From Source
```bash
pip install -r requirements.txt
python3 audio.py       # -> last_stop.wav (60.000s stereo @ 44.1 kHz)
python3 render.py      # -> last_stop.mp4 (1440 frames, 1920x1080 @ 24 fps)
python3 finalize.py    # -> last_stop_final.mp4 + docs/contact_sheet.png
python3 qc.py          # -> verifies all frame, color-arc, stereo & silence gates
```
