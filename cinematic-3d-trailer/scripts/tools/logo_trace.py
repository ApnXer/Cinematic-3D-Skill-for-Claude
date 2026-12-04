"""Raster logo (PNG/WebP with alpha) -> polygons JSON for vlib.logo(polys_json=...). Use when no SVG exists.

    python logo_trace.py <logo.png> <out.json> [--accent-sat 0.35] [--eps 2.0] [--min-area 200]

Every connected opaque region becomes one part. Regions with saturated colour are named "accent<N>" (they get
the glowing emissive material), the rest "part<N>" (lacquer front + chrome sides). Outlines are traced from the
pixel boundary and simplified (Douglas-Peucker, eps px). Holes are not supported: split ring shapes in two.
Writes <out>.png preview next to the JSON - always look at it.
Needs: numpy, scipy, Pillow
"""
import argparse, json
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def trace(m):
    """Moore-neighbour boundary trace of the largest blob in bool mask m -> list of (x, y) pixel corners."""
    m = np.pad(m, 1)
    ys, xs = np.nonzero(m)
    start = (ys[0], xs[0])                        # top-most, left-most pixel
    nb = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
    pts, cur, d = [start], start, 6               # came from the left
    for _ in range(m.size):
        for k in range(8):
            dd = (d + 1 + k) % 8                  # search clockwise starting after the backtrack direction
            ny, nx = cur[0] + nb[dd][0], cur[1] + nb[dd][1]
            if m[ny, nx]:
                cur, d = (ny, nx), (dd + 4) % 8
                break
        if cur == start:
            break
        pts.append(cur)
    return np.array([(x - 1 + 0.5, y - 1 + 0.5) for y, x in pts], float)


def simplify(P, eps):
    """Douglas-Peucker on a closed polyline."""
    def dp(p):
        if len(p) < 3:
            return p
        s, e = p[0], p[-1]
        v = e - s
        n = np.linalg.norm(v) + 1e-9
        dist = np.abs(v[0] * (p[:, 1] - s[1]) - v[1] * (p[:, 0] - s[0])) / n
        i = int(np.argmax(dist))
        if dist[i] > eps:
            return np.vstack([dp(p[:i + 1])[:-1], dp(p[i:])])
        return np.vstack([s, e])
    j = int(np.argmax(np.linalg.norm(P - P[0], axis=1)))
    return np.vstack([dp(P[:j + 1])[:-1], dp(np.vstack([P[j:], P[:1]]))[:-1]])


ap = argparse.ArgumentParser()
ap.add_argument("img"); ap.add_argument("out")
ap.add_argument("--accent-sat", type=float, default=0.35)
ap.add_argument("--eps", type=float, default=2.0)
ap.add_argument("--min-area", type=int, default=200)
a = ap.parse_args()

im = np.asarray(Image.open(a.img).convert("RGBA")).astype(float) / 255
alpha = im[..., 3] > 0.5
rgb = im[..., :3]
sat = rgb.max(-1) - rgb.min(-1)
accent = alpha & (sat > a.accent_sat)
plain = alpha & ~accent
parts = {}
for kind, mask in (("part", plain), ("accent", accent)):
    lab, n = ndimage.label(mask)
    for i in range(1, n + 1):
        m = lab == i
        if m.sum() < a.min_area:
            continue
        c = simplify(trace(ndimage.binary_fill_holes(m)), a.eps)
        parts[f"{kind}{len(parts)}"] = [[round(float(x), 1), round(float(y), 1)] for x, y in c]
json.dump(parts, open(a.out, "w"))
prev = Image.new("RGB", (alpha.shape[1], alpha.shape[0]), (40, 40, 40))
d = ImageDraw.Draw(prev)
for k, v in parts.items():
    d.polygon([tuple(p) for p in v], fill=(140, 80, 255) if k.startswith("accent") else (235, 235, 235), outline=(255, 0, 0))
prev.save(a.out.rsplit(".", 1)[0] + ".png")
print({k: len(v) for k, v in parts.items()})
