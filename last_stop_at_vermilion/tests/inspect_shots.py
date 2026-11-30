"""
Visual inspection test harness for LAST STOP AT VERMILION.
Renders full 1920x1080 HDR-graded stills across all 14 shots (including key before/after
mechanical & lighting beats) so every shot is visually verified before full 1440-frame render.
"""
import gc
import os
import sys
import time
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import FPS, post
import shots

KEY_MOMENTS = [
    ("s01_wide_crane",       2.40),
    ("s02_ots_platform",     7.20),
    ("s03_watch_macro",     11.50),
    ("s04_clara_profile",   14.80),
    ("s05_lever_semaphore", 19.40),
    ("s06_rail_pebbles",    24.10),
    ("s07_loco_arrival",    28.10),
    ("s08_steam_boarding",  32.40),
    ("s09_coach_window",    37.60),
    ("s10_driving_wheel",   41.90),
    ("s11_elias_strobe_lit",44.65),
    ("s11_elias_wake_leaf", 47.45),
    ("s12_ruby_caboose",    50.60),
    ("s13_semaphore_reset", 54.80),
    ("s14_final_twilight",  57.60),
]


def main():
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "preview_frames")
    os.makedirs(out_dir, exist_ok=True)
    cur_cls = None
    sh = None

    for tag, tg in KEY_MOMENTS:
        cls = shots.shot_for(tg)
        if cls is not cur_cls:
            del sh
            gc.collect()
            t0 = time.time()
            sh = cls()
            cur_cls = cls
            print(f"Init {cls.__name__:6s} in {time.time() - t0:.2f}s", flush=True)

        tf = time.time()
        fi = int(round(tg * FPS))
        hdr, gr = sh.frame(tg - cls.T0, tg, fi)
        rgb = post(hdr, fi, gr)
        out_p = os.path.join(out_dir, f"{tag}_{tg:05.2f}s.jpg")
        Image.fromarray(rgb).save(out_p, quality=94)
        print(f"  Rendered {tag:21s} (t={tg:5.2f}s) in {time.time() - tf:.2f}s -> {out_p}", flush=True)


if __name__ == "__main__":
    main()
