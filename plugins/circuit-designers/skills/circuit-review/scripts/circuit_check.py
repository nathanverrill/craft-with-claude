#!/usr/bin/env python3
"""Measure a circuit's centreline and compare it with the FIA's planning figures.

    circuit_check.py TRACK.csv [--start METRES] [--reverse] [--car f1|road] [--json]

TRACK.csv has a header (a leading # is fine) and one row a point, in metres and
in driving order. Columns: x, y, and optionally z (height) and either width or
the pair w_right, w_left (also w_tr_right_m, w_tr_left_m). The loop closes
itself. The first row is the start line unless --start moves it.

Speeds come from a point with a car's rough grip, power and drag, driven
along the centreline. Use them to compare corners and layouts, never as lap
time, homologation or run-off figures. Rule figures: FIA Appendix O 2026,
articles 7.2 to 7.7 and Supplement 2. Standard library only.
"""
import argparse
import csv
import json
import math
import sys

G = 9.81
STEP = 5.0            # metres between resampled points
CORNER_R = 350.0      # tighter than this counts as cornering
CORNER_DEG = 15.0     # and the corner must turn at least this far
STRAIGHT_R = 1200.0   # gentler than this counts as straight
# Rough cars. Grip in g is base + gain * v^2; drive in g; power in W/kg; drag * v^2.
CARS = {
    "f1": dict(lat=1.8, lat_v=0.00055, brk=1.6, brk_v=0.00042, drive=1.3, power=930.0, drag=0.00118),
    "road": dict(lat=1.1, lat_v=0.0, brk=1.0, brk_v=0.0, drive=0.6, power=230.0, drag=0.00045),
}

NAMES = {
    "x": ("x", "x_m"), "y": ("y", "y_m"), "z": ("z", "z_m", "height"),
    "w": ("width", "w", "width_m"),
    "r": ("w_right", "w_tr_right_m"), "l": ("w_left", "w_tr_left_m"),
}


def read(path):
    with open(path, newline="") as f:
        rows = [r for r in csv.reader(f) if r and any(c.strip() for c in r)]
    head = [c.strip().lstrip("#").strip().lower() for c in rows[0]]
    at = {k: next((head.index(n) for n in names if n in head), None)
          for k, names in NAMES.items()}
    if at["x"] is None or at["y"] is None:
        raise ValueError("the header needs x and y columns (metres)")
    pts = []
    for n, r in enumerate(rows[1:], 2):
        try:
            v = {k: float(r[i]) for k, i in at.items() if i is not None}
        except (ValueError, IndexError):
            raise ValueError(f"line {n}: not numbers in every named column")
        if not all(map(math.isfinite, v.values())):
            raise ValueError(f"line {n}: not a finite number")
        width = v.get("w")
        if width is None and "r" in v and "l" in v:
            width = v["r"] + v["l"]
        p = (v["x"], v["y"], v.get("z"), width)
        if not pts or math.dist(p[:2], pts[-1][:2]) > 1e-6:
            pts.append(p)
    if len(pts) > 1 and math.dist(pts[0][:2], pts[-1][:2]) < 1e-6:
        pts.pop()
    if len(pts) < 8:
        raise ValueError("fewer than 8 different points")
    return pts


def resample(pts, start=0.0):
    """Evenly spaced points round the closed loop, from `start` metres."""
    loop = pts + [pts[0]]
    s = [0.0]
    for a, b in zip(loop, loop[1:]):
        s.append(s[-1] + math.dist(a[:2], b[:2]))
    n = max(8, round(s[-1] / STEP))
    out, j = [], 0
    for d in sorted((start + i * s[-1] / n) % s[-1] for i in range(n)):
        while s[j + 1] < d:
            j += 1
        t = (d - s[j]) / (s[j + 1] - s[j])
        a, b = loop[j], loop[j + 1]
        out.append((d, tuple(None if p is None or q is None else p + t * (q - p)
                             for p, q in zip(a, b))))
    k = next(i for i, (d, _) in enumerate(out) if d >= start % s[-1] - 1e-6)
    return [p for _, p in out[k:] + out[:k]], s[-1]


def smooth(v, half):
    n = len(v)
    return [sum(v[(i + d) % n] for d in range(-half, half + 1)) / (2 * half + 1)
            for i in range(n)]


def curvature(p, step):
    """Signed 1/radius at each point; positive turns left."""
    n = len(p)
    head = [math.atan2(p[(i + 1) % n][1] - p[i][1], p[(i + 1) % n][0] - p[i][0])
            for i in range(n)]
    turn = [(head[i] - head[i - 1] + math.pi) % (2 * math.pi) - math.pi
            for i in range(n)]
    return [k / step for k in smooth(turn, 2)]


def speeds(k, slope, step, car="f1"):
    """Speed in m/s round a flying lap."""
    c = CARS[car]
    LAT, LAT_V, BRK, BRK_V = c["lat"], c["lat_v"], c["brk"], c["brk_v"]
    DRIVE, POWER, DRAG = c["drive"], c["power"], c["drag"]
    n = len(k)
    top = 100.0
    v = []
    for bend in k:
        room = abs(bend) / G - LAT_V
        v.append(min(top, math.sqrt(LAT / room)) if room > 0 else top)
    for _ in range(2):
        for i in range(2 * n):
            a, b = i % n, (i + 1) % n
            spare = max(0.0, 1 - (v[a] ** 2 * abs(k[a]) / G / (LAT + LAT_V * v[a] ** 2)) ** 2)
            pull = min(DRIVE * G * math.sqrt(spare), POWER / max(v[a], 5.0))
            acc = pull - DRAG * v[a] ** 2 - G * slope[a]
            v[b] = min(v[b], math.sqrt(max(25.0, v[a] ** 2 + 2 * acc * step)))
        for i in range(2 * n, 0, -1):
            a, b = (i - 1) % n, i % n
            spare = max(0.0, 1 - (v[b] ** 2 * abs(k[b]) / G / (LAT + LAT_V * v[b] ** 2)) ** 2)
            dec = (BRK + BRK_V * v[b] ** 2) * G * math.sqrt(spare) + DRAG * v[b] ** 2 + G * slope[a]
            v[a] = min(v[a], math.sqrt(v[b] ** 2 + 2 * max(dec, 0.5) * step))
    return v


def runs(flags):
    """(start, length) of each run of True round the loop."""
    n = len(flags)
    if all(flags):
        return [(0, n)]
    out = []
    for i in range(n):
        if flags[i] and not flags[i - 1]:
            m = 1
            while flags[(i + m) % n]:
                m += 1
            out.append((i, m))
    return out


def crossings(p):
    """Metres round the lap (both passes) wherever the centreline crosses itself."""
    n, cells, found = len(p), {}, []
    size = 4 * STEP

    def side(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i in range(n):
        a, b = p[i], p[(i + 1) % n]
        cx, cy = int(a[0] // size), int(a[1] // size)
        for gx in range(cx - 1, cx + 2):
            for gy in range(cy - 1, cy + 2):
                for j in cells.get((gx, gy), ()):
                    if min((i - j) % n, (j - i) % n) < 3:
                        continue
                    c, d = p[j], p[(j + 1) % n]
                    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                        found.append((j, i))
        cells.setdefault((cx, cy), []).append(i)
    return found


def least_gap(p, step):
    """Closest approach, centre to centre, of parts of the lap 300 m or more apart."""
    n, far, best = len(p), round(300 / step), (math.inf, 0, 0)
    for i in range(0, n, 2):
        for j in range(i + far, min(n, i + n - far + 1), 2):
            d = math.dist(p[i][:2], p[j][:2])
            if d < best[0]:
                best = (d, i, j)
    return best


def analyse(pts, start=0.0, car="f1"):
    p, length = resample(pts, start)
    n, step = len(p), length / len(p)
    k = curvature(p, step)
    has_z = p[0][2] is not None
    z = smooth([q[2] for q in p], 3) if has_z else [0.0] * n
    slope = [(z[(i + 1) % n] - z[i - 1]) / (2 * step) for i in range(n)]
    v = speeds(k, slope, step, car)
    has_w = p[0][3] is not None

    corners = []
    for sign in (1, -1):
        for i, m in runs([sign * c > 1 / CORNER_R for c in k]):
            deg = math.degrees(sum(abs(k[(i + d) % n]) for d in range(m)) * step)
            if deg >= CORNER_DEG:
                corners.append((i, m, sign, deg))
    corners.sort()

    straights = [(i, m) for i, m in runs([abs(c) < 1 / STRAIGHT_R for c in k]) if m * step >= 100]
    longest = max(straights, key=lambda r: r[1], default=(0, 0))

    lows = [min(((i + d) % n for d in range(m)), key=lambda a: v[a]) for i, m, _, _ in corners]
    table = []
    for num, (i, m, sign, deg) in enumerate(corners, 1):
        inside = [(i + d) % n for d in range(m)]
        slowest = min(inside, key=lambda a: v[a])
        # Highest speed since the previous corner's slowest point; braking
        # starts at its last moment, so ripples in the corner do not count.
        back = (slowest - lows[num - 2]) % n or n - 1
        d = min(range(back + 1), key=lambda b: (-round(v[(slowest - b) % n], 1), b))
        peak = (slowest - d) % n
        run, e = 0, (i - 1) % n
        while run < n and abs(k[e]) < 1 / CORNER_R:
            run, e = run + 1, (e - 1) % n
        drop = (v[peak] - v[slowest]) * 3.6
        table.append({
            "corner": num, "at_m": round(i * step), "way": "left" if sign > 0 else "right",
            "turns_deg": round(deg), "min_radius_m": round(1 / max(abs(k[a]) for a in inside)),
            "run_before_m": round(run * step), "from_kmh": round(v[peak] * 3.6),
            "to_kmh": round(v[slowest] * 3.6), "braking_m": round(d * step),
            "passing_candidate": drop >= 130 and run * step >= 350 and v[slowest] * 3.6 <= 160,
            **({"width_m": round(min(p[a][3] for a in inside), 1)} if has_w else {}),
        })

    out = {
        "car": car, "length_m": round(length), "corners": len(table),
        "left": sum(c["way"] == "left" for c in table),
        "right": sum(c["way"] == "right" for c in table),
        "direction": "anti-clockwise" if sum(k) > 0 else "clockwise",
        "longest_straight_m": round(longest[1] * step),
        "longest_straight_at_m": round(longest[0] * step),
        "rough_lap_s": round(sum(step / a for a in v), 1),
        "rough_top_kmh": round(max(v) * 3.6),
        "time_flat_out_or_fast_pct": round(100 * sum(step / a for a in v if a > 250 / 3.6)
                                           / sum(step / a for a in v)),
        "crossings_m": [[round(a * step), round(b * step)] for a, b in crossings(p)],
        "corner_table": table,
    }
    checks = []

    def check(name, ok, value, rule):
        checks.append({"check": name, "result": "not measured" if ok is None else "ok" if ok else "LOOK",
                       "value": value, "figure": rule})
    check("lap length", 3500 <= length <= 7000, f"{length:.0f} m",
          "3.5 km least for an F1 race, 7 km most advised for a new circuit")
    check("longest straight", longest[1] * step <= 2000, f"{longest[1] * step:.0f} m", "2 km most")
    first = next((c for c in corners if c[3] >= 45 and c[0] * step > 0
                  and 1 / max(abs(k[(c[0] + d) % n]) for d in range(c[1])) < 300), None)
    if first:
        check("start line to first corner", first[0] * step >= 250, f"{first[0] * step:.0f} m",
              "250 m preferred (corner: 45 degrees or more, radius under 300 m)")
    if has_w:
        w = [q[3] for q in p]
        lo = min(range(n), key=lambda a: w[a])
        check("least width", w[lo] >= 12, f"{w[lo]:.1f} m at {lo * step:.0f} m", "12 m on a new permanent circuit")
        end = first[0] + first[1] if first else round(300 / step)
        grid = min(w[a % n] for a in range(-round(180 / step), end))
        check("grid to exit of first corner, width", grid >= 15, f"{grid:.1f} m", "15 m")
        gap = max(1, round(20 / step))
        change = max(abs(w[(a + gap) % n] - w[a]) / (gap * step) * 20 for a in range(n))
        check("width change", change <= 1, f"{change:.1f} m in 20 m", "1 m in 20 m")
    else:
        check("widths", None, "no width column", "12 m, and 15 m from the grid to the first corner's exit")
    if has_z:
        on_grid = max(abs(slope[a]) for a in range(-round(180 / step), 1)) * 100
        check("grid gradient", on_grid <= 2, f"{on_grid:.1f}%", "2% most")
        out["height_range_m"] = round(max(z) - min(z), 1)
        out["climb_per_lap_m"] = round(sum(max(0.0, z[i] - z[i - 1]) for i in range(n)), 1)
        out["steepest_up_pct"] = round(max(slope) * 100, 1)
        out["steepest_down_pct"] = round(min(slope) * 100, 1)
        bend = [(slope[(i + 2) % n] - slope[i - 2]) / (4 * step) * v[i] ** 2 / G for i in range(n)]
        crest, dip = min(range(n), key=lambda a: bend[a]), max(range(n), key=lambda a: bend[a])
        out["lightest_crest_g"] = [round(bend[crest], 2), round(crest * step)]
        out["heaviest_dip_g"] = [round(bend[dip], 2), round(dip * step)]
    else:
        check("gradients", None, "no height column", "2% most on the grid")
    if out["crossings_m"]:
        check("crosses itself", False, f"{len(out['crossings_m'])} place(s)", "needs a bridge, or the line is wrong")
    gap, i, j = least_gap(p, step)
    if math.isfinite(gap):
        out["least_gap_m"] = [round(gap), round(i * step), round(j * step)]
    out["checks"] = checks
    return out


def report(r):
    print(f"{r['length_m']} m, {r['direction']}, {r['corners']} corners "
          f"({r['left']} left, {r['right']} right), longest straight {r['longest_straight_m']} m")
    print(f"rough {r['car']} model: lap {r['rough_lap_s']} s, top {r['rough_top_kmh']} km/h, "
          f"{r['time_flat_out_or_fast_pct']}% of the time above 250 km/h")
    if "height_range_m" in r:
        print(f"height range {r['height_range_m']} m, climb {r['climb_per_lap_m']} m a lap, "
              f"steepest +{r['steepest_up_pct']}% / {r['steepest_down_pct']}%, "
              f"lightest crest {r['lightest_crest_g'][0]} g at {r['lightest_crest_g'][1]} m, "
              f"heaviest dip +{r['heaviest_dip_g'][0]} g at {r['heaviest_dip_g'][1]} m")
    if "least_gap_m" in r and not r["crossings_m"]:
        print("closest two parts of the lap: {} m between centres, at {} m and {} m".format(*r["least_gap_m"]))
    print("\n  no  at m  way    deg  min R  run in   from    to  braking  width")
    for c in r["corner_table"]:
        print(f"{c['corner']:4} {c['at_m']:5}  {c['way']:5} {c['turns_deg']:4} {c['min_radius_m']:6} "
              f"{c['run_before_m']:7} {c['from_kmh']:6} {c['to_kmh']:5} {c['braking_m']:8} "
              f"{c.get('width_m', '-'):>6}{'  passing candidate' if c['passing_candidate'] else ''}")
    print()
    for c in r["checks"]:
        print(f"{c['result']:12} {c['check']}: {c['value']}  (figure: {c['figure']})")
    print("\nNot checked here: site boundary and no-go areas, steep braking, banking, drainage,\n"
          "run-off, barriers, sight lines, pit lane, surface.")


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("track")
    a.add_argument("--start", type=float, default=0.0, help="metres from the first row to the start line")
    a.add_argument("--reverse", action="store_true", help="drive the other way round")
    a.add_argument("--car", choices=sorted(CARS), default="f1", help="road: a quick track-day car")
    a.add_argument("--json", action="store_true")
    a = a.parse_args(argv)
    try:
        pts = read(a.track)
    except (OSError, ValueError, IndexError) as e:
        print(f"cannot use {a.track}: {e}", file=sys.stderr)
        return 2
    if a.reverse:
        pts = [pts[0]] + pts[:0:-1]
    r = analyse(pts, a.start, a.car)
    print(json.dumps(r, indent=1)) if a.json else report(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
