"""Trim and resize your two transparent PNGs into dashboard/logo.png and dashboard/welcome-art.png.
Usage: py -3.11 scripts/make_assets.py LOGO.png ART.png"""
import sys, pathlib
import numpy as np
from PIL import Image

out = pathlib.Path(__file__).resolve().parent.parent / "dashboard"

lg = Image.open(sys.argv[1]).convert("RGBA")
lg = lg.crop(lg.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
lg.thumbnail((640, 640), Image.LANCZOS)
lg.save(out / "logo.png", optimize=True)

art = Image.open(sys.argv[2]).convert("RGBA")
art = art.crop(art.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
# smooth the curved edge path and anti-alias it
a = np.asarray(art).astype(float); h, w = a.shape[:2]
e = np.array([np.argmax(a[y, :, 3] > 128) for y in range(h)], float)
k = np.exp(-0.5 * (np.arange(-90, 91) / 30.0) ** 2); k /= k.sum()
s = np.convolve(np.pad(e, 90, mode="edge"), k, mode="valid")
x = np.arange(w)[None, :]; sy = s[:, None]
cov = np.clip(x - sy + 0.5, 0, 1)
# remove the cream rim: repaint the first 20px next to the edge with the colour found just inside it
ys = np.arange(h)
inner = np.stack([a[ys, np.clip((s + 20 + dx).astype(int), 0, w - 1), :3] for dx in range(-3, 4)]).mean(axis=0)
inner = np.stack([np.convolve(np.pad(inner[:, c], 6, mode="edge"), np.ones(13) / 13, mode="valid") for c in range(3)], axis=1)
d = x - sy
wgt = np.clip((20 - d) / 8.0, 0, 1)
rgb = a[:, :, :3] * (1 - wgt[:, :, None]) + inner[:, None, :] * wgt[:, :, None]
art = Image.fromarray(np.dstack([rgb, cov * 255]).clip(0, 255).astype("uint8"), "RGBA")
art.save(out / "welcome-art.png", optimize=True)
print("wrote dashboard/logo.png and dashboard/welcome-art.png", lg.size, art.size)