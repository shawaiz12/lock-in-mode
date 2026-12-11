"""Close-up of the near hand in 2D stills: python3 handzoom.py out.png slug:still ..."""
from paths import OUT_ROOT
import sys, os, pickle, subprocess
import numpy as np
from PIL import Image
from model import Pose
from draw import Canvas
OUT = os.path.join(OUT_ROOT, "batch1")
tiles = []
for arg in sys.argv[2:]:
    slug, still = arg.split(":")
    c = pickle.load(open(os.path.join(OUT, slug, "poses.pkl"), "rb"))
    st = [(n, Pose(x, zW)) for n, x, zW in c["stills"]]
    cx = float(np.mean([Canvas(P, c["props"]).cx for _, P in st]))
    P = dict(st)[still]
    cv = Canvas(P, c["props"]); cv.cx = cx
    open("/tmp/h.svg", "w").write(cv.svg())
    subprocess.run(["rsvg-convert", "-z", "4", "/tmp/h.svg", "-o", "/tmp/h.png"], check=True)
    im = Image.open("/tmp/h.png").convert("RGB")
    x, y = cv.px(P.J["wristN"] + 0.05 * P.dirs["haN"])
    x, y = 4 * x, 4 * y
    tiles.append(im.crop((int(x - 260), int(y - 200), int(x + 260), int(y + 200))))
s = Image.new("RGB", (520 * len(tiles), 400), "white")
for i, t in enumerate(tiles):
    s.paste(t, (520 * i, 0))
s.save(sys.argv[1])
