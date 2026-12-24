#!/usr/bin/env python3
"""Check a circuit's centre line and widths, smooth it, and find a racing line and lap speed in it.

    centreline.py check  TRACK.csv [--official METRES] [--json]
    centreline.py smooth TRACK.csv OUT.csv --rms METRES [--step METRES]
    centreline.py line   TRACK.csv OUT.csv [--car-width 2.0] [--step 5] [--lat G] [--aero G] ...
    centreline.py apart  LINE.csv OTHER.csv

TRACK.csv: x, y, width right, width left; metres, in driving order, x east and y north. With a header
the columns are found by name (x_m, y_m, w_tr_right_m, w_tr_left_m and the like); with none they are
taken in that order. The loop closes itself. `check` exits 1 when it finds a FAULT.

After Heilmeier et al. (2020), doi 10.1080/00423114.2019.1631455: a reference line with a width each
side, points moved along the normals to make the summed squared curvature least, solved again around
each answer; then a forward and a backward pass for speed. Written new, not taken from their code.
Needs numpy and scipy.
"""
import argparse
import csv
import json
import math
import sys

import numpy as np
from scipy.interpolate import splev, splprep
from scipy.sparse import diags
from scipy.sparse.linalg import splu
from scipy.spatial import cKDTree

G = 9.81
NAMES = {"x": ("x", "x_m"), "y": ("y", "y_m"),
         "r": ("w_tr_right_m", "w_tr_right", "w_right", "width_right_m"),
         "l": ("w_tr_left_m", "w_tr_left", "w_left", "width_left_m")}


# ---- reading and the shape of a closed line ------------------------------------------------------

def read(path, widths=True):
    """Points as they are in the file (n x 4, or n x 2), unclosed; and whether the end repeated the start."""
    with open(path, newline="") as f:
        rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    head = [c.strip().lstrip("#").strip().lower() for c in rows[0]]
    at = [0, 1, 2, 3]
    try:
        [float(c) for c in head]
    except ValueError:
        rows = rows[1:]
        at = [next((head.index(n) for n in NAMES[k] if n in head), None) for k in "xyrl"]
    need = 4 if widths else 2
    if None in at[:need] or any(len(r) <= max(at[:need]) for r in rows):
        raise ValueError("needs columns x, y" + (", width right, width left" if widths else ""))
    a = np.array([[float(r[i]) for i in at[:need]] for r in rows])
    if len(a) < 8 or not np.isfinite(a).all():
        raise ValueError("needs at least 8 rows of finite numbers")
    closed = math.dist(a[0, :2], a[-1, :2]) < 0.01
    return (a[:-1] if closed else a), closed


def steps(p):
    """Length of each piece, the last one closing the loop."""
    return np.hypot(*(np.roll(p, -1, 0) - p).T)


def even(a, step):
    """The same broken line at equal steps (columns after x and y are interpolated too)."""
    c = np.vstack([a, a[:1]])
    s = np.r_[0, np.cumsum(steps(a[:, :2]))]
    n = max(8, round(s[-1] / step))
    t = np.arange(n) * s[-1] / n
    return np.column_stack([np.interp(t, s, c[:, k]) for k in range(a.shape[1])])


def normals(p):
    """Unit normals to the RIGHT of travel (x east, y north)."""
    t = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    t /= np.hypot(*t.T)[:, None]
    return np.column_stack([t[:, 1], -t[:, 0]])


def curvature(p):
    """Signed curvature, + to the left, from the circle through three points."""
    a, b = p - np.roll(p, 1, 0), np.roll(p, -1, 0) - p
    c = a + b
    return 2 * (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) / (np.hypot(*a.T) * np.hypot(*b.T) * np.hypot(*c.T))


def save(path, head, cols):
    with open(path, "w", newline="") as f:
        f.write("# " + ",".join(head) + "\n")
        csv.writer(f).writerows([[f"{v:.4f}" for v in r] for r in np.column_stack(cols)])


# ---- check ---------------------------------------------------------------------------------------

def crossed(a, reach=80.0):
    """Stations whose cross-sections (edge to edge) cut one within `reach` metres along the lap."""
    p, n = a[:, :2], normals(a[:, :2])
    R, L = p + n * a[:, 2:3], p - n * a[:, 3:4]
    side = lambda u, v, w: (v[:, 0] - u[:, 0]) * (w[:, 1] - u[:, 1]) - (v[:, 1] - u[:, 1]) * (w[:, 0] - u[:, 0])
    hit = np.zeros(len(a), bool)
    for k in range(1, min(len(a) // 2, int(reach / np.median(steps(p))) + 1)):
        R2, L2 = np.roll(R, -k, 0), np.roll(L, -k, 0)
        x = (side(R, L, R2) * side(R, L, L2) < 0) & (side(R2, L2, R) * side(R2, L2, L) < 0)
        hit |= x | np.roll(x, k)
    return hit


def places(flag, s, join=30.0):
    """Stations of flagged points, runs closer than `join` metres given once."""
    out = []
    for v in s[flag]:
        if out and v - out[-1][1] <= join:
            out[-1][1] = float(v)
        else:
            out.append([float(v), float(v)])
    return [[round(u), round(v)] for u, v in out]


def check(a, official=None, repeated=False):
    p = a[:, :2]
    ds = steps(p)
    s = np.r_[0, np.cumsum(ds)[:-1]]
    r = {"points": len(a), "repeats_first_point": repeated, "length_m": round(float(ds.sum()), 1),
         "spacing_m": [round(float(v), 2) for v in (ds.min(), np.median(ds), ds.max())], "faults": [], "notes": []}
    fault, note = r["faults"].append, r["notes"].append
    if official:
        r["official_m"], r["off_pct"] = official, round(100 * (r["length_m"] / official - 1), 2)
        if abs(r["off_pct"]) > 0.5:
            fault(f"length is {r['off_pct']:+}% from the official figure: scale, layout or a cut corner")
    # doubled points and folds would spoil everything after
    if ds.min() < 0.01:
        fault(f"points on top of each other at {places(ds < 0.01, s)}")
        return r
    d = (np.roll(p, -1, 0) - p) / ds[:, None]
    back = np.roll(d, 1, 0)
    turn = np.degrees(np.arctan2(back[:, 0] * d[:, 1] - back[:, 1] * d[:, 0], (back * d).sum(1)))
    if ds[-1] > 3 * np.median(ds):
        gap = f"{ds[-1]:.1f} m from the last point to the first"
        if max(abs(turn[0]), abs(turn[-1])) > 5:
            fault(f"the loop is open: {gap}, and not straight on")
        else:
            note(f"{gap}, straight on: a long straight piece or a missing one")
    if (abs(turn) > 90).any():
        fault(f"the line doubles back at {places(abs(turn) > 90, s)}")
    r["runs"] = "anticlockwise" if turn.sum() > 0 else "clockwise"
    # a line with the same corner on it at even steps
    e = even(a, 5.0)
    n5 = len(e)
    es = np.arange(n5) * r["length_m"] / n5
    k = curvature(e[:, :2])
    r["tightest_radius_m"], r["tightest_at_m"] = round(1 / abs(k).max(), 1), round(float(es[abs(k).argmax()]))
    # a kink is one point turning over 10 degrees that the points beside it do not share
    beside = np.maximum(np.roll(turn, 1) * np.sign(turn), np.roll(turn, -1) * np.sign(turn)).clip(0)
    kink = (abs(turn) > 10) & (abs(turn) > 3 * beside)
    if kink.any():
        fault(f"kinks (one point turning up to {abs(turn[kink]).max():.0f} degrees alone) at {places(kink, s)}")
    few = (abs(turn) > 15) & ~kink & (np.minimum(ds, np.roll(ds, 1)) > 8)
    if few.any():
        note(f"corners drawn with too few points at {places(few, s)}: the true curve is not in this data")
    flips = (np.sign(k) != np.sign(np.roll(k, 1))) & (abs(k - np.roll(k, 1)) > 0.004)
    if flips.sum() > n5 / 25:
        note(f"the line shakes: the curve changes side sharply {int(flips.sum())} times; smooth it")
    w = a[:, 2] + a[:, 3]
    r["width_m"] = [round(float(v), 1) for v in (w.min(), np.median(w), w.max())]
    if (a[:, 2:] < 0).any():
        note(f"a side width is below zero (line outside the track) at {places((a[:, 2:] < 0).any(1), s)}")
    if (w <= 0).any():
        fault(f"no width at {places(w <= 0, s)}")
    ew = e[:, 2] + e[:, 3]
    jump = abs(np.roll(ew, -1) - ew) > 1.0          # over 5 m
    if jump.any():
        note(f"width changes by over 1 m in 5 m at {places(jump, es)}: look at the photograph")
    r["edges_equal"] = bool(np.allclose(a[:, 2], a[:, 3], atol=0.01))
    if np.ptp(w) < 0.01:
        note("one width all round: assumed, not measured")
    x = crossed(a)
    if x.any():
        fault(f"cross-sections cross at {places(x, s)}: an edge folds over itself there")
    return r


# ---- smooth --------------------------------------------------------------------------------------

def smooth(a, rms, step=5.0):
    """A closed cubic spline whose root-mean-square distance from the line is at most `rms`; the widths
    move the other way so that both edges stay where they were."""
    e = even(a, 1.0)
    c = np.vstack([e, e[:1]])
    tck, u = splprep(c[:, :2].T, s=len(c) * rms ** 2, per=1, k=3)
    q = np.array(splev(u, tck)).T
    d = np.array(splev(u, tck, der=1)).T
    d /= np.hypot(*d.T)[:, None]
    right = ((q - c[:, :2]) * np.column_stack([d[:, 1], -d[:, 0]])).sum(1)
    out = np.column_stack([q, c[:, 2] - right, c[:, 3] + right])[:-1]
    return even(out, step), abs(right)


# ---- racing line ---------------------------------------------------------------------------------

def box_qp(H, f, lo, hi):
    """min x'Hx/2 + f'x with lo <= x <= hi, by a primal-dual interior point method."""
    x = (lo + hi) / 2
    size = max(1.0, abs(H @ x + f).max())
    z1 = z2 = np.full(len(x), size)
    for _ in range(80):
        a, b = x - lo, hi - x
        gap = (z1 @ a + z2 @ b) / (2 * len(x))
        r = H @ x + f - z1 + z2
        if gap < 1e-10 * size and abs(r).max() < 1e-8 * size:
            break
        mu = 0.15 * gap
        dx = splu((H + diags(z1 / a + z2 / b)).tocsc()).solve(-r + (mu / a - z1) - (mu / b - z2))
        d1, d2 = mu / a - z1 - z1 / a * dx, mu / b - z2 + z2 / b * dx
        def most(v, dv):
            neg = dv < 0
            return min(1.0, 0.99 * (v[neg] / -dv[neg]).min()) if neg.any() else 1.0
        tp, td = min(most(a, dx), most(b, -dx)), min(most(z1, d1), most(z2, d2))
        x, z1, z2 = x + tp * dx, z1 + td * d1, z2 + td * d2
    return x


def room(p, n, edge, old):
    """Distance from each point along its normal n (either way) to an edge; `old` where it misses."""
    a, d = edge, np.roll(edge, -1, 0) - edge
    out = old.copy()
    for i in range(len(p)):
        den = n[i, 0] * d[:, 1] - n[i, 1] * d[:, 0]
        q = a - p[i]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = (q[:, 0] * d[:, 1] - q[:, 1] * d[:, 0]) / den
            u = (q[:, 0] * n[i, 1] - q[:, 1] * n[i, 0]) / den
        ok = (u >= 0) & (u <= 1) & (abs(t - old[i]) < 15)
        if ok.any():
            out[i] = t[ok][abs(t[ok] - old[i]).argmin()]
    return out


def racing_line(a, car_width=2.0, step=5.0, rounds=6):
    """A line of least summed squared curvature, half a car inside each edge. The straight-line form leaves
    out how a move changes the step length, so on a circle, where every line is a steady bend, it picks the
    wrong side; between straights it finds the entry, apex and exit."""
    e = even(a, step)
    n = normals(e[:, :2])
    R, L = e[:, :2] + n * e[:, 2:3], e[:, :2] - n * e[:, 3:4]
    ref = e
    for it in range(rounds):
        p, n = ref[:, :2], normals(ref[:, :2])
        m, h = len(p), steps(ref[:, :2]).mean()
        # curvature of the moved line, straight-line form about this one: normal . second difference
        back, fwd = (np.roll(n, k, 0) for k in (1, -1))
        D = diags([(n * back).sum(1)[1:], -2 * np.ones(m), (n * fwd).sum(1)[:-1]], [-1, 0, 1]).tolil()
        D[0, m - 1], D[m - 1, 0] = n[0] @ n[-1], n[-1] @ n[0]
        D = D.tocsr() / h ** 2
        k0 = (n * (np.roll(p, 1, 0) - 2 * p + np.roll(p, -1, 0))).sum(1) / h ** 2
        hi, lo = ref[:, 2] - car_width / 2, -(ref[:, 3] - car_width / 2)
        tight = hi - lo < 0.02
        mid = (hi + lo) / 2
        hi, lo = np.where(tight, mid + 0.01, hi), np.where(tight, mid - 0.01, lo)
        scale = h ** 4
        x = box_qp((D.T @ D * scale + diags(np.full(m, 1e-9))).tocsr(), D.T @ k0 * scale, lo, hi)
        x *= min(1.0, (it + 1) / 3)                 # his short first steps, while the form is rough
        moved = np.column_stack([p + n * x[:, None], ref[:, 2] - x, ref[:, 3] + x])
        ref = even(moved, step)
        nn = normals(ref[:, :2])
        ref[:, 2], ref[:, 3] = room(ref[:, :2], nn, R, ref[:, 2]), -room(ref[:, :2], nn, L, -ref[:, 3])
        if it >= 2 and abs(x).max() < 0.1:
            break
    return ref


# ---- speed ---------------------------------------------------------------------------------------

def speed(p, lat=2.4, aero=0.00055, brake=2.3, drive=1.3, power=930.0, drag=0.00118, top=100.0):
    """Highest speed at each point, and lap time, of a point with a car's grip (in g, growing with speed
    squared by `aero` sideways and braking), engine power (W per kg) and drag (times speed squared).
    The defaults were fitted to 2017 F1 pole laps; they are no car's real figures."""
    ds, k = steps(p), abs(curvature(p))
    n = len(p)
    with np.errstate(divide="ignore", invalid="ignore"):
        v = np.sqrt(lat * G / np.maximum(k - aero * G, 1e-9))
    v = np.minimum(v, top)

    def left(u, i):             # share of the grip not used sideways
        return math.sqrt(max(0.0, 1 - (u * u * k[i] / (G * (lat + aero * u * u))) ** 2))
    start = int(v.argmin())
    for _ in range(2):
        for j in range(start, start + n):
            i, q = j % n, (j + 1) % n
            acc = min(drive * G * left(v[i], i), power / v[i]) - drag * v[i] ** 2
            v[q] = min(v[q], math.sqrt(max(1.0, v[i] ** 2 + 2 * acc * ds[i])))
        for j in range(start + n, start, -1):
            i, q = j % n, (j - 1) % n
            acc = (brake + aero * v[i] ** 2) * G * left(v[i], i) + drag * v[i] ** 2
            v[q] = min(v[q], math.sqrt(v[i] ** 2 + 2 * acc * ds[q]))
    return v, float((2 * ds / (v + np.roll(v, -1))).sum())


# ---- two lines -----------------------------------------------------------------------------------

def apart(line, other):
    """Distance of each point of `other` from the closed line."""
    d = even(line, 0.25)
    return cKDTree(d[:, :2]).query(other[:, :2])[0]


def spread(v):
    return f"median {np.median(v):.2f} m, 95% within {np.percentile(v, 95):.2f} m, most {np.max(v):.2f} m"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    c = sub.add_parser("check")
    c.add_argument("track"); c.add_argument("--official", type=float); c.add_argument("--json", action="store_true")
    m = sub.add_parser("smooth")
    m.add_argument("track"); m.add_argument("out"); m.add_argument("--rms", type=float, required=True)
    m.add_argument("--step", type=float, default=5.0)
    q = sub.add_parser("line")
    q.add_argument("track"); q.add_argument("out"); q.add_argument("--car-width", type=float, default=2.0)
    q.add_argument("--step", type=float, default=5.0)
    car = dict(lat=2.4, aero=0.00055, brake=2.3, drive=1.3, power=930.0, drag=0.00118, top=100.0)
    for k, v in car.items():
        q.add_argument("--" + k, type=float, default=v)
    t = sub.add_parser("apart")
    t.add_argument("line"); t.add_argument("other")
    o = ap.parse_args(argv)
    try:
        if o.do == "apart":
            print("OTHER from LINE:", spread(apart(read(o.line, False)[0], read(o.other, False)[0])))
            return 0
        a, repeated = read(o.track)
        if o.do == "check":
            r = check(a, o.official, repeated)
            if o.json:
                print(json.dumps(r, indent=1))
            else:
                for k, v in r.items():
                    if k not in ("faults", "notes"):
                        print(f"{k}: {v}")
                for kind in ("faults", "notes"):
                    for v in r[kind]:
                        print(f"{kind[:-1].upper()} {v}")
                print("Stations are metres from the first point. No fault found is not proof of position.")
            return 1 if r["faults"] else 0
        if o.do == "smooth":
            b, moved = smooth(a, o.rms, o.step)
            save(o.out, ["x_m", "y_m", "w_tr_right_m", "w_tr_left_m"], b.T)
            print(f"moved: {spread(moved)}; length {steps(a[:, :2]).sum():.1f} -> {steps(b[:, :2]).sum():.1f} m; "
                  f"tightest radius {1 / abs(curvature(even(a, 5.0)[:, :2])).max():.1f} -> "
                  f"{1 / abs(curvature(even(b, 5.0)[:, :2])).max():.1f} m")
            return 0
        ref = racing_line(a, o.car_width, o.step)
        v, lap = speed(ref[:, :2], **{k: getattr(o, k) for k in car})
        s = np.r_[0, np.cumsum(steps(ref[:, :2]))[:-1]]
        save(o.out, ["x_m", "y_m", "w_tr_right_m", "w_tr_left_m", "s_m", "curvature_per_m", "speed_kmh"],
             [*ref.T, s, curvature(ref[:, :2]), v * 3.6])
        slow = (v < np.roll(v, 1)) & (v <= np.roll(v, -1)) & (v < 0.97 * top_near(v))
        print(f"line {steps(ref[:, :2]).sum():.0f} m; lap {lap:.1f} s with this rough car; "
              f"{v.min() * 3.6:.0f} to {v.max() * 3.6:.0f} km/h")
        print("slowest points, m along: km/h -", ", ".join(f"{s[i]:.0f}: {v[i] * 3.6:.0f}" for i in np.where(slow)[0]))
        return 0
    except (ValueError, OSError) as err:
        print(f"cannot use this: {err}", file=sys.stderr)
        return 2


def top_near(v, half=20):
    return np.max([np.roll(v, k) for k in range(-half, half + 1)], 0)


if __name__ == "__main__":
    sys.exit(main())
