#!/usr/bin/env python3
"""Is a saved OpenF1 reply whole, and how fine is it?

  check_openf1.py stream FILE...      location or car_data replies: rate, gaps, zeros, repeats
  check_openf1.py laps FILE...        laps replies: missing laps, null starts, sector sums, start time doubt
  check_openf1.py pair LOCATION CAR   the same car and time: position units a metre, and the delay between the two

Standard library only. Reads saved JSON; asks the service for nothing.
"""
import argparse
import json
import math
import statistics as st
import sys
from collections import defaultdict
from datetime import datetime


def load(path):
    with open(path) as f:
        rows = json.load(f)
    if not isinstance(rows, list):  # an error or "no results" reply is an object
        raise SystemExit(f"{path}: not a list of rows, but {str(rows)[:120]}")
    return rows


def when(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp()


def stream(rows, long_gap=0.6):
    """One entry a driver: samples a second, gaps, repeats, rows with no position."""
    cars = defaultdict(list)
    for r in rows:
        cars[r["driver_number"]].append(r)
    out = {}
    for car, rs in sorted(cars.items()):
        t = sorted(when(r["date"]) for r in rs)
        gaps = [b - a for a, b in zip(t, t[1:])]
        zero = sum(1 for r in rs if "x" in r and not (r["x"] or r["y"] or r["z"]))
        out[car] = {"rows": len(rs), "seconds": round(t[-1] - t[0], 1),
                    "rate": round((len(t) - 1) / (t[-1] - t[0]), 2) if t[-1] > t[0] else None,
                    "longest_gap": round(max(gaps), 2) if gaps else None,
                    "gaps_over": sum(g > long_gap for g in gaps),
                    "repeats": len(t) - len(set(t)), "no_position": zero}
    return out


def laps(rows):
    by = defaultdict(dict)
    for r in rows:
        by[r["driver_number"]][r["lap_number"]] = r
    missing, no_start, no_time, sums, doubt = {}, 0, 0, [], []
    for car, ls in sorted(by.items()):
        gone = sorted(set(range(1, max(ls) + 1)) - set(ls))
        if gone:
            missing[car] = gone
        for n, r in ls.items():
            no_start += r["date_start"] is None
            no_time += r["lap_duration"] is None
            parts = [r.get(f"duration_sector_{i}") for i in (1, 2, 3)]
            if r["lap_duration"] and all(parts) and abs(sum(parts) - r["lap_duration"]) > 0.0015:
                sums.append((car, n))
            nxt = ls.get(n + 1)
            if nxt and r["date_start"] and nxt["date_start"] and r["lap_duration"]:
                doubt.append(abs(when(nxt["date_start"]) - when(r["date_start"]) - r["lap_duration"]))
    doubt.sort()
    return {"cars": len(by), "laps": len(rows), "missing": missing, "missing_count": sum(map(len, missing.values())),
            "no_start": no_start, "no_time": no_time, "sector_sum_wrong": sums,
            "start_doubt_95": round(doubt[int(0.95 * (len(doubt) - 1))], 3) if doubt else None}


def at(ts, vs, t):
    """Value at time t by straight line; None outside the samples."""
    lo, hi = 0, len(ts) - 1
    if not ts[0] <= t <= ts[-1]:
        return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if ts[mid] <= t else (lo, mid)
    return vs[lo] + (vs[hi] - vs[lo]) * (t - ts[lo]) / (ts[hi] - ts[lo])


def pair(loc, car, most=1.5, step=0.05):
    """Units a metre, and how much later (s) the position stream runs than the speed stream.

    The way along the positions is set against the distance the speeds add up to, for each trial delay; the
    delay that leaves the least behind wins. Distances are used, not step by step speeds, because the times
    of single positions jitter. Needs a lap with real braking: at steady speed any delay fits."""
    if len({r["driver_number"] for r in loc} | {r["driver_number"] for r in car}) != 1:
        raise SystemExit("pair needs one and the same car in both files")
    loc, car = sorted(loc, key=lambda r: when(r["date"])), sorted(car, key=lambda r: when(r["date"]))
    ct, cd = [when(r["date"]) for r in car], [0.0]
    for a, b in zip(car, car[1:]):
        cd.append(cd[-1] + (a["speed"] + b["speed"]) / 7.2 * (when(b["date"]) - when(a["date"])))
    lt, way = [when(r["date"]) for r in loc], [0.0]
    for a, b in zip(loc, loc[1:]):
        way.append(way[-1] + math.dist((a["x"], a["y"], a["z"]), (b["x"], b["y"], b["z"])))
    best = None
    for k in range(-round(most / step), round(most / step) + 1):
        pts = [(d, w) for t, w in zip(lt, way) if (d := at(ct, cd, t - k * step)) is not None]
        if len(pts) < 100:
            continue
        md, mw = st.fmean(d for d, _ in pts), st.fmean(w for _, w in pts)
        among = sum((d - md) ** 2 for d, _ in pts)
        scale = sum((d - md) * (w - mw) for d, w in pts) / among if among else 0
        if scale <= 0:
            continue
        left = math.sqrt(sum(((w - mw) / scale - (d - md)) ** 2 for d, w in pts) / len(pts))
        if best is None or left < best["left_m"]:
            best = {"units_a_metre": round(scale, 2), "delay": round(k * step, 2), "left_m": left, "samples": len(pts)}
    if best is None:
        raise SystemExit("too few samples in common")
    best["left_m"] = round(best["left_m"], 1)
    best["sure"] = abs(best["delay"]) < most - step / 2
    return best


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for name in ("stream", "laps"):
        s.add_parser(name).add_argument("files", nargs="+")
    q = s.add_parser("pair")
    q.add_argument("location")
    q.add_argument("car")
    a = p.parse_args(argv)
    if a.cmd == "pair":
        r = pair(load(a.location), load(a.car))
        print(f"{r['units_a_metre']} position units a metre; positions run {r['delay']:+} s against the speeds; "
              f"left over {r['left_m']} m along the track, {r['samples']} samples"
              + ("" if r["sure"] else "; the delay is at the end of the search, do not trust it"))
        return 0
    for f in a.files:
        rows = load(f)
        if not rows:
            print(f"{f}: no rows")
        elif a.cmd == "stream":
            for car, r in stream(rows).items():
                print(f"car {car}: {r['rows']} rows in {r['seconds']} s, {r['rate']} a second, longest gap {r['longest_gap']} s, "
                      f"{r['gaps_over']} gaps over 0.6 s, {r['repeats']} repeated times, {r['no_position']} without a position")
        else:
            r = laps(rows)
            print(f"{r['cars']} cars, {r['laps']} laps, {r['missing_count']} missing, {r['no_start']} without a start, "
                  f"{r['no_time']} without a time, {len(r['sector_sum_wrong'])} whose sectors do not add up, "
                  f"starts good to {r['start_doubt_95']} s (95%)")
            for car, gone in r["missing"].items():
                print(f"  car {car} lacks {', '.join(map(str, gone))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
