# THE DOOR AT THE END OF THE OCEAN

A 60-second, 1920×1080, 24 FPS (1440 frames) philosophical science-fiction 2D animated short film, generated **100% procedurally in Python** (NumPy + OpenCV + SciPy + FFmpeg). No AI models, external images, stock footage, or pre-rendered assets are used.

`THE_DOOR_AT_THE_END_OF_THE_OCEAN.mp4` is the finished film (H.264 High Profile video + 192 kbps AAC stereo audio).

## Reproduce the Film

```bash
pip install -r requirements.txt
python3 main.py all       # Synthesizes audio.wav, renders preview stills, renders 1440 frames, and runs QC
python3 main.py preview   # Renders 12 preview stills across all 8 shots + contact sheet
python3 main.py audio     # Synthesizes 60s stereo soundtrack (audio.wav)
python3 main.py render    # Renders all 1440 frames -> THE_DOOR_AT_THE_END_OF_THE_OCEAN.mp4
python3 main.py qc        # Verifies frame count (1440), duration (60.0s), resolution (1920x1080), and audio
```

## Production Architecture

| Module | Responsibility |
|---|---|
| `main.py` | Production orchestration, preview generation, full 1440-frame render, and programmatic QC |
| `core.py` | Deterministic math/easing utilities, keyframe interpolation, tileable fractal noise (`fbm`), wind dynamics, anti-aliased vector drawing, and cinematic post-processing |
| `camera.py` | 3D perspective pinhole camera, world-to-screen projection, per-pixel ray generation |
| `world.py` | Three-act evolving sky dome (Opening muted grey/apricot/pink → Middle rich golden light → Final quiet pastel dusk), domain-warped clouds, sun glow, crepuscular rays |
| `ocean.py` | Multi-frequency 3D ocean surface, Fresnel shallow-water-to-horizon optics, reflected sky/door/character/boat, sun glints, and expanding circular footstep ripples |
| `door.py` | Aged wooden door construction (`0.92m × 2.08m × 0.058m`), procedural wood grain texture, 4 recessed beveled panels, scratches, water-stained base, animated brass handle & rotation |
| `interior.py` | Warm childhood room behind the doorway portal: oak floorboards, sunlit walls, window overlooking a familiar hillside, gently swaying curtains, sunbeams, wooden table, two chairs, childhood objects |
| `figures.py` | 3D articulated character rigs for Character A (The Man: messy dark hair, wind-blown charcoal coat, articulated hands/fingers, paper boat) and Character B (The Child: matching hair & silhouette seated at the table folding a paper boat) |
| `transitions.py` | Multi-stage artistic dissolution of the room in Shot 07: floor-to-ocean ripples, curtains dissolving into drifting atmospheric ribbons, table fracturing into water reflections, child fading into warm golden light |
| `shots.py` | Deterministic 60-second timeline, integrated locomotion & footstep events, and the 8-shot camera plan |
| `audio.py` | 44.1 kHz stereo procedural sound design (ocean waves, synchronized ankle splashes, wind, cloth, door latch & wooden creak, warm room tone, paper folding) and minimalist piano + string score |
| `render.py` | Per-frame compositor, multiprocessing pool, contact sheet builder, and FFmpeg H.264/AAC pipe |

## Eight-Shot Storyboard

1. **SHOT 01 — An Endless Place (`00:00–00:07`)**: Extreme wide establishing shot; slow forward camera movement over a vast shallow ocean beneath an enormous sky.
2. **SHOT 02 — Something in the Distance (`00:07–00:14`)**: Medium-wide push-in revealing an ordinary wooden door standing alone in the ocean; the man stops and gazes toward it.
3. **SHOT 03 — The Journey (`00:14–00:22`)**: Side-tracking shot alongside the walking man; footsteps create expanding circular ripples, his charcoal coat moves in the wind, and the sky warms into golden light.
4. **SHOT 04 — The Door (`00:22–00:30`)**: Low-angle medium push-in; his hand hesitates at the brass handle, closes around it, and opens the door as warm golden light spills onto the water.
5. **SHOT 05 — The Other Side (`00:30–00:39`)**: Over-the-shoulder through the open doorway into a warm sunlit room; a young boy sits at a wooden table folding a paper boat and looks up.
6. **SHOT 06 — The Recognition (`00:39–00:47`)**: Intimate profile close-up; the man looks from the child to the paper boat in his own hand; the child sets his boat on the table; the man slowly extends his hand.
7. **SHOT 07 — The Memory Disappears (`00:47–00:55`)**: Controlled pullback as the room dissolves artistically into ocean ripples, water reflections, and drifting atmospheric ribbons before he can touch the child.
8. **SHOT 08 — The Paper Boat (`00:55–01:00`)**: Rising extreme-wide crane shot; the man gently places his paper boat on the water and watches it drift toward the horizon; cut to black at 60.0s.
