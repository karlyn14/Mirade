"""Trim and resize your two transparent PNGs into dashboard/logo.png and dashboard/welcome-art.png.
Usage: py -3.11 scripts/make_assets.py LOGO.png ART.png"""
import sys, pathlib
from PIL import Image

out = pathlib.Path(__file__).resolve().parent.parent / "dashboard"

lg = Image.open(sys.argv[1]).convert("RGBA")
lg = lg.crop(lg.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
lg.thumbnail((640, 640), Image.LANCZOS)
lg.save(out / "logo.png", optimize=True)

art = Image.open(sys.argv[2]).convert("RGBA")
art = art.crop(art.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
if art.width > 1400:
    art = art.resize((1400, round(art.height * 1400 / art.width)), Image.LANCZOS)
art.save(out / "welcome-art.png", optimize=True)
print("wrote dashboard/logo.png and dashboard/welcome-art.png", lg.size, art.size)