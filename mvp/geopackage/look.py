"""Look at the lap straightened, for tracing and for checking by eye.

    python look.py circuits/<circuit>.toml OUT.png SOURCE,S0,S1,O0,O1[,ZOOM] ...     one strip under another
    python look.py circuits/<circuit>.toml --check                                  where to look first
    python look.py circuits/<circuit>.toml OUT.png --above SOURCE,X0,Y0,X1,Y1[,ZOOM]   seen from above, in grid metres
    python look.py circuits/<circuit>.toml OUT.png --pit SOURCE                     the pit lane pulled straight

S0 to S1 are metres along the reference line; O0 to O1 metres to its right (left is negative). Travel is left to
right. Yellow: metre and track width. Magenta ticks: the edges as they will be used. Red ticks: traced barriers.
Ticks have gaps so that the painted line under them can be seen. Read a spot in more than one source.
"""
import json, sys
import numpy as np, rasterio
from PIL import Image, ImageDraw
from scipy.ndimage import median_filter
import shapely
from rasterio.windows import from_bounds
from scipy.ndimage import gaussian_filter1d, map_coordinates
from shapely.geometry import LineString, Polygon
import align, common, edges, strips


def above(cfg, src, x0, y0, x1, y1, z, P, pic, out):
    """A picture from above with grid metres down the sides and the lap's metres in red. The traced picture is moved
    to where the best-placed one has things, so a point can be read off either."""
    with rasterio.open(cfg["dir"] / "derived" / f"{src}.tif") as r:
        dx, dy = align.correction(cfg)(np.float64((x0 + x1) / 2), np.float64((y0 + y1) / 2)) if src == pic else (0, 0)
        a = r.read(window=from_bounds(x0 - dx, y0 - dy, x1 - dx, y1 - dy, r.transform), boundless=True)
    im = Image.fromarray(a.transpose(1, 2, 0)).resize((int((x1 - x0) * z), int((y1 - y0) * z)), Image.BICUBIC)
    d = ImageDraw.Draw(im)
    for x in range(int(-(-x0 // 20) * 20), int(x1), 20):
        d.line([((x - x0) * z, 0), ((x - x0) * z, 8)], fill="yellow"); d.text(((x - x0) * z + 2, 8), str(x), fill="yellow")
    for y in range(int(-(-y0 // 20) * 20), int(y1), 20):
        d.line([(0, (y1 - y) * z), (8, (y1 - y) * z)], fill="cyan"); d.text((10, (y1 - y) * z - 5), str(y), fill="cyan")
    for i in range(0, len(P), 20):
        x, y = (P[i][0] - x0) * z, (y1 - P[i][1]) * z
        if 0 < x < im.width and 0 < y < im.height:
            d.ellipse([x - 2, y - 2, x + 2, y + 2], fill="red"); d.text((x + 4, y - 5), str(i), fill="red")
    im.save(out)


def pit(cfg, src, out, W=14, z=8, long=230):
    """The pit lane pulled straight along the map's line for it, with the traced lane drawn on: metres along the line in
    yellow, metres right of it in red. Read off the best-placed picture; `pit_point` turns such a pair into grid metres."""
    p, r = pit_frame(cfg)
    n, rows = len(p) - 1, []
    f = cfg["repo_out"] / "trace.json"
    lane = json.loads(f.read_text()).get("pit_lane_area") if f.exists() else None
    lane = Polygon(lane) if lane and abs(lane[0][0]) > 5e4 else None
    with rasterio.open(cfg["dir"] / "derived" / f"{src}.tif") as d:
        a, tf = d.read(), d.transform
    for s in range(0, n, long):
        u, o = np.arange(s, min(s + long, n), 1 / z), np.arange(-W, W, 1 / z)
        q, k = (np.c_[np.interp(u, range(n + 1), v[:, 0]), np.interp(u, range(n + 1), v[:, 1])] for v in (p, r))
        x, y = q[None, :, 0] + o[:, None] * k[None, :, 0], q[None, :, 1] + o[:, None] * k[None, :, 1]
        c, w = ~tf * (x, y)
        im = np.stack([map_coordinates(b, [w - .5, c - .5], order=1) for b in a], -1)
        if lane:
            m = shapely.contains_xy(lane, x, y)
            im[1:][m[1:] != m[:-1]] = (0, 255, 255)
        im = Image.fromarray(im)
        d = ImageDraw.Draw(im)
        for g in range(s, min(s + long, n), 10):
            d.line([((g - s) * z, 0), ((g - s) * z, 6)], fill="yellow"); d.text(((g - s) * z + 2, 6), str(g), fill="yellow")
        for g in range(-12, 13, 4):
            d.line([(0, (g + W) * z), (6, (g + W) * z)], fill="red"); d.text((8, (g + W) * z - 5), str(g), fill="red")
        rows.append(im)
    whole = Image.new("RGB", (max(i.width for i in rows), sum(i.height + 4 for i in rows)))
    for k, i in enumerate(rows):
        whole.paste(i, (0, k * (2 * W * z + 4)))
    whole.save(out)


def pit_frame(cfg):
    """The map's pit lane line metre by metre, and the direction to its right."""
    els = {e["id"]: e for e in common.osm(cfg) if e["type"] == "way"}
    line = common.to_crs(cfg)(LineString([(g["lon"], g["lat"]) for i in cfg["circuit"]["pit_lane_ways"] for g in els[i]["geometry"]]))
    p = gaussian_filter1d(np.array([line.interpolate(m).coords[0] for m in range(int(line.length) + 1)]), 4, axis=0, mode="nearest")
    t = np.gradient(p, axis=0)
    t /= np.hypot(*t.T)[:, None]
    return p, np.c_[t[:, 1], -t[:, 0]]


def pit_point(frame, m, o):
    p, r = frame
    return [float(np.interp(m, range(len(p)), p[:, j]) + o * np.interp(m, range(len(p)), r[:, j])) for j in (0, 1)]


def runs(bad, least=15):
    """Stretches of at least `least` metres where bad holds."""
    k = np.flatnonzero(np.diff(np.r_[0, bad.astype(int), 0]))
    return [(int(a), int(b)) for a, b in zip(k[::2], k[1::2]) if b - a >= least]


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    f = common.REPO / "mvp/data/circuits" / cfg["circuit"]["id"] / "trace.json"
    trace = json.loads(f.read_text()) if f.exists() else {}
    measured, move, E, base, pic = edges.settled(cfg, trace)
    ref = np.load(cfg["dir"] / "derived" / "reference.npz")
    n, wide = len(move), measured["right"] - measured["left"]
    if sys.argv[2] == "--check":
        for side in ("left", "right"):
            gap = median_filter(measured[side] - E[f"{pic}_{side}"] - move, 41, mode="wrap")
            for a, b in runs(np.abs(gap) > 1.2):
                print(f"{side} edge, s {a} to {b}: {pic} and {base} differ by {np.median(gap[a:b]):+.1f} m. One is measured wrong; what is traced from {pic} here may be misplaced.")
        for a, b in runs(wide < 10, 5):
            print(f"width, s {a} to {b}: under 10 m, least {wide[a:b].min():.1f}; {pic} alone says {np.median((E[f'{pic}_right'] - E[f'{pic}_left'])[a:b]):.1f}")
        jump = np.abs(np.diff(np.r_[wide, wide[:1]]))
        print(f"largest change of width in a metre: {jump.max():.2f} m at s {jump.argmax()}")
        sys.exit()
    if sys.argv[3] == "--pit":
        cfg["repo_out"] = common.REPO / "mvp/data/circuits" / cfg["circuit"]["id"]
        pit(cfg, sys.argv[4], sys.argv[2])
        sys.exit()
    if sys.argv[3] == "--above":
        src, x0, y0, x1, y1, *z = sys.argv[4].split(",")
        above(cfg, src, *map(float, (x0, y0, x1, y1)), float(z[0]) if z else 6.0, ref["p"], pic, sys.argv[2])
        sys.exit()
    rows = []
    for a in sys.argv[3:]:
        src, s0, s1, o0, o1, *z = a.split(",")
        s0, s1, o0, o1, z = int(s0), int(s1), int(o0), int(o1), float(z[0]) if z else 8.0
        strips.OFF = np.arange(o0, o1, .25)
        i = np.arange(s0, s1) % n
        im = strips.sample(cfg, src, ref["p"][i], ref["right"][i], src == pic)
        im = Image.fromarray(np.clip(im.transpose(1, 0, 2) * 1.15, 0, 255).astype("uint8")).resize((int((s1 - s0) * z), int((o1 - o0) * z)), Image.BICUBIC)
        d = ImageDraw.Draw(im)
        shift = -move if src == pic and pic != base else np.zeros(n)      # from the best-placed picture to this one

        def tick(s, off, colour, w=1):
            y = (off - o0) * z
            d.line([((s - s0) * z, y), ((s - s0 + 1) * z, y)], fill=colour, width=w)

        for s in range(s0, s1):
            if (s // 4) % 4 == 0:
                for side in measured:
                    tick(s, measured[side][s % n] + shift[s % n], "magenta")
        for _, _, pts, *placed in trace.get("barriers", []):
            if abs(pts[0][0]) > 4 * n:      # given in grid metres: see draw.py for those
                continue
            for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
                for s in range(int(max(s0, min(a0, a1))), int(min(s1, max(a0, a1)))):
                    if (s // 3) % 2:
                        o = b0 + (b1 - b0) * (s - a0) / (a1 - a0)
                        tick(s, o + (0 if placed else move[s % n]) + shift[s % n], "red", 2)
        for s in range(-(-s0 // 20) * 20, s1, 20):
            d.text(((s - s0) * z, 0), f"{s} w{wide[s % n]:.1f}", fill="yellow")
        for o in range(-(-o0 // 5) * 5, o1, 5):
            d.text((2, (o - o0) * z - 5), str(o), fill="cyan")
        rows.append(im)
    out = Image.new("RGB", (max(r.width for r in rows), sum(r.height + 5 for r in rows)), "red")
    y = 0
    for r in rows:
        out.paste(r, (0, y)); y += r.height + 5
    out.save(sys.argv[2])
