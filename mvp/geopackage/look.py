"""Look at the lap straightened, for tracing and for checking by eye.

    python look.py circuits/<circuit>.toml OUT.png SOURCE,S0,S1,O0,O1[,ZOOM] ...     one strip under another
    python look.py circuits/<circuit>.toml --check                                  where to look first

S0 to S1 are metres along the reference line; O0 to O1 metres to its right (left is negative). Travel is left to
right. Yellow: metre and track width. Magenta ticks: the edges as they will be used. Red ticks: traced barriers.
Ticks have gaps so that the painted line under them can be seen. Read a spot in more than one source.
"""
import json, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import median_filter
import common, edges, strips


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
            for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
                for s in range(max(s0, min(a0, a1)), min(s1, max(a0, a1))):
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
