#!/usr/bin/env python3
"""Check circuit outlines in GeoJSON (longitude, latitude). No network, no libraries.

    check_outline.py FILE.geojson [--direction cw|ccw] [--length METRES]

Exit code 1 if there is a fault. Lengths are good to about 0.01% at circuit size.
"""
import argparse
import json
import math
import sys

A, E2 = 6378137.0, 0.00669437999014


def metres(points):
    """East and north in metres from the first point, on the WGS 84 ellipsoid."""
    lon0, lat0 = points[0][:2]
    phi = math.radians(sum(p[1] for p in points) / len(points))
    w = 1 - E2 * math.sin(phi) ** 2
    east = math.radians(A / math.sqrt(w) * math.cos(phi))
    north = math.radians(A * (1 - E2) / w ** 1.5)
    return [((p[0] - lon0) * east, (p[1] - lat0) * north) for p in points]


def side(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def crossings(xy):
    """How often the closed line crosses itself."""
    legs = list(zip(xy, xy[1:]))
    n = 0
    for i, (a, b) in enumerate(legs):
        for c, d in legs[i + 2:]:
            if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
                n += 1
    return n


def measure(points):
    xy = metres(points)
    closed = xy[0] == xy[-1]
    gap = math.dist(xy[0], xy[-1])
    if not closed:
        xy = xy + [xy[0]]
    legs = [math.dist(a, b) for a, b in zip(xy, xy[1:])]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(xy, xy[1:])) / 2
    crossed = crossings(xy)
    return {"points": len(points), "closed": closed, "gap": gap, "length": sum(legs),
            "longest": max(legs), "repeats": sum(1 for d in legs if d < 0.01),
            "crossings": crossed,
            "direction": None if crossed else ("ccw" if area > 0 else "cw")}


def check(points, stated=None, direction=None):
    """(measures, faults)"""
    if any(abs(p[1]) > 90 for p in points):
        return {}, ["latitude above 90: longitude and latitude are exchanged"]
    if len(points) < 4:
        return {}, ["fewer than four points"]
    m, faults = measure(points), []
    if not m["closed"]:
        faults.append(f"not closed: {m['gap']:.0f} m between last and first point")
    if m["repeats"]:
        faults.append(f"{m['repeats']} repeated points")
    if stated and abs(m["length"] / stated - 1) > 0.005:
        faults.append(f"drawn {m['length']:.0f} m, stated {stated:.0f} m "
                      f"({100 * (m['length'] / stated - 1):+.1f}%): another layout, or cut corners?")
    if direction and m["direction"] is None:
        faults.append("the line crosses itself: check the direction by known corners")
    elif direction and direction != m["direction"]:
        faults.append(f"runs {m['direction']}, raced {direction}: turn the points round")
    return m, faults


def lines(data):
    features = data["features"] if data["type"] == "FeatureCollection" else [data]
    for f in features:
        if f["geometry"]["type"] == "LineString":
            yield f.get("properties") or {}, f["geometry"]["coordinates"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--direction", choices=("cw", "ccw"), help="racing direction, from a source on the circuit")
    ap.add_argument("--length", type=float, help="length of the layout wanted; else the file's own")
    a = ap.parse_args(argv)
    with open(a.file, encoding="utf-8") as file:
        found = list(lines(json.load(file)))
    bad = 0
    for props, points in found:
        m, faults = check(points, a.length or props.get("length"), a.direction)
        name = props.get("id") or props.get("Name") or "line"
        if m:
            print(f"{name}: {m['points']} points, {m['length']:.0f} m, "
                  f"{m['direction'] or 'crosses itself'}, longest side {m['longest']:.0f} m")
        for f in faults:
            print("  FAULT", f)
        bad += bool(faults)
    if not found:
        print("no LineString in the file")
    return 1 if bad or not found else 0


if __name__ == "__main__":
    sys.exit(main())
