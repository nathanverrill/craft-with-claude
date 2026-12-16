"""Fit a circuit's F1 position frame (OpenF1 `location`) to the built circuit, and store it.

The world stays in real geography. This finds the one similarity (0.1 m units, y flipped,
a small turn, an offset) that carries F1's positions onto the circuit's committed centre line,
plus the height offset against the built track surface, and writes it to the circuit's
frame.json as "f1_frame" (read with bridge.f1frame.F1Frame). It doubles as a check of the
build: the residuals say how far the build sits from where the cars run.

Covered stretches (OSM tunnels on the line) are left out of the fit: F1's positions there are
off its own reference path (at Monaco they bulge up to 17 m outside the real tunnel).

    python3 app/generators/openf1_align.py <slug> <session_key> [<session_key> ...]

Needs the sessions' fastest laps cached first (openf1.py fetch-race). Reads the saved world
for heights. Writes app/out/openf1/<slug>_align.json; prints one line.
"""
import cmath
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
from bridge import geo  # noqa: E402

OUT = APP / "out" / "openf1"
CIRCUITS = APP / "generators" / "circuits"


def frame(slug):
    f = json.loads((CIRCUITS / slug / "frame.json").read_text())
    return f, geo.Frame(f["lat0"], f["lon0"], f["scale"], f["x0"], f["z0"], f["y0"], f["base"])


def to_xz(fr, lat, lon) -> complex:
    return complex(fr.x0 + (lon - fr.lon0) * fr.east / fr.scale,
                   fr.z0 - (lat - fr.lat0) * geo.M_PER_DEG / fr.scale)


def _max_gap(pts):
    return max(abs(pts[i + 1] - pts[i]) for i in range(-1, len(pts) - 1))


def centre_line(slug: str) -> list[complex]:
    """The lap as a closed polyline in world blocks: the build's own chain of OSM ways
    (`<slug>.lap.json`, each way turned to join the last), or `<slug>.lap_points.json`,
    whichever has no gaps (some lap_points files are stale; some way chains hold extra ways)."""
    _, fr = frame(slug)
    geo_dir = APP / "out" / "geo"
    cands = []
    lp = geo_dir / f"{slug}.lap_points.json"
    if lp.exists():
        cands.append([to_xz(fr, lat, lon) for lat, lon in json.loads(lp.read_text())])
    lj, osm = geo_dir / f"{slug}.lap.json", geo_dir / f"{slug}.osm.json"
    if lj.exists() and osm.exists():
        by = {f["id"]: f for f in json.loads(osm.read_text())["features"] if f["kind"] == "way"}
        pts = []
        for w in json.loads(lj.read_text()):
            if w not in by:
                continue
            P = [to_xz(fr, *q) for q in by[w]["points"]]
            if pts and abs(P[-1] - pts[-1]) < abs(P[0] - pts[-1]):
                P = P[::-1]
            pts += P
        if len(pts) > 10:
            cands.append(pts)
    return min(cands, key=_max_gap)


def resample(poly: list[complex], n: int, closed=True) -> list[complex]:
    p = poly + [poly[0]] if closed else poly
    seg = [abs(p[i + 1] - p[i]) for i in range(len(p) - 1)]
    total = sum(seg)
    out, i, acc = [], 0, 0.0
    for k in range(n):
        t = total * k / n
        while i < len(seg) - 1 and acc + seg[i] < t:
            acc += seg[i]
            i += 1
        u = (t - acc) / seg[i] if seg[i] else 0
        out.append(p[i] + (p[i + 1] - p[i]) * u)
    return out


def fit(src, dst):
    """Least-squares similarity dst ~ a*src + b (complex a = scale x rotation)."""
    ms, md = sum(src) / len(src), sum(dst) / len(dst)
    a = sum((d - md) * (s - ms).conjugate() for s, d in zip(src, dst)) / sum(abs(s - ms) ** 2 for s in src)
    return a, md - a * ms


class Grid:
    """Nearest point on a dense polyline, by 8-block buckets."""

    def __init__(self, pts):
        self.pts, self.g = pts, {}
        for i, p in enumerate(pts):
            self.g.setdefault((int(p.real // 8), int(p.imag // 8)), []).append(i)

    def nearest(self, p):
        gx, gz = int(p.real // 8), int(p.imag // 8)
        for r in (1, 3, 8, 30):
            c = [i for dx in range(-r, r + 1) for dz in range(-r, r + 1) for i in self.g.get((gx + dx, gz + dz), [])]
            if c:
                i = min(c, key=lambda k: abs(self.pts[k] - p))
                return abs(self.pts[i] - p), i
        return 1e9, 0


def covered_mask(slug, dense):
    """True where the centre line runs through an OSM tunnel (or covered way)."""
    _, fr = frame(slug)
    osm = APP / "out" / "geo" / f"{slug}.osm.json"
    covered = [False] * len(dense)
    if not osm.exists():
        return covered
    grid = Grid(dense)
    for ft in json.loads(osm.read_text())["features"]:
        t = ft.get("tags") or {}
        if ft["kind"] != "way" or not ({"highway", "raceway"} & set(t)):
            continue
        if t.get("tunnel") not in ("yes", "building_passage") and t.get("covered") != "yes":
            continue
        P = [to_xz(fr, *p) for p in ft["points"]]
        for a, b in zip(P, P[1:]):
            n = max(1, int(abs(b - a)))
            for k in range(n + 1):
                d, i = grid.nearest(a + (b - a) * k / n)
                if d < 6:
                    covered[i] = True
    # widen each covered stretch by 60 m each way: F1's path leaves the real line before the portal
    n = len(covered)
    hit = [i for i, v in enumerate(covered) if v]
    for i in hit:
        for k in range(-60, 61):
            covered[(i + k) % n] = True
    return covered


def load_traces(sessions):
    traces = []
    for s in sessions:
        for f in sorted(OUT.glob(f"location_*session_key-{s}*.json")):
            rows = json.loads(f.read_text())
            if len(rows) >= 50:
                traces.append((s, rows[0]["driver_number"], rows))
    return traces


def coarse(rows, ref):
    N = len(ref)
    base = resample([complex(r["x"], r["y"]) for r in rows], N)
    best = None
    for flip in (False, True):
        b = [s.conjugate() for s in base] if flip else base
        for rev in (False, True):
            bb = b[::-1] if rev else b
            for k in range(0, N, 3):
                src = bb[k:] + bb[:k]
                a, c = fit(src, ref)
                err = sum(abs(a * s + c - r) ** 2 for s, r in zip(src, ref))
                if best is None or err < best[0]:
                    best = (err, flip, a, c)
    return best[1:]


def main(slug, sessions):
    line = centre_line(slug)
    length = sum(abs(line[i + 1] - line[i]) for i in range(len(line) - 1))
    dense = resample(line, int(length))
    grid = Grid(dense)
    cov = covered_mask(slug, dense)
    traces = load_traces(sessions)
    if not traces:
        raise SystemExit(f"no cached location data for sessions {sessions}: run openf1.py fetch-race first")
    flip, a, c = coarse(traces[0][2], resample(line, 600))
    conv = (lambda r: complex(r["x"], -r["y"])) if flip else (lambda r: complex(r["x"], r["y"]))
    pts = [conv(r) for _, _, rows in traces for r in rows]
    for _ in range(6):
        pairs = []
        for p in pts[::2]:
            d, i = grid.nearest(a * p + c)
            if not cov[i] and d < 40:
                pairs.append((p, dense[i]))
        a, c = fit([p for p, _ in pairs], [q for _, q in pairs])

    # heights: built track surface (top solid block) along open stretches of the line,
    # read from the saved world by `bridge column`, which knows where the world is
    idx = [i for i in range(0, len(dense), 15) if not cov[i]]
    surf = {}
    for k in range(0, len(idx), 150):
        chunk = idx[k:k + 150]
        args = [str(v) for i in chunk for v in (round(dense[i].real), round(dense[i].imag))]
        out = subprocess.run([sys.executable, "-m", "bridge", "column", *args, "--top", "330", "--bottom", "0"],
                             cwd=APP.parent, env={**os.environ, "PYTHONPATH": str(APP)},
                             capture_output=True, text=True).stdout.splitlines()
        lines = [ln for ln in out if re.match(r"^-?\d+ -?\d+: ", ln)]
        for i, ln in zip(chunk, lines):
            runs = ln.split(": ", 1)[1].split("; ")
            for r in runs:
                rng, name = r.split(" ", 1)
                if name not in ("air", "cave_air", "void_air", "light"):
                    surf[i] = int(rng.split("-")[0])
                    break
    offs, per_car, worst = [], {}, []
    s = abs(a)
    for sess, drv, rows in traces:
        ds = []
        for r in rows:
            w = a * conv(r) + c
            d, i = grid.nearest(w)
            if cov[i]:
                continue
            ds.append(d)
            worst.append((d, sess, drv, round(w.real), round(w.imag)))
            j = (i // 15) * 15
            if surf.get(j) is not None and d < 6:
                offs.append(surf[j] - r["z"] * s)
        ds.sort()
        if ds:
            per_car[f"{sess}/{drv}"] = {"median": round(ds[len(ds) // 2], 2), "p95": round(ds[int(len(ds) * .95)], 2),
                                        "max": round(ds[-1], 1)}
    offs.sort()
    if not offs:
        raise SystemExit(f"{slug}: no track heights read from the saved world")
    h = offs[len(offs) // 2]
    hres = sorted(abs(o - h) for o in offs)
    meds = sorted(v["median"] for v in per_car.values())
    f1 = {"a": [a.real, a.imag], "b": [c.real, c.imag], "flip_y": flip, "height_offset": round(h, 2),
          "units_per_metre": round(1 / s, 3), "rotation_deg": round(math.degrees(cmath.phase(a)), 3),
          "fitted_from_sessions": sessions, "cars": len(traces),
          "residual_m": {"median": meds[len(meds) // 2], "p95": sorted(x["p95"] for x in per_car.values())[len(meds) // 2],
                         "height_median": round(hres[len(hres) // 2], 2), "height_p95": round(hres[int(len(hres) * .95)], 2)},
          "covered_left_out_m": sum(cov),
          "source": "OpenF1 (openf1.org), CC BY-NC-SA 4.0; positions are F1's reference path, not each car's line"}
    for p in (CIRCUITS / slug / "frame.json", APP / "builds" / slug / "frame.json"):
        if p.exists():
            d = json.loads(p.read_text())
            d["f1_frame"] = f1
            p.write_text(json.dumps(d, indent=1) + "\n")
    worst.sort(reverse=True)
    report = {"f1_frame": f1, "cars": per_car,
              "worst_open_points": [{"dist": round(w[0], 1), "session": w[1], "driver": w[2], "x": w[3], "z": w[4]} for w in worst[:30]]}
    (OUT / f"{slug}_align.json").write_text(json.dumps(report, indent=1))
    print(f"{slug}: f1_frame saved; {len(traces)} cars from {len(sessions)} races; turn {f1['rotation_deg']}°, "
          f"{f1['units_per_metre']} units/m; off the line median {f1['residual_m']['median']} m, height median "
          f"{f1['residual_m']['height_median']} m; {sum(cov)} m covered left out; worst open {report['worst_open_points'][0]['dist']} m")


if __name__ == "__main__":
    main(sys.argv[1], [int(x) for x in sys.argv[2:]])
