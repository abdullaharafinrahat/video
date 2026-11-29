import sys, time
import numpy as np, cv2
import os
TAG = os.environ.get("TAG","p")
import render
render.init_worker()
for a in sys.argv[1:]:
    i = int(a); t0 = time.time()
    f = render.render_frame(i)
    cv2.imwrite(f"preview/{TAG}_f{i:03d}.jpg", f[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(i, round(time.time() - t0, 2), "s")
