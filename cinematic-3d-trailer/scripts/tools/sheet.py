"""Contact sheet of rendered stills (RGBA PNGs are laid over black, like the compositor will).

    python sheet.py <out.jpg> <img1> <img2> ... [--cols 2] [--width 960]
Needs: Pillow
"""
import sys
from PIL import Image, ImageDraw

args = sys.argv[1:]
cols, width = 2, 960
if "--cols" in args:
    i = args.index("--cols"); cols = int(args[i + 1]); del args[i:i + 2]
if "--width" in args:
    i = args.index("--width"); width = int(args[i + 1]); del args[i:i + 2]
out, files = args[0], args[1:]
ims = []
for f in files:
    im = Image.open(f)
    if im.mode == "RGBA":
        bg = Image.new("RGBA", im.size, (0, 0, 0, 255))
        bg.alpha_composite(im)
        im = bg
    im = im.convert("RGB")
    ims.append(im.resize((width, int(width * im.height / im.width))))
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
S = Image.new("RGB", (w * cols, h * rows))
d = ImageDraw.Draw(S)
for i, (im, f) in enumerate(zip(ims, files)):
    x, y = (i % cols) * w, (i // cols) * h
    S.paste(im, (x, y))
    d.text((x + 6, y + 6), f.replace("\\", "/").split("/")[-1], fill=(255, 255, 0))
S.save(out, quality=88)
print(out, S.size)
