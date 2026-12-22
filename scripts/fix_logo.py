import sys
import numpy as np
from PIL import Image

page = Image.open(sys.argv[1]).convert("RGB")
if page.size != (1672, 941):
    sys.exit(f"unexpected size {page.size}, wrong file?")
a = np.asarray(page.crop((100, 75, 230, 170))).astype(float)
bg = a[3, 3]
alpha = np.clip((np.abs(a - bg).max(axis=2) - 8) / 40, 0, 1)
al = alpha[..., None]
rgb = np.clip((a - bg * (1 - al)) / np.maximum(al, 0.001), 0, 255)
logo = Image.fromarray(np.dstack([rgb, alpha * 255]).astype("uint8"), "RGBA")
logo = logo.crop(logo.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())
logo.save("dashboard/logo.png")
print("wrote dashboard/logo.png", logo.size)
