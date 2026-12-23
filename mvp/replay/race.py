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
    half = [(float(r["left"]), float(r["right"])) for r in rows]   # the corridor: left and right of the route, separately
    feats = json.loads((D / "place" / place / "features.json").read_text())
    tun = [tuple(x) for x in feats.get("covered", [])]  # covered sections: no satellite fix there
    return P, up, half, tun


def load_pit(place):
    """The pit lane as its own route (pit_route.csv): points, distance along it, height, half width."""
    rows = list(csv.DictReader(open(D / "place" / place / "pit_route.csv")))
    pts = [complex(float(r["east"]), float(r["north"])) for r in rows]
    return pts, [float(r["d"]) for r in rows], [float(r["up"] or 0) for r in rows], float(rows[0]["width"]) / 2


def on_pit(pit, w):
    """(distance to the pit route, distance along it, sideways offset, segment)."""
    pts, dd, _, _ = pit
    best = None
    for k in range(len(pts) - 1):
        a, b = pts[k], pts[k + 1]
        seg = b - a
        u = max(0.0, min(1.0, ((w - a) * seg.conjugate()).real / (abs(seg) ** 2 or 1)))
        q = a + seg * u
        dist = abs(w - q)
        if best is None or dist < best[0]:
            side = ((w - q) * (seg / (abs(seg) or 1) * 1j).conjugate()).real
            best = (dist, dd[k] + (dd[k + 1] - dd[k]) * u, side, k)
    return best


def pit_point(pit, d, side):
    pts, dd, ups, _ = pit
    k = max(0, min(len(dd) - 2, next((i for i in range(len(dd) - 1) if dd[i + 1] >= d), len(dd) - 2)))
    seg = pts[k + 1] - pts[k]
    u = (d - dd[k]) / ((dd[k + 1] - dd[k]) or 1)
    n = seg / (abs(seg) or 1)
    return pts[k] + seg * u + n * 1j * side, ups[k] + (ups[k + 1] - ups[k]) * u, n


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
    mid = [(a - b) / 2 for a, b in half]      # the corridor's middle, sideways from the route (the route is only a ruler)
    near = Near(P)
    near_all = lambda q: [j for dx in (-2, -1, 0, 1, 2) for dz in (-2, -1, 0, 1, 2)
                          for j in near.g.get((int(q.real // 10) + dx, int(q.imag // 10) + dz), ())]
    init = json.loads(Path(sys.argv[sys.argv.index("--init") + 1]).read_text()) if "--init" in sys.argv else None
    A, B = (complex(*init["A"]), complex(*init["B"])) if init else (None, None)

    cars = {}
    for drv, rows in pkg["locations"].items():   # [ms from time_origin, x, y, z]; all-zero = no fix
        cars[int(drv)] = [(ms / 1000 + off, complex(x, y), z) for ms, x, y, z in rows if x or y or z]
    for v in cars.values():
        v.sort(key=lambda a: a[0])

    ev = pkg.get("events") or {}
    rel = lambda iso: ts(iso) - t0
    laps = [l for l in ev.get("laps", []) if l.get("date_start")]
    race_start = min((rel(l["date_start"]) for l in laps if l["lap_number"] == 1), default=0.0)
    pit_windows = {}
    for e in ev.get("pit", []):
        a = rel(e["date"])
        pit_windows.setdefault(e["driver_number"], []).append((a - 15, a + (e.get("lane_duration") or 30) + 15))
    ended = {}
    for r in ev.get("session_result", []):
        mine = [l for l in laps if l["driver_number"] == r["driver_number"] and l.get("lap_duration")]
        if mine:
            last = max(mine, key=lambda l: l["lap_number"])
            ended[r["driver_number"]] = (rel(last["date_start"]) + last["lap_duration"],
                                         "retired" if r.get("dnf") else "finished")
    pit = load_pit(place)

    def status(drv, t, route):
        if t < race_start:
            return "pre-race"
        e = ended.get(drv)
        if e and t > e[0]:
            return e[1]
        if route == "pit" or any(a <= t <= b for a, b in pit_windows.get(drv, [])):
            return "pit"
        return "racing"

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
    cover, outs = {}, []
    for drv, v in cars.items():
        # on the route: unwrapped distance S and sideways d, or off route
        S, prev = [], None
        for t, q, _ in v:
            w = A * q + B
            dist, i = near(w)
            if prev is not None:  # where roads pass close (a crossing), follow the car's own progress
                cand = [(abs(P[j] - w), j) for j in near_all(w)
                        if abs(P[j] - w) <= dist + 8 and abs((j - prev + L / 2) % L - L / 2) < 300]
                if cand:  # the nearest station on the car's own stretch, not the road passing over or under it
                    dist, i = min(cand)
            in_window = any(a <= t <= b for a, b in pit_windows.get(drv, []))
            d = ((w - P[i]) * left(i).conjugate()).real
            out_by = max(d - half[i][0], -d - half[i][1])      # metres outside the corridor (negative: inside)
            pd = on_pit(pit, w) if (in_window or out_by > 6) else None
            if pd and pd[0] <= pit[3] + 4 and (in_window or pd[0] < dist):
                S.append((t, ("pit", pd[1], pd[2]), w))
                continue
            if any(lo <= i <= hi for lo, hi in tun) and 2 < out_by < 40:
                continue  # covered, and this position is off the road: carried through instead
            if out_by > 6:
                S.append((t, None, w))
                continue
            outs.append(out_by)
            d -= mid[i]                                        # kept relative to the corridor's middle
            if prev is None:
                s = float(i)
            else:
                ds = (i - prev) % L
                if ds > L / 2:
                    ds -= L
                s = S_last + ds
            prev, S_last = i, s
            S.append((t, ("circuit", s, d), w))
        # smooth along-track distance and sideways offset over about a second (centred: no lag),
        # within each run on the circuit; F1's ~3.7 Hz positions jitter along the track
        idx = [n for n, x in enumerate(S) if x[1] and x[1][0] == "circuit"]
        runs, cur = [], []
        for n in idx:
            if cur and (n != cur[-1] + 1 or S[n][0] - S[cur[-1]][0] > 2):
                runs.append(cur)
                cur = []
            cur.append(n)
        runs.append(cur)
        for run in runs:  # a straight-line fit of distance on time over each sample's neighbours:
            ts_ = [S[n][0] for n in run]          # sample times jitter (0.14-0.42 s apart), so fit, don't average
            vals = [S[n][1] for n in run]
            for m, n in enumerate(run):
                h = min(3, m, len(vals) - 1 - m)
                tw, sw = ts_[m - h:m + h + 1], [v[1] for v in vals[m - h:m + h + 1]]
                mt, ms = sum(tw) / len(tw), sum(sw) / len(sw)
                var = sum((x - mt) ** 2 for x in tw)
                slope = sum((x - mt) * (y - ms) for x, y in zip(tw, sw)) / var if var else 0.0
                dd = sum(v[2] for v in vals[m - h:m + h + 1]) / len(tw)
                S[n] = (S[n][0], ("circuit", ms + slope * (ts_[m] - mt), dd), S[n][2])
        rows, gaps, gap_s = [], 0, 0.0
        k = 0
        tt = math.ceil(v[0][0] * HZ) / HZ
        while tt <= v[-1][0]:
            while k + 1 < len(S) and S[k + 1][0] <= tt:
                k += 1
            a, b = S[k], S[min(k + 1, len(S) - 1)]
            span = b[0] - a[0]
            u = (tt - a[0]) / span if span > 0 else 0.0
            if a[1] and b[1] and a[1][0] == b[1][0] == "circuit":
                s_ = a[1][1] + (b[1][1] - a[1][1]) * u
                d = a[1][2] + (b[1][2] - a[1][2]) * u
                i = int(s_) % L
                j = (i + 1) % L
                fr = s_ - math.floor(s_)
                c = P[i] + (P[j] - P[i]) * fr
                h = P[j] - P[i]
                intun = span > 1 and any(lo <= i <= hi for lo, hi in tun)  # carried through a covered section
                d += mid[i]                                    # back to sideways from the route
                w = c + left(i) * d
                z = up[i] + (up[j] - up[i]) * fr
                quality, route = ("inferred" if intun else None), "circuit"
                along, offset = s_ % L, d
            elif a[1] and b[1] and a[1][0] == b[1][0] == "pit":
                along, offset = a[1][1] + (b[1][1] - a[1][1]) * u, a[1][2] + (b[1][2] - a[1][2]) * u
                w, z, h = pit_point(pit, along, offset)
                quality, route = None, "pit"
            else:  # off both routes (garage), or crossing from one route to the other
                w = a[2] + (b[2] - a[2]) * u
                i = near(w)[1]
                z = up[i]
                h = b[2] - a[2] if span > 0 else 1j
                quality, along, offset = None, None, None
                route = a[1][0] if a[1] and b[1] else "off"
            through_tunnel = route == "circuit" and a[1] and b[1] and a[1][0] == b[1][0] == "circuit" and \
                any(lo <= int(a[1][1]) % L <= hi or lo <= i <= hi for lo, hi in tun) and span < 15
            if through_tunnel:
                quality = "inferred"
            elif span > 2:
                quality = "missing"
            elif quality is None:
                quality = "measured" if min(tt - a[0], b[0] - tt) <= 0.15 else "interpolated"
            head = (math.degrees(math.atan2(h.real, h.imag)) + 360) % 360
            rows.append((round(tt, 1), round(w.real, 2), round(w.imag, 2), round(z, 2), round(head, 1), quality, route,
                         status(drv, tt, route), "" if along is None else round(along, 2),
                         "" if offset is None else round(offset, 2)))
            tt = round(tt + 1 / HZ, 3)
        ret = next((n for n, r in enumerate(rows) if r[7] == "retired"), None)
        if ret is not None:  # a retired car leaves the replay when it leaves the circuit or stops for 10 s
            end, still = len(rows), 0
            for n in range(ret, len(rows)):
                moved = abs(complex(rows[n][1], rows[n][2]) - complex(rows[n - 1][1], rows[n - 1][2]))
                still = still + 1 if moved < 0.1 else 0
                if rows[n][6] != "circuit" or still >= 10 * HZ:
                    end = n
                    break
            rows = rows[:end]
        for (ta, *_), (tb, *_) in zip(v, v[1:]):
            if tb - ta > 2:
                gaps += 1
                gap_s += tb - ta
        with open(out / f"{drv}.csv", "w", newline="") as fh:
            wr = csv.writer(fh, lineterminator="\n")
            wr.writerow(["t", "east", "north", "up", "heading", "quality", "route", "status", "along", "offset"])
            wr.writerows(rows)
        cover[drv] = {"from_s": round(v[0][0], 1), "to_s": round(v[-1][0], 1), "positions": len(v),
                      "gaps_over_2s": gaps, "gap_seconds": round(gap_s, 1)}

    drivers = pkg["drivers"]
    with open(D / "event" / key / "movers.csv", "w", newline="") as fh:
        wr = csv.writer(fh, lineterminator="\n")
        wr.writerow(["id", "name", "team", "colour"])
        for x in drivers:
            wr.writerow([x["driver_number"], x.get("full_name"), x.get("team_name"), x.get("team_colour")])
    (D / "event" / key / "event.json").write_text(json.dumps({
        "name": f'{session["year"]} {session["circuit_short_name"]} {session["session_name"]}',
        "session_key": int(key), "place": place, "t0": session["date_start"], "hz": HZ,
        "fit": {"A": [A.real, A.imag], "B": [B.real, B.imag], "median_m": round(med, 2), "p95_m": round(p95, 2),
                "rule": "east + i north = A * (x + i y) + B, F1 position units; the route is not moved"},
        "coverage": cover,
        "corridor": {"positions_on_circuit": len(outs),
                     "inside_share": round(sum(1 for x in outs if x <= 0) / max(len(outs), 1), 3),
                     "within_1m_share": round(sum(1 for x in outs if x <= 1) / max(len(outs), 1), 3),
                     "outside_p95_m": round(sorted(outs)[int(len(outs) * 0.95)], 2) if outs else None,
                     "note": "fitted positions against the independently measured corridor, before any smoothing; "
                             "positions are not pulled inside it. Under a roof a car is carried between its last and "
                             "next good positions, keeping its place across the corridor."},
        "columns": {"quality": "measured (a position within 0.15 s), interpolated, inferred (tunnel: put on the centre line), "
                               "missing (over 2 s without a position)",
                    "route": "circuit, pit (pit_route.csv) or off (neither: garage, run-off)",
                    "status": "pre-race, racing, pit (in the pit lane or within 15 s of a recorded pit window), finished or "
                              "retired (after the car's last timed lap; the exact retirement moment is not in the data)"},
        "race_start_s": round(race_start, 1),
        "observed_timing": {"finding": "position timestamps reach the start line about 0.28 s before the official lap "
                                       "start times (median of 1,365 laps; roughly constant from 60 to 100 m/s, so a "
                                       "clock offset rather than a misplaced line). Which clock is right is not "
                                       "established.", "applied": False, "checked": "2026-12-22"},
        "retirements": "a retired car's track ends when it leaves the circuit or stands still for 10 s",
        "complete": "positions, laps, pits and classification used; see coverage per car",
        "sources": ["OpenF1 (openf1.org), CC BY-NC-SA 4.0; F1 owns the underlying data"]}, indent=1))
    print(f"event {key}: {len(cars)} cars, in {D / 'event' / key}")


main()
