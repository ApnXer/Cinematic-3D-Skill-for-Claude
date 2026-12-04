"""Turn screenshots / video frames into clean, flat UI textures for the 3D panels.

    python rectify.py <spec.json> <out_dir>

spec.json: {"name": {"src": "frame.png", "quad": [[x,y] TL, TR, BR, BL], "scale": 1.6},   # perspective-correct
            "name2": {"src": "shot.png", "crop": [x0, y0, x1, y1], "scale": 1.2}}           # plain crop
Find the quad corners by looking at the frame (or a zoomed crop) and reading pixel coordinates.
Output: <out_dir>/<name>.png (unsharp-masked) + <out_dir>/_sheet.jpg to check them all.
Grab frames first, e.g.:  ffmpeg -i old_video.mp4 -vf fps=2 frames/%04d.png
Needs: numpy, Pillow
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter, ImageDraw


def coeffs(dst, src):
    A, B = [], []
    for (x, y), (u, v) in zip(dst, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); B.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); B.append(v)
    return np.linalg.solve(np.array(A, float), np.array(B, float)).tolist()


spec = json.load(open(sys.argv[1]))
out_dir = sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
base = os.path.dirname(os.path.abspath(sys.argv[1]))
done = []
for name, s in spec.items():
    src = s["src"] if os.path.isabs(s["src"]) else os.path.join(base, s["src"])
    im = Image.open(src).convert("RGB")
    k = s.get("scale", 1.0)
    if "quad" in s:
        q = s["quad"]
        w = ((q[1][0] - q[0][0]) + (q[2][0] - q[3][0])) / 2
        h = ((q[3][1] - q[0][1]) + (q[2][1] - q[1][1])) / 2
        W, H = int(w * k), int(h * k)
        out = im.transform((W, H), Image.PERSPECTIVE, coeffs([(0, 0), (W, 0), (W, H), (0, H)], q), Image.BICUBIC)
    else:
        out = im.crop(tuple(s.get("crop", (0, 0, im.width, im.height))))
        out = out.resize((int(out.width * k), int(out.height * k)), Image.LANCZOS)
    out = out.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
    out.save(os.path.join(out_dir, name + ".png"))
    done.append((name, out))
    print(name, out.size)
cw = 640
S = Image.new("RGB", (cw * 4, 400 * ((len(done) + 3) // 4)), (60, 60, 60))
d = ImageDraw.Draw(S)
for i, (n, o) in enumerate(done):
    t = o.copy(); t.thumbnail((cw - 10, 390))
    x, y = (i % 4) * cw, (i // 4) * 400
    S.paste(t, (x + 5, y + 5)); d.text((x + 8, y + 8), n, fill=(255, 255, 0))
S.save(os.path.join(out_dir, "_sheet.jpg"), quality=85)
