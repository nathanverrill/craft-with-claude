"""A recorded race as every car's path through the place, in metres and seconds.

    python3 mvp/replay/race.py <session_key> <place> [--init <f1 transform json>]

Reads the race package data/raw/openf1/<session>/*.json.gz (see acquire/openf1.py) and data/place/<place>/route.csv. Fits one similarity per session
(F1's position units -> the place's east/north metres) by iterative closest points to the route,
then each car's positions are put on the route (distance s, sideways d) and resampled at 10 Hz.
The route is never moved to fit the data.

Writes data/event/<session>/: tracks/<driver>.csv (t seconds from session start, east, north, up,
heading in degrees from north, src), movers.csv, event.json (fit, residuals, coverage, sources).
src: measured (a position within 0.15 s), interpolated, gap (more than 2 s without a position),
inferred (in a tunnel, where F1's positions are unreliable: the car is put on the centre line),
offroute (pit lane and garage: the fitted position itself).
"""
import csv, gzip, json, math, sys
from datetime import datetime
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data"
HZ = 10


def ts(d):
    return datetime.fromisoformat(d).timestamp()


def load_route(place):
    rows = list(csv.DictReader(open(D / "place" / place / "route.csv")))
    P = [complex(float(r["east"]), float(r["north"])) for r in rows]
    up = [float(r["up"]) for r in rows]
    half = [max(float(r["left"]), float(r["right"])) for r in rows]
    cfg = json.loads((D / "place" / place / "track_config.json").read_text())
    tun = [(t["from"], t["to"]) for t in cfg.get("tunnels", [])]
    return P, up, half, tun


class Near:
    """Nearest route station by a 10 m grid."""
    def __init__(self, P):
        self.P, self.g = P, {}
        for i, p in enumerate(P):
            self.g.setdefault((int(p.real // 10), int(p.imag // 10)), []).append(i)

    def __call__(self, q, r=3):
        cx, cz = int(q.real // 10), int(q.imag // 10)
        best = None
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                for i in self.g.get((cx + dx, cz + dz), ()):
                    d = abs(self.P[i] - q)
                    if best is None or d < best[0]:
                        best = (d, i)
        return best or (1e9, 0)


def fit(pairs):
    """Least-squares w = A q + B over complex pairs (q, w)."""
    n = len(pairs)
    mq = sum(q for q, _ in pairs) / n
    mw = sum(w for _, w in pairs) / n
    A = sum((w - mw) * (q - mq).conjugate() for q, w in pairs) / sum(abs(q - mq) ** 2 for q, _ in pairs)
    return A, mw - A * mq


def main():
    key, place = sys.argv[1], sys.argv[2]
    raw = D / "raw" / "openf1" / key
    pkg = json.load(gzip.open(next(raw.glob("*.json.gz"))))
    session = pkg["session"]
    t0 = ts(session["date_start"])
    off = ts(pkg["time_origin"]) - t0
    P, up, half, tun = load_route(place)
    L = len(P)
    near = Near(P)
    init = json.loads(Path(sys.argv[sys.argv.index("--init") + 1]).read_text()) if "--init" in sys.argv else None
    A, B = (complex(*init["A"]), complex(*init["B"])) if init else (None, None)

    cars = {}
    for drv, rows in pkg["locations"].items():   # [ms from time_origin, x, y, z]; all-zero = no fix
        cars[int(drv)] = [(ms / 1000 + off, complex(x, y), z) for ms, x, y, z in rows if x or y or z]
    for v in cars.values():
        v.sort(key=lambda a: a[0])

    # one similarity for this session: iterative closest points to the route
    sample = [q for v in cars.values() for t, q, _ in v[::150] if 200 <= t <= 6200]

    def icp(A, B, cuts):
        pairs = []
        for cut in cuts:
            pairs = [(q, P[i]) for q in sample for d, i in [near(A * q + B, r=max(3, cut // 10 + 1))] if d < cut]
            if len(pairs) < 10:
                return A, B, 0
            A, B = fit(pairs)
        return A, B, len(pairs)

    if A is None:  # no start given: match centres and spreads, then try every rotation
        mq = sum(sample) / len(sample)
        mp = sum(P) / L
        k = 0.1   # F1 positions are decimetres
        best = (0, None, None)
        for deg in range(0, 360, 5):
            A0 = k * complex(math.cos(math.radians(deg)), math.sin(math.radians(deg)))
            A1, B1, n = icp(A0, mp - A0 * mq, [200, 100, 50])
            if n > best[0]:
                best = (n, A1, B1)
        A, B = best[1], best[2]
    A, B, n = icp(A, B, [50, 30, 20, 15, 15, 10, 10, 10])
    pairs = [0] * n
    res = sorted(near(A * q + B)[0] for q in sample)
    med, p95 = res[len(res) // 2], res[int(len(res) * 0.95)]
    print(f"fit: {len(pairs)} pairs, median {med:.2f} m, p95 {p95:.2f} m, scale {abs(A):.5f} m/unit, rotation {math.degrees(math.atan2(A.imag, A.real)):.2f} deg")

    def left(i):
        d = P[(i + 2) % L] - P[i - 2]
        return d / abs(d) * 1j

    out = D / "event" / key / "tracks"
    out.mkdir(parents=True, exist_ok=True)
    cover = {}
    for drv, v in cars.items():
        # on the route: unwrapped distance S and sideways d, or off route
        S, prev = [], None
        for t, q, _ in v:
            w = A * q + B
            dist, i = near(w)
            if dist > half[i] + 6:
                S.append((t, None, w))
                continue
            d = ((w - P[i]) * left(i).conjugate()).real
            if prev is None:
                s = float(i)
            else:
                ds = (i - prev) % L
                if ds > L / 2:
                    ds -= L
                s = S_last + ds
            prev, S_last = i, s
            S.append((t, (s, d), w))
        rows, gaps, gap_s = [], 0, 0.0
        k = 0
        tt = math.ceil(v[0][0] * HZ) / HZ
        while tt <= v[-1][0]:
            while k + 1 < len(S) and S[k + 1][0] <= tt:
                k += 1
            a, b = S[k], S[min(k + 1, len(S) - 1)]
            span = b[0] - a[0]
            u = (tt - a[0]) / span if span > 0 else 0.0
            if a[1] and b[1]:
                s = a[1][0] + (b[1][0] - a[1][0]) * u
                d = a[1][1] + (b[1][1] - a[1][1]) * u
                i = int(s) % L
                j = (i + 1) % L
                fr = s - math.floor(s)
                c = P[i] + (P[j] - P[i]) * fr
                h = P[j] - P[i]
                intun = any(lo <= i <= hi for lo, hi in tun)
                if intun:
                    d = 0.0
                w = c + left(i) * d
                z = up[i] + (up[j] - up[i]) * fr
                src = "inferred" if intun else None
            else:
                w = a[2] + (b[2] - a[2]) * u
                i = near(w)[1]
                z = up[i]
                h = b[2] - a[2] if span > 0 else 1j
                src = "offroute"
            if span > 2:
                src = "gap"
            elif src is None:
                src = "measured" if min(tt - a[0], b[0] - tt) <= 0.15 else "interpolated"
            head = (math.degrees(math.atan2(h.real, h.imag)) + 360) % 360
            rows.append((round(tt, 1), round(w.real, 2), round(w.imag, 2), round(z, 2), round(head, 1), src))
            tt = round(tt + 1 / HZ, 3)
        for (ta, *_), (tb, *_) in zip(v, v[1:]):
            if tb - ta > 2:
                gaps += 1
                gap_s += tb - ta
        with open(out / f"{drv}.csv", "w", newline="") as fh:
            wr = csv.writer(fh)
            wr.writerow(["t", "east", "north", "up", "heading", "src"])
            wr.writerows(rows)
        cover[drv] = {"from_s": round(v[0][0], 1), "to_s": round(v[-1][0], 1), "positions": len(v),
                      "gaps_over_2s": gaps, "gap_seconds": round(gap_s, 1)}

    drivers = pkg["drivers"]
    with open(D / "event" / key / "movers.csv", "w", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["id", "name", "team", "colour"])
        for x in drivers:
            wr.writerow([x["driver_number"], x.get("full_name"), x.get("team_name"), x.get("team_colour")])
    (D / "event" / key / "event.json").write_text(json.dumps({
        "name": f'{session["year"]} {session["circuit_short_name"]} {session["session_name"]}',
        "session_key": int(key), "place": place, "t0": session["date_start"], "hz": HZ,
        "fit": {"A": [A.real, A.imag], "B": [B.real, B.imag], "median_m": round(med, 2), "p95_m": round(p95, 2),
                "rule": "east + i north = A * (x + i y) + B, F1 position units; the route is not moved"},
        "coverage": cover,
        "complete": "positions only (no laps, pits or classification checked yet); see coverage per car",
        "sources": ["OpenF1 (openf1.org), CC BY-NC-SA 4.0; F1 owns the underlying data"]}, indent=1))
    print(f"event {key}: {len(cars)} cars, in {D / 'event' / key}")


main()
