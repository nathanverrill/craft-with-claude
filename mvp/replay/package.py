"""The replay package: everything a client needs to replay an event offline, given the place is
installed (route.csv, pit_route.csv). Positions are relative to the installed routes, so they
interpolate along the road, not across corners.

    python3 mvp/replay/package.py <session> <place> [--hz 2]

Writes data/event/<session>/replay.json.gz:
  {"v": 1, "name", "place", "t0", "hz", "movers": [[id, code, team, colour]],
   "cars": {id: {"start": first time in tenths of a second, "a": [...], "b": [...],
                 "route": [[index, 0 circuit | 1 pit | 2 off]], "quality": [[index, code]],
                 "status": [[index, code]]}}}
a, b per sample, delta-coded integers in decimetres: on the circuit, distance along it (unwrapped over
laps) and sideways offset (left +); on the pit route, distance along it and offset; off both, east
and north. Codes index "qualities" and "statuses" in the file. Prints the size and how far the
decoded positions are from the full 10 Hz tracks.
"""
import csv, gzip, json, math, sys
from pathlib import Path


D = Path(__file__).resolve().parents[1] / "data"
QUAL = ["measured", "interpolated", "inferred", "missing"]
STAT = ["pre-race", "racing", "pit", "finished", "retired"]
ROUTE = ["circuit", "pit", "off"]


class Line:
    """A polyline with distance along it: point and left normal at a distance, and projection."""
    def __init__(self, pts, closed):
        self.p, self.closed = pts, closed
        self.cum = [0.0]
        for a, b in zip(pts, pts[1:] + ([pts[0]] if closed else [])):
            self.cum.append(self.cum[-1] + abs(b - a))
        self.length = self.cum[-1]
        self.grid = {}
        for i, p in enumerate(pts):
            self.grid.setdefault((int(p.real // 10), int(p.imag // 10)), []).append(i)

    def seg(self, i):
        return self.p[i], self.p[(i + 1) % len(self.p)]

    def at(self, s):
        s = s % self.length if self.closed else max(0.0, min(self.length, s))
        lo, hi = 0, len(self.cum) - 2
        while lo < hi:
            m = (lo + hi + 1) // 2
            if self.cum[m] <= s:
                lo = m
            else:
                hi = m - 1
        a, b = self.seg(lo)
        u = (s - self.cum[lo]) / ((self.cum[lo + 1] - self.cum[lo]) or 1)
        t = (b - a) / (abs(b - a) or 1)
        return a + (b - a) * u, t * 1j

    def project(self, w):
        cx, cz = int(w.real // 10), int(w.imag // 10)
        cand = {j for dx in (-3, -2, -1, 0, 1, 2, 3) for dz in (-3, -2, -1, 0, 1, 2, 3)
                for i in self.grid.get((cx + dx, cz + dz), ()) for j in (i - 1, i)}
        best = None
        for i in cand:
            if i < 0 or (not self.closed and i >= len(self.p) - 1):
                continue
            i %= len(self.p)
            a, b = self.seg(i)
            seg = b - a
            u = max(0.0, min(1.0, ((w - a) * seg.conjugate()).real / (abs(seg) ** 2 or 1)))
            q = a + seg * u
            if best is None or abs(w - q) < best[0]:
                side = ((w - q) * (seg / (abs(seg) or 1) * 1j).conjugate()).real
                best = (abs(w - q), self.cum[i] + abs(seg) * u, side)
        return best


def runs(values):
    out = []
    for i, v in enumerate(values):
        if not out or out[-1][1] != v:
            out.append([i, v])
    return out


def delta(xs):
    out, prev = [], 0
    for x in xs:
        out.append(x - prev)
        prev = x
    return out


def main():
    key, place = sys.argv[1], sys.argv[2]
    hz = float(sys.argv[sys.argv.index("--hz") + 1]) if "--hz" in sys.argv else 2.0
    step = max(1, round(10 / hz))
    pl = D / "place" / place
    circ = Line([complex(float(r["east"]), float(r["north"])) for r in csv.DictReader(open(pl / "route.csv"))], True)
    pit = Line([complex(float(r["east"]), float(r["north"])) for r in csv.DictReader(open(pl / "pit_route.csv"))], False) \
        if (pl / "pit_route.csv").exists() else None  # same points, so the same distances, as the reconstruction
    ev = json.loads((D / "event" / key / "event.json").read_text())
    movers = [[r["id"], r["name"].split()[-1][:3].upper(), r["team"], r["colour"]]
              for r in csv.DictReader(open(D / "event" / key / "movers.csv"))]
    cars, errs = {}, []
    for f in sorted((D / "event" / key / "tracks").glob("*.csv")):
        rows = list(csv.DictReader(open(f)))
        keep = rows[::step]  # on the sampling grid only: the decoder counts on it
        A, B, R, prev_s = [], [], [], None
        for r in keep:  # the reconstruction's own distance along its route and offset: no re-projection
            if r["route"] == "circuit" and r["along"] != "":
                s = float(r["along"])
                if prev_s is not None:  # unwrap over laps
                    while s - prev_s < -circ.length / 2:
                        s += circ.length
                    while s - prev_s > circ.length / 2:
                        s -= circ.length
                prev_s = s
                a, b, code = s, float(r["offset"]), 0
            elif r["route"] == "pit" and r["along"] != "" and pit:
                a, b, code = float(r["along"]), float(r["offset"]), 1
            else:
                a, b, code = float(r["east"]), float(r["north"]), 2
            A.append(round(a * 10))
            B.append(round(b * 10))
            R.append(code)
        cars[f.stem] = {"start": round(float(keep[0]["t"]) * 10), "a": delta(A), "b": delta(B),
                        "route": runs(R),
                        "quality": runs([QUAL.index(r["quality"]) for r in keep]),
                        "status": runs([STAT.index(r["status"]) for r in keep]),
                        "last": round(float(rows[-1]["t"]) * 10)}
        # how far decoded positions are from the full 10 Hz track (linear along the route between samples)
        dec = decode(cars[f.stem], step, circ, pit)
        for n, r in enumerate(rows):
            if n % 7 == 0:  # coprime with every step, so in-between positions are tested
                p = dec(n)
                if p is not None:
                    errs.append(abs(p - complex(float(r["east"]), float(r["north"]))))
    import hashlib
    layout = hashlib.sha256(b"".join((pl / f).read_bytes() for f in ("route.csv", "pit_route.csv", "features.json")
                                     if (pl / f).exists())).hexdigest()
    raw_pkg = next((D / "raw" / "openf1" / key).glob("*.json.gz"), None)
    laps = {}
    if raw_pkg:  # lap start times, so a replay shows laps without the raw telemetry
        from datetime import datetime
        t0 = datetime.fromisoformat(ev["t0"]).timestamp()
        for l in json.load(gzip.open(raw_pkg)).get("events", {}).get("laps", []):
            if l.get("date_start"):
                laps.setdefault(str(l["driver_number"]), []).append(
                    [l["lap_number"], round(datetime.fromisoformat(l["date_start"]).timestamp() - t0, 2)])
    pkg = {"v": 1, "name": ev["name"], "t0": ev["t0"], "hz": 10 / step,
           "place": {"name": place, "layout_sha256": layout, "length_m": round(circ.length, 1),
                     "files": ["route.csv", "pit_route.csv", "features.json"]},
           "race_start_s": ev.get("race_start_s"), "laps": laps,
           "qualities": QUAL, "statuses": STAT, "routes": ROUTE, "movers": movers, "cars": cars,
           "sources": ev["sources"], "observed_timing": ev.get("observed_timing")}
    raw = json.dumps(pkg, separators=(",", ":")).encode()
    out = D / "event" / key / "replay.json.gz"
    out.write_bytes(gzip.compress(raw, 9))
    import lzma
    errs.sort()
    print(f"{10 / step:g} Hz: {out.stat().st_size / 1e6:.2f} MB gzip ({len(lzma.compress(raw, preset=9)) / 1e6:.2f} MB xz); "
          f"position error vs full tracks median {errs[len(errs) // 2]:.2f} m, p95 {errs[int(len(errs) * .95)]:.2f} m, "
          f"p99 {errs[int(len(errs) * .99)]:.2f} m, max {errs[-1]:.1f} m")


def decode(car, step, circ, pit):
    """Position at full-rate row n, from the package alone (what a client does)."""
    A, B, acc = [], [], [0, 0]
    for da, db in zip(car["a"], car["b"]):
        acc = [acc[0] + da, acc[1] + db]
        A.append(acc[0] / 10)
        B.append(acc[1] / 10)
    route = [0] * len(A)
    for k, (i, v) in enumerate(car["route"]):
        end = car["route"][k + 1][0] if k + 1 < len(car["route"]) else len(A)
        route[i:end] = [v] * (end - i)

    def where(k, a, b):
        if route[k] == 0:
            p, n = circ.at(a)
            return p + n * b
        if route[k] == 1 and pit:
            p, n = pit.at(a)
            return p + n * b
        return complex(a, b)

    def at(n):
        k, u = divmod(n, step)
        if k >= len(A):
            return None
        if u == 0 or k + 1 >= len(A):
            return where(k, A[k], B[k])
        f = u / step
        if route[k] != route[k + 1]:  # changing route: blend the two points
            return where(k, A[k], B[k]) * (1 - f) + where(k + 1, A[k + 1], B[k + 1]) * f
        return where(k, A[k] + (A[k + 1] - A[k]) * f, B[k] + (B[k + 1] - B[k]) * f)
    return at


main()
