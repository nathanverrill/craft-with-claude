"""Is a recorded race aligned with a circuit's map? One script, one answer, one page to watch.

    geopackage/.venv/bin/python replay/on_map.py <session_key> <circuit>

F1's recorded positions are laid on data/circuits/<circuit>/circuit.geojson with ONE shift, turn and scale for the
whole race. No car is snapped to the track and the map is never moved, so a place that does not match shows.
The timing check does not depend on being close to the line: where is each car when F1's clock says it crossed
the finish line and the two sector lines?

Writes data/circuits/<circuit>/replay.html (opens by itself, no server) and replay.md. Both stay out of git.
"""
import base64, gzip, json, sys, tomllib
from datetime import datetime
from pathlib import Path
import numpy as np, shapely
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import shape
from shapely.ops import transform, unary_union

M = Path(__file__).resolve().parents[1]
key, cid = sys.argv[1], sys.argv[2]
folder = M / "data/circuits" / cid
cfg = tomllib.loads((M / "geopackage/circuits" / f"{cid}.toml").read_text())
crs = cfg["circuit"]["crs"]
photos = " and ".join(s.get("short", s["credit"]) for s in reversed(cfg["source"]) if s["kind"] == "xyz" and not s.get("heights"))
to = Transformer.from_crs(4326, crs, always_xy=True).transform
feats = [(f["properties"], transform(to, shape(f["geometry"]))) for f in json.loads((folder / "circuit.geojson").read_text())["features"]]
layer = lambda *names: [g for p, g in feats if p["layer"] in names]
track, line = unary_union(layer("track_surface")), layer("centreline")[0]
pit, lane = unary_union(layer("pit_lane_area")), unary_union(layer("pit_lane"))
ox, oy = np.round(line.centroid.coords[0])                       # a near origin keeps the numbers small

# the centre line, a point a metre, with its direction
L = next(p["measured_length_m"] for p, _ in feats if p["layer"] == "centreline")
n = int(round(L))
C = np.array([line.interpolate(i / n, normalized=True).coords[0] for i in range(n)]) - (ox, oy)
C = C[:, 0] + 1j * C[:, 1]
T = np.roll(C, -3) - np.roll(C, 3)
T /= abs(T)
xy = lambda w: np.c_[w.real, w.imag]
tree = cKDTree(xy(C))

# ---- the race ----------------------------------------------------------------------------------

pkg = json.load(gzip.open(next((M / "data/raw/openf1" / key).glob("*.json.gz"))))
ts = lambda d: datetime.fromisoformat(d).timestamp()
t0 = ts(pkg["time_origin"])
ev = pkg["events"]
laps = [l for l in ev["laps"] if l.get("date_start")]
begin = min(ts(l["date_start"]) - t0 for l in laps if l["lap_number"] == 1)
cars = {}
for d, rows in pkg["locations"].items():
    a = np.array([r for r in rows if r[1] or r[2] or r[3]], float)
    a = a[np.argsort(a[:, 0], kind="stable")]
    a = a[np.r_[True, np.diff(a[:, 0]) > 0]]
    mine = [l for l in laps if l["driver_number"] == int(d)]
    done = [ts(l["date_start"]) - t0 + l["lap_duration"] for l in mine if l.get("lap_duration")]
    t = a[:, 0] / 1000
    racing = (t > begin + 5) & (t < max(done, default=begin))    # after the start, before the flag; pit stops included
    cars[int(d)] = dict(t=t, q=a[:, 1] + 1j * a[:, 2], racing=racing, laps=mine)

# ---- one shift, turn and scale -----------------------------------------------------------------

Q = np.concatenate([c["q"][c["racing"]] for c in cars.values()])
S = Q[:: max(1, len(Q) // 20000)]


def refine(A, B, cuts):
    for cut in cuts:
        d, i = tree.query(xy(A * S + B))
        k = d < cut
        q, w = S[k], C[i[k]]
        A = ((w - w.mean()) * (q - q.mean()).conj()).sum() / (abs(q - q.mean()) ** 2).sum()
        B = w.mean() - A * q.mean()
    return A, B


def error(ab):
    return np.median(tree.query(xy(ab[0] * S + ab[1]))[0])


size = np.sqrt((abs(C - C.mean()) ** 2).mean() / (abs(S - S.mean()) ** 2).mean())
tries = [refine(a, C.mean() - a * S.mean(), [300, 150, 80, 50]) for a in size * np.exp(1j * np.radians(np.arange(0, 360, 5)))]
A, B = refine(*min(tries, key=error), [30] * 10 + [15] * 20)

# ---- how good ----------------------------------------------------------------------------------


def along(w, head):
    """Lap metre and metres left of the centre line, on the road that runs the car's way (they cross at a bridge)."""
    d, i = tree.query(xy(w), k=60)
    ok = (T[i] * head[:, None].conj()).real > 0.5
    i = i[np.arange(len(w)), np.where(ok.any(1), ok.argmax(1), 0)]
    return i, ((w - C[i]) * T[i].conj()).imag


for c in cars.values():
    c["w"] = A * c["q"] + B
    h = np.gradient(c["w"])
    c["s"], c["off"] = along(c["w"], np.where(abs(h) > 0, h / np.maximum(abs(h), 1e-9), 1))
W, s, off = (np.concatenate([c[k][c["racing"]] for c in cars.values()]) for k in ("w", "s", "off"))
pts = shapely.points(W.real + ox, W.imag + oy)
to_lane = shapely.distance(lane, pts)
inpit = shapely.contains(pit, pts) & ~shapely.contains(track, pts)      # in the pit lane: judged against the pit lane, not the track
shapely.prepare(track)
road = unary_union([track, pit])
shapely.prepare(road)
out = np.where(shapely.contains(road, pts), 0, shapely.distance(road, pts))
stray = [(d, c["t"][c["racing"]][k] - begin, c["s"][c["racing"]][k]) for (d, c), a in zip(cars.items(), np.split(out, np.cumsum([c["racing"].sum() for c in cars.values()])[:-1])) for k in np.flatnonzero(a > 0)]
on = ~inpit
stops = len(ev.get("pit", []))
bins = [(m, np.median(off[on & (s >= m) & (s < m + 20)]), np.median(out[on & (s >= m) & (s < m + 20)])) for m in range(0, n, 20) if (on & (s >= m) & (s < m + 20)).any()]
runs = []
for m, o, x in bins:
    if x > 0:
        if runs and m - runs[-1][1] <= 20:
            runs[-1][1] = m; runs[-1][2].append(x); runs[-1][3].append(o)
        else:
            runs.append([m, m, [x], [o]])


def inside(m):
    """Share on the track or pit lane if the race is moved m metres, the average of eight directions."""
    a = [W[::20] + m * np.exp(1j * k * np.pi / 4) for k in range(8)]
    return np.mean([shapely.contains_xy(road, w.real + ox, w.imag + oy).mean() for w in a])


sec = np.cumsum([p["length_m"] for p, _ in feats if p["layer"] == "sector"])
cross = {"finish line": (0, []), "end of sector 1": (sec[0], []), "end of sector 2": (sec[1], [])}
for c in cars.values():
    for l in c["laps"]:
        t1 = ts(l["date_start"]) - t0
        a, b = l.get("duration_sector_1"), l.get("duration_sector_2")
        for name, t in (("finish line", t1 if l["lap_number"] > 1 else None), ("end of sector 1", t1 + a if a else None), ("end of sector 2", t1 + a + b if a and b else None)):
            if t is None:
                continue
            k = np.searchsorted(c["t"], t)
            if 0 < k < len(c["t"]) and c["racing"][k] and c["racing"][k - 1] and c["t"][k] - c["t"][k - 1] < 1:
                step = (c["s"][k] - c["s"][k - 1]) % n
                if step < 120:
                    at = c["s"][k - 1] + step * (t - c["t"][k - 1]) / (c["t"][k] - c["t"][k - 1])
                    cross[name][1].append(((at - cross[name][0] + n / 2) % n - n / 2, step / (c["t"][k] - c["t"][k - 1])))
pc = lambda a, q: float(np.percentile(a, q))
# beside a kerb: outside the white line, and a kerb is at least as near as the track
kerbs = unary_union(layer("kerb"))
beside = shapely.distance(kerbs, pts[out > 0]) <= np.maximum(out[out > 0], 0.2)
rep = [f"# Is the {pkg['drivers'][0].get('meeting_name', '')} race (session {key}) aligned with the {cid} map?".replace("  ", " "), "",
       f"{len(W):,} recorded positions of {len(cars)} cars from the start to the flag, pit stops included. One shift, turn ({np.degrees(np.angle(A)):.2f} degrees) and scale ({abs(A):.5f} m a unit); no car snapped to the track.", "",
       f"- On the track ({on.sum():,}): from the centre line, middle {np.median(abs(off[on])):.1f} m, 95% within {pc(abs(off[on]), 95):.1f}, 99% within {pc(abs(off[on]), 99):.1f} m.",
       f"- In the pit lane ({inpit.sum():,}, {stops} stops): from the mapped pit lane line, middle {np.median(to_lane[inpit]):.1f} m, 95% within {pc(to_lane[inpit], 95):.1f}, furthest {to_lane[inpit].max():.1f} m.",
       f"- On neither the track nor the pit lane: {(out > 0).sum()} positions" + (f", the furthest by {out.max():.1f} m. {beside.mean():.0%} of them are on or beside a mapped kerb." if stray else "."),
       "- Would it show a bad match? The same race moved off by " + "; ".join(f"{m} m: {inside(m):.0%} on the road" for m in (2, 5, 10)) + ".", "",
       "| When F1's clock says a car crosses | Crossings | Middle distance past our line (m) | Middle half (m) | As time (s) |", "|---|---:|---:|---|---:|"]
for name, (_, v) in cross.items():
    e, sp = np.array(v).T
    rep.append(f"| {name} | {len(e)} | {np.median(e):+.1f} | {pc(e, 25):+.1f} to {pc(e, 75):+.1f} | {np.median(e / np.maximum(sp, 1)):+.2f} |")
E_, V_ = (np.concatenate([np.array(v)[:, j] for _, v in cross.values()]) for j in (0, 1))
late = float(np.median(E_ / np.maximum(V_, 1)))
rest = [f"{name} {np.median(np.array(v)[:, 0] - late * np.array(v)[:, 1]):+.1f} m" for name, (_, v) in cross.items()]
rep += ["", f"The positions and the timing clock are {abs(late):.2f} s apart. With that one offset taken out, the cars cross at: {', '.join(rest)}."]
rep += ["", "Stretches where the typical car is outside the white lines:" if runs else "Nowhere is the typical car outside the white lines."]
rep += [f"- lap {a} to {b + 20} m: up to {max(x):.1f} m out, on the {'left' if np.median(o) > 0 else 'right'}" for a, b, x, o in runs]
(folder / "replay.md").write_text("\n".join(rep) + "\n")
print("\n".join(rep))

# ---- the page ----------------------------------------------------------------------------------

b64 = lambda a, t: base64.b64encode(np.asarray(a).astype(t).tobytes()).decode()
nearby = [(f["properties"], transform(to, shape(f["geometry"]))) for f in json.loads((folder / "surroundings.geojson").read_text())["features"]]
flat = lambda r: np.round(np.array(r.coords)[:, :2] - (ox, oy), 1).ravel().tolist()
whole = []                                                       # every feature of both files: what it says, its kind of shape, its points
for file, group in (("circuit", feats), ("surroundings", nearby)):
    for p, g in group:
        parts = list(getattr(g, "geoms", [g]))
        kind = {"Polygon": "a", "LineString": "l", "Point": "p"}[parts[0].geom_type]
        mid = g.representative_point() if kind == "a" else g.centroid
        whole.append([{**p, "file": f"{file}.geojson"}, kind, [flat(r) for q in parts for r in ([q.exterior, *q.interiors] if kind == "a" else [q])], [*flat(mid), round(g.area)]])
typical = [np.round([(C[m + 10 if m + 10 < n else m] + 1j * T[m] * o).real, (C[m + 10 if m + 10 < n else m] + 1j * T[m] * o).imag], 1).tolist() for m, o, _ in bins]
who = {d["driver_number"]: d for d in pkg["drivers"]}
data = {"features": whole, "typical": typical, "begin": begin, "cars": []}
for d, c in cars.items():
    k = c["t"] > begin - 60
    data["cars"].append({"id": who[d].get("name_acronym", str(d)), "col": "#" + (who[d].get("team_colour") or "888888"), "t": b64((c["t"][k] - begin) * 1000, "<i4"),
                         "x": b64(np.round(c["w"].real[k] * 10), "<i2"), "y": b64(np.round(c["w"].imag[k] * 10), "<i2"),
                         "laps": sorted([round(ts(l["date_start"]) - t0 - begin, 1), l["lap_number"]] for l in c["laps"])})
page = (Path(__file__).parent / "on_map.html").read_text()
(folder / "replay.html").write_text(page.replace("/*DATA*/null", json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("<", "\\u003c")).replace("PHOTOS", photos).replace("TITLE", f"{cid.replace('_', ' ').title()}: race {key} on the map"))
