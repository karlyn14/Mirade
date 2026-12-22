import sys
from PIL import Image, ImageDraw, ImageFilter

page = Image.open(sys.argv[1]).convert("RGB")
if page.size != (1672, 941):
    sys.exit(f"unexpected size {page.size}, wrong file?")
art = page.crop((740, 0, 1672, 941))
w, h = art.size
f = art.copy()
for y in range(0, h, 3):
    r, g, b = f.getpixel((0, y))
    if r > 235 and g > 225:
        ImageDraw.floodfill(f, (0, y), (0, 255, 0), thresh=14)
mask = Image.new("L", (w, h), 255)
src, dst = f.load(), mask.load()
for y in range(h):
    for x in range(w):
        if src[x, y] == (0, 255, 0):
            dst[x, y] = 0
mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
art = art.convert("RGBA")
art.putalpha(mask)
art.save("dashboard/welcome-art.png", optimize=True)
print("wrote dashboard/welcome-art.png", art.size)
