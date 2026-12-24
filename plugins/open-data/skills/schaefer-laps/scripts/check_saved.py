#!/usr/bin/env python3
"""Check timing data that is already saved, against itself. Reads files only.

  check_saved.py laps LAPS.csv
      which laps pass FastF1's published 'accurate' tests, and why the others fail
  check_saved.py line LAPS.csv POS.csv [--driver N] [--unit 10]
      where was the car each time a lap began? It should be one place
  check_saved.py distance LAPS.csv CAR.csv [--driver N] [--length METRES]
      speed added up over each lap, from the raw samples, against the lap length

LAPS has FastF1's column names (DriverNumber, LapNumber, LapStartTime, Time, LapTime,
Sector1Time.., PitInTime, PitOutTime, TrackStatus, FastF1Generated). POS has SessionTime,
X, Y; CAR has SessionTime, Speed (km/h); both may have DriverNumber. CSV, or a JSON list of
rows. Times are seconds, H:M:S or '0 days 00:01:20.123'. Use raw streams, not merged ones:
rows whose Source marks them as made up, or as the other stream's, are left out.
"""
import argparse
import csv
import json
import math
import re
from collections import Counter, defaultdict

import numpy as np

TOL = 0.0035  # the published 3 ms, and room for rounding
EMPTY = {"", "nat", "nan", "none", "null"}


def seconds(v):
    """Seconds as a float, or None where there is no value."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v) if math.isfinite(v) else None
    s = str(v).strip()
    if s.lower() in EMPTY:
        return None
    m = re.fullmatch(r"(?:(-?\d+) days?,? ?\+?)?(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)", s)
    if m:
        d, h, mi, se = m.groups()
        return int(d or 0) * 86400 + int(h or 0) * 3600 + int(mi) * 60 + float(se)
    return float(s)  # a date or other text stops the run: better than a wrong time


def load(path):
    with open(path, newline="") as f:
        rows = json.load(f) if path.endswith(".json") else list(csv.DictReader(f))
    if not isinstance(rows, list) or not rows:
        raise SystemExit(f"{path}: no rows")
    return rows


def key(v):
    """'16', 16 and 16.0 are the same car."""
    return re.sub(r"\.0+$", "", str(v))


def cars(rows):
    out = defaultdict(list)
    for r in rows:
        out[key(r.get("DriverNumber", ""))].append(r)
    return out


def status(v):
    s = "" if v is None else key(v)
    return "" if s.lower() in EMPTY else s


def lap_faults(rows):
    """{(car, lap): [reasons]}; an empty list is a lap that passes every test."""
    out = {}
    for car, rs in cars(rows).items():
        prev = None
        for r in sorted(rs, key=lambda r: float(r["LapNumber"])):
            why = []
            lap, end = seconds(r.get("LapTime")), seconds(r.get("Time"))
            parts = [seconds(r.get(f"Sector{i}Time")) for i in (1, 2, 3)]
            if seconds(r.get("PitInTime")) is not None:
                why.append("in lap")
            if seconds(r.get("PitOutTime")) is not None:
                why.append("out lap")
            if str(r.get("FastF1Generated", "")).lower() in ("true", "1"):
                why.append("made up by FastF1")
            if status(r.get("TrackStatus")) not in ("1", "2", "12", "21"):
                why.append("not green or yellow")
            if lap is None or None in parts:
                why.append("a time is missing")
            elif abs(sum(parts) - lap) > TOL:
                why.append("sectors do not add up")
            if prev is not None:
                if status(prev.get("TrackStatus")) == "4":
                    why.append("after safety car")
                before = seconds(prev.get("Time"))
                if None not in (before, end, lap) and abs(end - before - lap) > TOL:
                    why.append("does not join the lap before")
            out[car, int(float(r["LapNumber"]))] = why
            prev = r
    return out


def stream(rows, own, cols):
    """Sorted times and values of one stream, only rows that are really its own."""
    keep = []
    for r in rows:
        if r.get("Source") not in (None, "", own):
            continue
        t, v = seconds(r.get("SessionTime")), [seconds(r.get(c)) for c in cols]
        if t is None or None in v or (own == "pos" and not any(v)):
            continue  # 0, 0 is 'no position', not a place
        keep.append((t, *v))
    a = np.array(sorted(set(keep)), float).reshape(-1, 1 + len(cols))
    if not len(a):
        raise SystemExit(f"no raw '{own}' rows for this car")
    return a[np.unique(a[:, 0], return_index=True)[1]]


def good_laps(rows, car):
    ok = lap_faults(rows)
    out = []
    for r in cars(rows)[car]:
        n = int(float(r["LapNumber"]))
        a, b = seconds(r.get("LapStartTime")), seconds(r.get("Time"))
        if not ok[car, n] and a is not None and b is not None:
            out.append((n, a, b))
    return sorted(out)


def covered(t, when, gap):
    """Is there a sample within `gap` seconds on both sides of `when`?"""
    i = np.searchsorted(t, when)
    return 0 < i < len(t) and t[i] - t[i - 1] <= gap


def line_spread(pos, starts, unit=10.0, reach=1.5, step=0.05, gap=0.6):
    """Spread in metres of the place where laps begin, for a range of clock offsets."""
    t = pos[:, 0]
    starts = [s for s in starts if all(covered(t, s + o, gap) for o in (-reach, 0, reach))]
    if len(starts) < 3:
        raise SystemExit("needs at least 3 good laps with positions round the line")
    res = []
    for o in np.arange(-reach, reach + step / 2, step):
        x, y = (np.interp(np.array(starts) + o, t, pos[:, i]) / unit for i in (1, 2))
        res.append((round(float(o), 3), float(np.sqrt(np.mean((x - x.mean())**2 + (y - y.mean())**2)))))
    return len(starts), res


def lap_metres(car, a, b, gap=1.0):
    """Metres driven from a to b; None where the samples have a hole."""
    t, v = car[:, 0], car[:, 1] / 3.6
    inside = (t > a) & (t < b)
    if not (covered(t, a, gap) and covered(t, b, gap)):
        return None
    tt = np.concatenate([[a], t[inside], [b]])
    if np.diff(tt).max() > gap:
        return None
    vv = np.concatenate([[np.interp(a, t, v)], v[inside], [np.interp(b, t, v)]])
    return float(np.sum((vv[1:] + vv[:-1]) / 2 * np.diff(tt)))


def pick(laps, wanted):
    have = cars(laps)
    if wanted is None and len(have) == 1:
        return next(iter(have))
    if wanted is None or key(wanted) not in have:
        raise SystemExit("choose --driver from: " + ", ".join(sorted(have)))
    return key(wanted)


def of_car(rows, car):
    return [r for r in rows if "DriverNumber" not in r or key(r["DriverNumber"]) == car]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("what", choices=["laps", "line", "distance"])
    p.add_argument("laps")
    p.add_argument("stream", nargs="?")
    p.add_argument("--driver")
    p.add_argument("--unit", type=float, default=10.0, help="position units in a metre")
    p.add_argument("--length", type=float, help="official lap length in metres")
    a = p.parse_args(argv)
    laps = load(a.laps)
    if a.what == "laps":
        f = lap_faults(laps)
        print(f"{sum(not w for w in f.values())} of {len(f)} laps pass")
        for why, n in Counter(w for ws in f.values() for w in ws).most_common():
            print(f"  {n:5d}  {why}")
        return
    if not a.stream:
        p.error("needs a second file")
    car = pick(laps, a.driver)
    rows, good = of_car(load(a.stream), car), good_laps(laps, car)
    if a.what == "line":
        n, res = line_spread(stream(rows, "pos", ["X", "Y"]), [s for _, s, _ in good], a.unit)
        now = min(res, key=lambda r: abs(r[0]))[1]
        low = min(r[1] for r in res)
        flat = [o for o, s in res if s <= low * 1.25 + 0.1]
        print(f"car {car}, {n} laps: places at the line spread {now:.1f} m as saved; least {low:.1f} m")
        print(f"offsets nearly as good as the best: {flat[0]:+.2f} to {flat[-1]:+.2f} s"
              + ("  - too wide to correct a clock by" if flat[-1] - flat[0] > 0.2 else ""))
        return
    data = stream(rows, "car", ["Speed"])
    got = [(n, lap_metres(data, s, e)) for n, s, e in good]
    m = np.array([d for _, d in got if d is not None])
    if not len(m):
        raise SystemExit("no good lap without a hole in the speeds")
    print(f"car {car}, {len(m)} laps ({len(got) - len(m)} left out for holes): "
          f"middle {np.median(m):.0f} m, from {m.min():.0f} to {m.max():.0f}")
    if a.length:
        e = m - a.length
        print(f"against {a.length:.0f} m: middle {np.median(e):+.0f} m a lap, worst {e[np.argmax(abs(e))]:+.0f}; "
              f"added up over these laps {e.sum():+.0f} m")


if __name__ == "__main__":
    main()
