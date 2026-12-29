"""The track's left and right edges from the straightened pictures: where dark road meets the white line.

    python edges.py circuits/<circuit>.toml

Each picture is measured by itself: the best continuous path (dynamic programming) through the step from
road to line, on each side. The two answers are then compared, which says how good they are.
Writes derived/edges.npz: <source>_left, <source>_right (offsets in metres) and <source>_*_step (contrast).
"""
import sys
import numpy as np
from scipy.ndimage import gaussian_filter1d, median_filter, uniform_filter1d
import common, lap
from strips import OFF, STEP


def widths(cfg, n):
    """The map's tagged width for each metre of the lap: only a first guess at where to look."""
    order, els = lap.chain(cfg)
    out = []
    for i in order:
        l = lap.line(cfg, [i], els).length
        out += [float(els[i]["tags"].get("width", cfg["circuit"].get("width_guess", 12)))] * max(1, round(l))
    out = np.array(out)
    return gaussian_filter1d(np.interp(np.linspace(0, len(out) - 1, n), range(len(out)), out), 15, mode="wrap")


def path(score, prior, reach, stiff=0.6):
    """Highest-scoring path, at most two cells of sideways movement a row, on a closed loop."""
    n, m = score.shape
    s = np.where(np.abs(OFF[None] - prior[:, None]) <= reach, score, -50) - 0.02 * (OFF[None] - prior[:, None]) ** 2
    s = np.vstack([s[-200:], s, s[:200]])
    best, back = s[0].copy(), np.zeros((len(s), m), "int8")
    moves = [-2, -1, 0, 1, 2]
    for i in range(1, len(s)):
        c = np.stack([np.roll(best, k) - stiff * abs(k) for k in moves])
        a = c.argmax(0)
        back[i], best = a, c[a, range(m)] + s[i]
    j, out = int(best.argmax()), []
    for i in range(len(s) - 1, -1, -1):
        out.append(j)
        j = max(0, min(m - 1, j - moves[back[i, j]]))
    return np.array(out[::-1])[200:-200]


def measure(strip, guess):
    b = gaussian_filter1d(strip.mean(-1), 1.5, axis=0, mode="wrap")
    k = 4                                        # one metre in cells
    mean_in = uniform_filter1d(b, k, axis=1)     # centred average
    res = {}
    for side, sign in (("left", -1), ("right", 1)):
        inside = np.roll(mean_in, sign * 3, axis=1)                 # the metre towards the track
        outside = np.roll(uniform_filter1d(b, 2, axis=1), -sign * 1, axis=1)
        step = outside - inside
        dark = np.roll(uniform_filter1d(b, 3 * k, axis=1), sign * 7, axis=1)      # three metres of road
        road = np.median(b[:, np.abs(OFF) < 3], axis=1)[:, None]
        score = np.clip(step, -10, 45) / 15 - np.clip(np.abs(dark - road) - 8, 0, 40) / 10
        j = path(score, sign * guess / 2, 5.0)
        res[side] = OFF[j] + sign * STEP
        res[side + "_step"] = step[range(len(j)), j]
    return res


def settled(cfg, trace):
    """The edges as used: measured in the best-placed picture, fixed by hand where the trace says so, smoothed.
    Also what to add, metre by metre, to an offset read in the traced picture to bring it to the best-placed one."""
    E = np.load(cfg["dir"] / "derived" / "edges.npz")
    pics = [s["id"] for s in cfg["source"] if s["kind"] == "xyz" and not s.get("heights")]
    base, pic = cfg["circuit"].get("position_from", pics[0]), trace.get("picture", pics[0])
    edge = {s: E[f"{base}_{s}"].astype(float).copy() for s in ("left", "right")}
    n = len(edge["left"])
    for side, fixes in trace.get("edge_fixes", {}).items():
        for pts in fixes:
            s, o = zip(*pts)
            rows = np.arange(s[0], s[-1] + 1)
            edge[side][rows % n] = np.interp(rows, s, o)
    measured = {s: gaussian_filter1d(median_filter(edge[s], 7, mode="wrap"), 2, mode="wrap") for s in edge}
    mid = lambda sid: (E[f"{sid}_left"] + E[f"{sid}_right"]) / 2
    gap = mid(base) - mid(pic)
    for a, b in trace.get("hidden", []) + trace.get("misread", []):      # cloud over the traced picture, or its edge found on some other line
        gap[np.arange(a, b + 1) % n] = np.interp(np.arange(a, b + 1), [a, b], [np.median(gap[np.arange(a - 60, a) % n]), np.median(gap[np.arange(b, b + 60) % n])])
    move = gaussian_filter1d(median_filter(gap, 61, mode="wrap"), 10, mode="wrap")
    return measured, move, E, base, pic


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    D = cfg["dir"] / "derived"
    pics = [s["id"] for s in cfg["source"] if s["kind"] == "xyz" and not s.get("heights")]
    out, guess = {}, None
    for sid in pics:
        strip = np.load(D / f"strip_{sid}.npy")
        guess = widths(cfg, len(strip)) if guess is None else guess
        for k, v in measure(strip, guess).items():
            out[f"{sid}_{k}"] = v
        print(sid, "weak contrast on", {s: f"{(out[f'{sid}_{s}_step'] < 8).mean():.0%}" for s in ("left", "right")})
    np.savez(D / "edges.npz", **out)
    for side in ("left", "right"):
        d = out[f"{pics[0]}_{side}"] - out[f"{pics[1]}_{side}"]
        print(side, "two pictures differ: middle", round(float(np.median(np.abs(d))), 2), "95%", round(float(np.percentile(np.abs(d), 95)), 2),
              "bias", round(float(np.median(d)), 2), "rows over 1.5 m:", int((np.abs(d) > 1.5).sum()))
    w = out[f"{pics[0]}_right"] - out[f"{pics[0]}_left"]
    print("width 5/50/95%", np.percentile(w, [5, 50, 95]))
