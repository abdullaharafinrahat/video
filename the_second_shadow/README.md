# THE SECOND SHADOW

A 20-second, 1920×1080, 24 fps (480 frames) psychological-horror short, generated **100% procedurally in Python**
(NumPy + OpenCV + SciPy, encoded with FFmpeg). No images, stock footage, or AI models are used.

`THE_SECOND_SHADOW.mp4` is the final film (H.264 + AAC stereo).

## Run it
```bash
pip install -r requirements.txt
python main.py render        # builds caches, synthesises audio, renders 480 frames, encodes the MP4
python main.py audio         # audio.wav only
python preview.py 20 140 450 # write preview JPEGs of chosen frames into preview/
```
Rendering takes ~6 minutes on 2 cores.

## Architecture
| file | role |
|---|---|
| `main.py` | production orchestration, multiprocessing, FFmpeg pipe |
| `core.py` | easing, tileable fBm noise, light model (one streetlight), bloom/grade/vignette/grain |
| `camera.py` | pinhole camera, projection, per-pixel rays |
| `figures.py` | 3D articulated rig (FK: head, neck, torso, arms, hands, legs, feet, hair, jacket, bag) and painterly renderer with facial features |
| `shadow.py` | independent shadow: true point-light ground projection of every body part, `lift` morph that stands the shadow up with feet planted, eye-slits |
| `world.py` | ground atlas (asphalt, cracks, pavers, stones), panoramic skyline, trees, grass, bus stop, streetlight, volumetric glow |
| `shots.py` | the timeline: protagonist performance, the shadow's own clock, 7 camera moves, lamp flicker |
| `audio.py` | procedural sound design: wind, grass, insects, lamp hum locked to flicker, gait-locked footsteps, heartbeat, drones, piano/metal, final turn |
| `render.py` | per-frame compositor |

## The shadow system
The shadow owns a full rig and its own clock (`shots.shadow_times`). It is identical to the man until ~4.4 s, then each part
(legs, right arm, head, root) is time-warped independently: it keeps walking after he stops, mirrors the raised hand late,
holds the hand up while his drops, lowers it slowly, stays behind when he leaves, stands up (`shadow.shadow_geometry` blends
each projected vertex towards its upright 3D position) and finally turns its head to the lens.
