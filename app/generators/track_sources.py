"""Compare each circuit's built centre line with independent sources, in world blocks.

Sources (all fetched into gitignored app/out/sources/ and app/out/openf1/):
  f1     F1's position line (openf1 reference CSV; through the circuit's f1_frame)
  mv     MultiViewer's track outline (F1 position units, through the same f1_frame)
  tum    TUMFTM racetrack-database centre line (local metres, fitted to ours by a similarity
         transform; LGPL-3.0); also gives track widths
  bac    bacinger/f1-circuits GeoJSON (latitude/longitude, coarse; MIT)
Families: f1 and mv both come from F1's own position data, so they count as one family when
sources are said to agree.

For every metre of our lap it records each source's signed offset (+ left of travel) and
flags stretches where at least two independent families agree that the track is elsewhere:
both more than FLAG_M off on the same side, within AGREE_M of each other, for at least
MIN_RUN_M. Nothing is changed in the world; flags are for a person to judge.

Run from the repo root: PYTHONPATH=app python3 app/generators/track_sources.py [slug ...]
Writes app/out/sources/compare/<slug>.json and prints one line per circuit.

A flagged stretch is corrected, when a person judges the sources right, with
generators/openf1_reroute.py (the cars' own path through it).
"""
from __future__ import annotations

import csv
import json
import statistics
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge import reroute  # noqa: E402
from bridge.f1frame import F1Frame  # noqa: E402
from openf1_align import CIRCUITS, Grid, centre_line, coarse, fit, frame, resample, to_xz  # noqa: E402

SRC = APP / "out" / "sources"
OUT = SRC / "compare"
FLAG_M = 6.0
AGREE_M = 4.0
MIN_RUN_M = 30
TUM = {"albert_park": "Melbourne", "bahrain": "Sakhir", "cota": "Austin", "hungaroring": "Budapest",
       "interlagos": "SaoPaulo", "mexico_city": "MexicoCity", "montreal": "Montreal", "monza": "Monza",
       "red_bull_ring": "Spielberg", "shanghai": "Shanghai", "silverstone": "Silverstone", "spa": "Spa",
       "suzuka": "Suzuka", "yas_marina": "YasMarina"}
BAC = {"albert_park": "au-1953", "bahrain": "bh-2002", "baku": "az-2016", "cota": "us-2012",
       "hungaroring": "hu-1986", "interlagos": "br-1940", "istanbul_park": "tr-2005", "jeddah": "sa-2021",
       "las_vegas": "us-2023", "lusail": "qa-2004", "madring": "es-2026", "marina_bay": "sg-2008",
       "mexico_city": "mx-1962", "miami": "us-2022", "monaco": "mc-1929", "montreal": "ca-1978",
       "monza": "it-1922", "portimao": "pt-2008", "red_bull_ring": "at-1969", "shanghai": "cn-2004",
       "silverstone": "gb-1948", "spa": "be-1925", "suzuka": "jp-1962", "yas_marina": "ae-2009"}
FAMILY = {"f1": "F1", "mv": "F1", "tum": "TUM", "bac": "BAC"}


def ours(slug):
    _, fr = frame(slug)
    line = centre_line(slug)
    pts = reroute.splice([(p.real, p.imag) for p in line], slug)
    line = [complex(*p) for p in pts]
    n = int(sum(abs(line[i + 1] - line[i]) for i in range(len(line) - 1)) + abs(line[0] - line[-1]))
    return resample(line, n)


def src_f1(slug):
    p = APP / "out" / "openf1" / "reference" / f"{slug}.line.csv"
    if not p.exists():
        return None
    return [complex(float(r["x"]), float(r["z"])) for r in csv.DictReader(open(p))]


def _f1frame(slug):
    f = json.loads((CIRCUITS / slug / "frame.json").read_text())
    return F1Frame.from_dict(f["f1_frame"]) if "f1_frame" in f else None


def src_mv(slug):
    p = SRC / "multiviewer" / f"{slug}.json"
    ff = _f1frame(slug)
    if not p.exists() or not ff:
        return None
    d = json.loads(p.read_text())
    return [complex(*ff.to_world(x, y)[::2]) for x, y in zip(d["x"], d["y"])]


def src_bac(slug):
    if slug not in BAC:
        return None
    p = next((SRC / "bacinger").glob(f"*/circuits/{BAC[slug]}.geojson"), None)
    if not p:
        return None
    _, fr = frame(slug)
    g = json.loads(p.read_text())
    geom = g["features"][0]["geometry"] if "features" in g else g["geometry"]
    return [to_xz(fr, lat, lon) for lon, lat in geom["coordinates"]]


def src_tum(slug, line, grid):
    if slug not in TUM:
        return None, None
    p = next((SRC / "tumftm").glob(f"*/tracks/{TUM[slug]}.csv"), None)
    if not p:
        return None, None
    rows = [r for r in csv.reader(open(p)) if r and not r[0].startswith("#")]
    loc = [complex(float(r[0]), float(r[1])) for r in rows]
    widths = [(float(r[2]), float(r[3])) for r in rows]
    ref = resample(line, 600)
    flip, a, b = coarse([{"x": q.real, "y": q.imag} for q in loc], ref)
    src = [q.conjugate() if flip else q for q in loc]
    for _ in range(6):
        pairs = [(s, line[grid.nearest(a * s + b)[1]]) for s in src]
        near = [(s, t) for s, t in pairs if abs(a * s + b - t) < 30]
        if len(near) < 20:
            break
        a, b = fit([s for s, _ in near], [t for _, t in near])
    return [a * s + b for s in src], {"widths_m": widths, "scale": abs(a)}


def offsets(line, other):
    dense = resample(other, max(200, int(sum(abs(other[i + 1] - other[i]) for i in range(len(other) - 1)))))
    g = Grid(dense)
    n = len(line)
    out = []
    for i, p in enumerate(line):
        d, j = g.nearest(p)
        t = line[(i + 1) % n] - line[i - 1]
        side = 1 if ((dense[j] - p) * t.conjugate()).imag < 0 else -1   # + to the left of travel (x east, z south)
        out.append(round(d * side, 2))
    return out


def flags(line, offs):
    n = len(line)
    fam = {}
    for k, v in offs.items():
        fam.setdefault(FAMILY[k], []).append(v)
    bad = []
    for i in range(n):
        votes = []
        for f, lists in fam.items():
            vals = [v[i] for v in lists]
            far = [x for x in vals if abs(x) > FLAG_M]
            if far and len(far) == len(vals):
                votes.append(statistics.median(far))
        ok = False
        if len(votes) >= 2:
            for x in votes:
                agree = [y for y in votes if abs(y - x) <= AGREE_M and (y > 0) == (x > 0)]
                if len({1 for _ in agree}) and len(agree) >= 2:
                    ok = True
        bad.append(ok)
    runs, i = [], 0
    while i < n:
        if bad[i]:
            j = i
            while j + 1 < n and bad[j + 1]:
                j += 1
            if j - i + 1 >= MIN_RUN_M:
                seg = {k: statistics.median(v[i:j + 1]) for k, v in offs.items()}
                runs.append({"from_m": i, "to_m": j, "median_offsets_m": {k: round(x, 1) for k, x in seg.items()}})
            i = j + 1
        else:
            i += 1
    return runs


def main(slugs):
    OUT.mkdir(parents=True, exist_ok=True)
    lines = []
    for slug in slugs:
        line = ours(slug)
        grid = Grid(line)
        srcs = {"f1": src_f1(slug), "mv": src_mv(slug), "bac": src_bac(slug)}
        tum, extra = src_tum(slug, line, grid)
        srcs["tum"] = tum
        offs = {k: offsets(line, v) for k, v in srcs.items() if v}
        summ = {k: {"median_m": round(statistics.median(abs(x) for x in v), 1),
                    "p95_m": round(sorted(abs(x) for x in v)[int(0.95 * len(v))], 1)} for k, v in offs.items()}
        runs = flags(line, offs) if len(offs) >= 2 else []
        rec = {"lap_m": len(line), "sources": summ, "flagged": runs, "offsets": offs}
        if extra:
            rec["tum_scale"] = round(extra["scale"], 4)
        (OUT / f"{slug}.json").write_text(json.dumps(rec))
        s = " ".join(f"{k} {v['median_m']}/{v['p95_m']}" for k, v in summ.items())
        lines.append(f"{slug:14s} {len(line):5d} m | {s} | flagged {len(runs)}: "
                     + ", ".join(f"{r['from_m']}-{r['to_m']}" for r in runs))
    (OUT / "summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(p.parent.name for p in CIRCUITS.glob("*/frame.json")))
