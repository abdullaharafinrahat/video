# THE TRAIN THAT CARRIED YESTERDAY

A 60-second 2D animated mystery / dark-fantasy short, **1920×1080 · 24 fps · 1440 frames**, rendered
100 % procedurally in Python. No AI generation, no stock footage, no downloaded art or sound: every pixel and every
sample is computed by the code in this folder.

```
python main.py            # build soundtrack -> render 1440 frames (2 processes) -> encode -> mux -> verify
python main.py --preview  # one representative still per shot into ./preview
```

Dependencies: `numpy`, `scipy`, `opencv-python-headless`, `pillow`, `imageio-ffmpeg` (supplies an FFmpeg binary).
Rendering takes roughly 12 minutes on 2 CPU cores. Every frame is a pure function of its frame number, so chunks are
rendered in parallel, resumable, and bit-reproducible (fixed seeds, no state between frames).

## Source layout

| file | role |
|---|---|
| `main.py` | production orchestration |
| `core.py` | maths, noise, gradients, anti-aliased drawing primitives, additive light buffer, fog, grade, grain |
| `camera.py` | pinhole perspective camera (down-track shots) and side/tracking camera with cached parallax layers |
| `station_a.py` | fully 3D-projected abandoned station: wall, bays, roof, columns, lamps, rails, sleepers, trees, poles |
| `station.py` | side-view station: cached parallax layers (abandoned + "alive" variants), roof, columns, lamps, clock, sign |
| `train.py` | locomotive, tender, carriages: wheels, slider-crank connecting rods, doors, windows, smoke, front view |
| `windows.py` | the reusable miniature-scene system: summer garden, family dinner, birthday, rainy street, the child |
| `figures.py` | articulated character rigs (profile, back view), shared face/hair system for man + child, macro hand, extras |
| `world.py` | kinematics: train position, walk distance, walk phase, wind; one source of truth shared by picture and sound |
| `shots.py` | the nine shots |
| `transitions.py` | timing curves: station transformation, clock, doors, steam, fade |
| `audio.py` | procedural soundtrack: piano, strings, ambience, foley locked to the animation |
| `render.py` | multiprocess chunked rendering and FFmpeg encode / mux |

## Shot list (as rendered)

1. **00:00–00:07 Abandoned station** – true 3D perspective down the platform, slow dolly, fog, dying lamps, the traveller steps out of a door and walks to the clock.
2. **07:00–12:00 The ticket** – slight low-angle push-in; he looks up at the clock (11:59), then down at the paper ticket.
3. **12:00–19:00 The arrival** – long-lens pan down the tracks; a light in the fog, the whistle, the locomotive's headlamp cuts the mist; he turns.
4. **19:00–29:00 The windows** – lateral tracking shot with strong parallax; each window is its own animated moment.
5. **29:00–37:00 The child** – push-in on one window; the boy holding a ticket slowly looks toward the man.
6. **37:00–45:00 The open door** – the train stops, the door slides open, warm light spills out; over-the-shoulder framing.
7. **45:00–50:00 The blank ticket** – macro hand; the print fades while the paper stays intact; his face; the child's small smile.
8. **50:00–55:00 The departure** – the doors close, the train leaves, the station briefly lives again.
9. **55:00–60:00 Midnight** – the train disappears into the fog, the station empties, the clock reads 12:00 AM, cut to black.

## Notes on how it is built

* **Camera**: shots 1 and 3 use a real pinhole projection of 3D polygons. The side shots use a parallax camera
  (sky 0 / hills 0.12 / far platform 0.4 / mid-ground 0.7 / train + man 1.0 / lamps 1.2 / columns 1.35).
* **Train physics**: wheel angle = distance travelled / radius; connecting rods and crosshead follow slider-crank
  kinematics; smoke puffs are emitted analytically from the stack's position at their emission time, so they hang in the
  air behind the moving train.
* **Walk cycle**: phase is locked to distance covered, so the feet do not slide; the foot that is lowest touches the ground.
* **Sound sync**: chuffs and rail clacks are triggered where the train's distance crosses fixed spacings; footsteps fire
  when the walk phase crosses half-cycles; door, clock and paper sounds use the same timing curves as the picture.
* **Fixed seeds** everywhere; frames are independent.

---
**Files in this folder**
* `the_train_that_carried_yesterday.mp4` – the finished film (H.264 1920×1080, 24 fps, 1440 frames, 60.00 s, AAC stereo)
* `source/` – complete runnable Python source (`python main.py`)
* `preview/` – one frame from each of the nine shots, taken from the final MP4
