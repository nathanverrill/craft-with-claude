"""The track straightened: pictures sampled square across the lap, one row a metre along it.

    python strips.py circuits/<circuit>.toml       derived/strip_<source>.npy and sheets to look at

Offsets are metres to the right of the reference line, seen in the running direction (left is negative).
The traced picture is moved by the fitted correction while sampling.
"""
import sys
import numpy as np, rasterio
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d, map_coordinates
import align, common, lap

STEP, REACH = 0.25, 45.0
OFF = np.arange(-REACH, REACH + 1e-9, STEP)


def reference(cfg, smooth=4.0):
    """A point a metre along the lap, with the unit vector to the right of travel. Lightly smoothed:
    the map's line is a chain of straight pieces, and square-across needs a steady direction."""
    order, els = lap.chain(cfg)
    l = lap.line(cfg, order, els)
    n = int(round(l.length))
    p = np.array([l.interpolate(i * l.length / n).coords[0][:2] for i in range(n)])
    q = gaussian_filter1d(p, smooth, axis=0, mode="wrap")
    d = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    d /= np.hypot(*d.T)[:, None]
    return q, np.c_[d[:, 1], -d[:, 0]]


def sample(cfg, sid, p, right, corrected):
    with rasterio.open(cfg["dir"] / "derived" / f"{sid}.tif") as r:
        a, tf = r.read(), r.transform
    x = p[:, 0, None] + OFF * right[:, 0, None]
    y = p[:, 1, None] + OFF * right[:, 1, None]
    if corrected:
        d = align.correction(cfg)(x, y)
        x, y = x - d[..., 0], y - d[..., 1]
    c, r = ~tf * (x, y)
    return np.stack([map_coordinates(b.astype("float32"), [r - .5, c - .5], order=1) for b in a], -1)


def sheet(strip, s0, s1, path, zoom=4, marks=()):
    """One stretch, running left to right, left side of the track at the top."""
    n = len(strip)
    idx = np.arange(s0, s1) % n
    im = np.clip(strip[idx].transpose(1, 0, 2), 0, 255).astype("uint8")
    im = Image.fromarray(im).resize(((s1 - s0) * zoom, len(OFF) * zoom // 4 * 1), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    for s in range(-(-s0 // 20) * 20, s1, 20):
        x = (s - s0) * zoom
        d.line([(x, 0), (x, 6 if s % 100 else 14)], fill="yellow"); d.text((x + 2, 4), str(s % n), fill="yellow")
    for m in range(-40, 41, 10):
        y = (m + REACH) * zoom
        d.text((2, y - 5), str(m), fill="cyan"); d.line([(0, y), (4, y)], fill="cyan")
    for line, colour in marks:
        pts = [((i + .5) * zoom, (line[(s0 + i) % n] + REACH) * zoom) for i in range(s1 - s0)]
        for a, b in zip(pts, pts[1:]):
            if not (np.isnan(a[1]) or np.isnan(b[1])):
                d.line([a, b], fill=colour)
    im.save(path)


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    p, right = reference(cfg)
    np.savez(cfg["dir"] / "derived" / "reference.npz", p=p, right=right)
    first = True
    for s in cfg["source"]:
        if s["kind"] == "xyz" and not s.get("heights"):
            a = sample(cfg, s["id"], p, right, first)
            np.save(cfg["dir"] / "derived" / f"strip_{s['id']}.npy", a.astype("float32"))
            if first:
                base = a
            else:
                g, h = base.mean(-1), a.mean(-1)
            first = False
    print(len(p), "rows")
