"""Broadcast camera positions turned into the world: where each fixed camera stands, where it looks
and whether it sees the car, for broadcast-style replays.

    PYTHONPATH=app python3 app/generators/circuit/cameras.py <slug>

Reads app/generators/circuits/<slug>/cameras.json (the reference: mounts against the track model,
the research behind each, its sources) and writes app/out/circuit/<slug>/cameras.json:

- each camera's eye in blocks (x, y, z), the feet position for /tp (eye less 1.62), latitude,
  longitude and metres above the sea, and the landmark whose box it stands in;
- for every 5 m of its 'covers' range, the yaw and pitch from the eye to the car on the racing line
  (Minecraft angles: yaw 0 is +z, 90 is -x; pitch down is positive), the distance, and whether the
  line of sight is clear over the LiDAR surface (a tunnel's corridor counts as open under its roof);
- the default lap edit: [from, to, camera] for every 'live' range, in lap order.

One line printed; the detail is in the file. Nothing is written to the world.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Raster, circuit_dir, out_dir, say  # noqa: E402
from generators.circuit.strip import Track, interp  # noqa: E402

EYE = 1.62          # a player's eye over their feet, blocks
CAR_M = 1.0         # aim at the car this far over the road
STEP = 5            # metres between aims
ROOF_R = 4          # a roof camera stands this far (metres) over the highest roof around it
NEAR_M = 4          # what stands this close to a camera is its own platform, rail or parapet
RAISE_M = 8         # a mount may be raised this much (mast, tower) to see over trees and parapets
SEEN = 0.8          # ... until it sees the car on this share of its live range


def landmark_boxes(slug: str) -> dict[str, tuple]:
    out = {}
    for p in sorted((circuit_dir(slug) / "landmarks").glob("*.py")):
        m = re.search(r"^XMIN, XMAX, YMIN, YMAX, ZMIN, ZMAX = ([-\d, ]+)$", p.read_text(), re.M)
        if m:
            out[p.stem] = tuple(int(v) for v in m.group(1).split(","))
    return out


def span(a: int, b: int, n: int, step: int = 1) -> list[int]:
    """Stations from a to b, wrapping past the line."""
    return [(a + k) % n for k in range(0, (b - a) % n + 1, step)]


class Cameras:
    def __init__(self, slug: str):
        self.tr = tr = Track(slug)
        self.f = tr.f
        self.S, self.G = Raster.load(self.f, "surface"), Raster.load(self.f, "ground")
        self.ym = tr.t["y_m"]
        self.race = tr.t.get("racing") or [0.0] * tr.n
        self.boxes = landmark_boxes(slug)
        self.open = self._tunnel_cells()

    def _tunnel_cells(self) -> dict:
        """Blocks of the tunnels' corridors -> (road metres, clear height): open to a camera inside."""
        tr, f, cells = self.tr, self.f, {}
        for t in tr.cfg.get("tunnels") or []:
            for s in span(int(t["from"]), int(t["to"]), tr.n):
                for k in range(-20, 21):
                    q = tr.P[s] + tr.N[s] * f.blocks(k * 0.5)
                    cells.setdefault((math.floor(q.real), math.floor(q.imag)), (self.ym[s], t.get("height", 6.0)))
        # stations are 1 m (2 blocks) apart: close the gaps between them
        for (x, z), v in list(cells.items()):
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    cells.setdefault((x + dx, z + dz), v)
        return cells

    def car(self, s: int) -> tuple[float, float, float]:
        tr, f = self.tr, self.f
        q = tr.P[s] + tr.N[s] * f.blocks(self.race[s])
        return q.real, f.sea_y + (self.ym[s] + CAR_M) / f.vscale + 1, q.imag

    def mount(self, m: dict, toward: tuple | None = None) -> tuple[float, float, float]:
        tr, f = self.tr, self.f
        if "xz_from_landmark" in m:
            x1, x2, _, _, z1, z2 = self.boxes[m["xz_from_landmark"]]
            x, z = (x1 + x2) / 2, (z1 + z2) / 2
            road_m = None
        else:
            s = m["s"] % tr.n
            d = tr.P[(s + 2) % tr.n] - tr.P[s - 2]
            d /= abs(d)
            sign = 1 if m.get("side", "left") == "left" else -1
            q = tr.P[s] + d * f.blocks(m.get("ahead_m", 0)) + tr.N[s] * sign * f.blocks(m.get("d_m", 0))
            x, z = q.real, q.imag
            road_m = self.ym[s]
        h = m["height"]
        if h.get("roof"):
            if road_m is not None:
                x, z = self.roof_edge(m, x, z, road_m)
            elif toward is not None:
                x, z = self.rock_edge(x, z, toward)
            metres = self.top_around(x, z, ROOF_R) + h.get("plus_m", 2)
        elif (math.floor(x), math.floor(z)) in self.open:
            metres = road_m + min(h["above_road_m"], self.open[(math.floor(x), math.floor(z))][1] - 1)
        else:
            # a trackside tower: its height over the road, and over the fence or hedge at its foot
            base = road_m if road_m is not None else self.G.bilinear(x, z)
            metres = max(base + h["above_road_m"], self.top_around(x, z, 1.5) + 1.0)
        return x, f.sea_y + metres / f.vscale + 1, z

    def top_around(self, x: float, z: float, r_m: float) -> float:
        r = max(1, round(r_m / self.f.scale))
        return max((v for dx in range(-r, r + 1) for dz in range(-r, r + 1)
                    if not math.isnan(v := self.S.at(math.floor(x) + dx, math.floor(z) + dz))), default=0.0)

    def roof_edge(self, m: dict, x: float, z: float, road_m: float) -> tuple[float, float]:
        """The roof's edge facing the track: from the asked point, step towards the road while the
        surface there is still a roof (5 m over the road); a camera on the edge sees over its own roof."""
        tr, f = self.tr, self.f
        s = m["s"] % tr.n
        sign = 1 if m.get("side", "left") == "left" else -1
        toward = -tr.N[s] * sign
        best = complex(x, z)
        for k in range(1, int(m.get("d_m", 0) / 0.5)):
            q = complex(x, z) + toward * f.blocks(k * 0.5)
            v = self.S.at(math.floor(q.real), math.floor(q.imag))
            if math.isnan(v) or v < road_m + 5:
                break
            best = q
        return best.real, best.imag

    def top_m(self, x: float, z: float, y_m: float) -> float:
        """What stands at a point, metres: the surface, or the ground inside a tunnel corridor below its roof."""
        c = (math.floor(x), math.floor(z))
        if c in self.open:
            road, clear = self.open[c]
            if y_m < road + clear:
                return road
        return self.S.at(*c)

    def clear(self, a: tuple, b: tuple) -> bool:
        f = self.f
        dist = math.dist((a[0], a[2]), (b[0], b[2]))
        n = max(2, int(dist / 0.5))
        for k in range(1, n):
            u = k / n
            if dist * u * f.scale < NEAR_M or dist * (1 - u) * f.scale < 3:
                continue          # the mount itself, and the car's own few metres
            x, y, z = (a[i] + (b[i] - a[i]) * u for i in range(3))
            y_m = f.metres(y - 1)
            t = self.top_m(x, z, y_m)
            if not math.isnan(t) and t > y_m + 0.5:
                return False
        return True

    @staticmethod
    def aim(a: tuple, b: tuple) -> tuple[float, float, float]:
        dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        yaw = math.degrees(math.atan2(-dx, dz))
        pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
        return round(yaw, 1), round(pitch, 1), math.dist(a, b)

    def rock_edge(self, x: float, z: float, toward: tuple) -> tuple[float, float]:
        """A mount given by a landmark: from its middle towards what it films, to where the roof or
        terrace ends (the surface falls 10 m below where it started)."""
        start = self.top_around(x, z, 2)
        d = complex(toward[0] - x, toward[2] - z)
        d /= abs(d)
        best = q = complex(x, z)
        for _ in range(int(400 / self.f.scale)):
            q += d * 0.5
            v = self.S.at(math.floor(q.real), math.floor(q.imag))
            if math.isnan(v) or v < start - 10:
                break
            best = q
        return best.real, best.imag

    def seen(self, eye: tuple, stations: list[int]) -> float:
        return sum(self.clear(eye, self.car(s)) for s in stations) / max(1, len(stations))

    def place(self, c: dict) -> tuple[tuple, int]:
        """The mount, raised a metre at a time (up to RAISE_M) until it sees the car on SEEN of its
        live range: real rooftop and trackside cameras stand on masts and towers for that."""
        n = self.tr.n
        rng = span(*(c.get("live") or c["covers"]), n, 10)
        mid = rng[len(rng) // 2]
        eye = self.mount(c["mount"], self.car(mid))
        if (math.floor(eye[0]), math.floor(eye[2])) in self.open:
            return eye, 0
        best = (self.seen(eye, rng), 0, eye)
        for r in range(1, RAISE_M + 1):
            if best[0] >= SEEN:
                break
            e = (eye[0], eye[1] + r / self.f.vscale, eye[2])
            v = self.seen(e, rng)
            if v > best[0] + 0.02:
                best = (v, r, e)
        return best[2], best[1]

    def where(self, x: float, z: float) -> str | None:
        for name, (x1, x2, _, _, z1, z2) in self.boxes.items():
            if x1 <= x <= x2 and z1 <= z <= z2:
                return name
        return None

    def resolve(self, c: dict) -> dict:
        f, n = self.f, self.tr.n
        eye, raised = self.place(c)
        x, y, z = eye
        lat, lon = f.latlon(x, z)
        inside = self.S.at(math.floor(x), math.floor(z))
        buried = not c["mount"]["height"].get("roof") and (math.floor(x), math.floor(z)) not in self.open \
            and not math.isnan(inside) and inside > f.metres(y - 1)
        aims, seen = [], 0
        for s in [s for s in span(*c["covers"], n) if s % STEP == 0]:   # on the edit's grid, across the line too
            car = self.car(s)
            yaw, pitch, dist = self.aim(eye, car)
            ok = self.clear(eye, car)
            seen += ok
            aims.append({"s": s, "yaw": yaw, "pitch": pitch, "m": round(dist * f.scale, 1), "clear": ok})
        live = [a for a in aims if c.get("live") and s_in(a["s"], c["live"], n)]
        return {"id": c["id"], "name": c["name"], "basis": c["basis"], "lens": c["lens"],
                "eye": [round(x, 2), round(y, 2), round(z, 2)], "tp": [round(x, 2), round(y - EYE, 2), round(z, 2)],
                "lat": round(lat, 6), "lon": round(lon, 6), "m_above_sea": round(f.metres(y - 1), 1),
                "on_landmark": self.where(x, z), "inside_a_building": buried, "raised_m": raised,
                "seen": round(seen / max(1, len(aims)), 2),
                "seen_live": round(sum(a["clear"] for a in live) / len(live), 2) if live else None,
                "live": c.get("live"), "covers": c["covers"], "aims": aims}


def edit(cams: list[dict], plan: list, n: int, min_m: int = 20) -> tuple[list, float]:
    """The lap cut between cameras: every STEP metres, the planned camera if it sees the car, else
    the one on air if it still does, else the nearest camera that does. Shots shorter than min_m are
    folded into the one before. -> ([from, to, camera], share of the lap where the car is seen)."""
    clear = {(c["id"], a["s"]): a["m"] for c in cams for a in c["aims"] if a["clear"]}
    picks, on, hits = [], None, 0
    for s in range(0, n, STEP):
        want = next((e[2] for e in plan if s_in(s, e[:2], n)), None)
        if want and (want, s) in clear:
            on = want
        elif on is None or (on, s) not in clear:
            near = sorted((m, cid) for (cid, ss), m in clear.items() if ss == s)
            on = near[0][1] if near else (want or on)
        hits += (on, s) in clear
        picks.append((s, on))
    shots = []
    for s, cid in picks:
        if shots and shots[-1][2] == cid:
            shots[-1][1] = s + STEP
        else:
            shots.append([s, s + STEP, cid])
    out = []
    for sh in shots:
        if out and (sh[1] - sh[0] < min_m or out[-1][2] == sh[2]):
            out[-1][1] = sh[1]
        else:
            out.append(sh)
    out[-1][1] = min(out[-1][1], n)
    return out, round(hits / len(picks), 3)


def s_in(s: int, r: list, n: int) -> bool:
    return (s - r[0]) % n <= (r[1] - r[0]) % n


def main() -> None:
    slug = sys.argv[1] if len(sys.argv) > 1 else "monaco05"
    ref = json.loads((circuit_dir(slug) / "cameras.json").read_text())
    cams = Cameras(slug)
    out = [cams.resolve(c) for c in ref["cameras"]]
    plan = sorted(([c["live"][0], c["live"][1], c["id"]] for c in ref["cameras"] if c.get("live")),
                  key=lambda e: (e[0] - (cams.tr.n - 200)) % cams.tr.n)
    cut, seen = edit(out, plan, cams.tr.n)
    doc = {"slug": slug, "reference": f"app/generators/circuits/{slug}/cameras.json",
           "angles": "Minecraft: yaw 0 = +z (south), 90 = -x (west); pitch positive looks down",
           "planned_edit": plan, "edit": cut, "edit_sees_car": seen, "cameras": out}
    path = out_dir(slug) / "cameras.json"
    path.write_text(json.dumps(doc, indent=1) + "\n")
    weak = [f"{c['id']} {c['seen_live'] if c['seen_live'] is not None else c['seen']:.0%}" for c in out
            if (c["seen_live"] if c["seen_live"] is not None else c["seen"]) < 0.8 or c["inside_a_building"]]
    say(f"{len(out)} cameras placed; the edit cuts {len(cut)} times and sees the car on {seen:.0%} of the lap; "
        + (f"sight under 80% or buried: {', '.join(weak)}" if weak else "every camera sees the car on 80% of its live range or more")
        + f" -> {path.relative_to(APP.parent)}", slug)


if __name__ == "__main__":
    main()
