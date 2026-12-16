"""Read a circuit's simulation pack (generators/sim_pack.py) for simulations and tests.

    from bridge.simtrack import Track
    t = Track.load("monaco")
    t.length                      # metres round the lap (s = 0 at F1's control line)
    t.at(1200.5)                  # (x, y, z) in world blocks, interpolated
    t.heading(1200.5)             # degrees, atan2(dz, dx)
    t.s_of(2146, 10909)           # nearest lap distance to a world point, and how far off it is
    t.value("speed_kmh", 1200.5)  # any column of track.csv, interpolated (None where unknown)
    t.corners, t.timing_lines, t.pit_lane, t.fia   # facts from track.json
    t.corner_at(1200.5)           # the numbered corner nearest that distance

Standard library only.
"""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
SIM = APP / "out" / "sim"


class Track:
    def __init__(self, rows: list[dict], facts: dict):
        self.rows = rows
        self.facts = facts
        self.length = len(rows)
        self._grid: dict | None = None

    @classmethod
    def load(cls, slug: str, root: Path = SIM) -> "Track":
        d = Path(root) / slug
        if not (d / "track.csv").exists():
            raise FileNotFoundError(f"no sim pack for {slug}: run generators/sim_pack.py {slug}")
        rows = []
        with open(d / "track.csv") as fh:
            for r in csv.DictReader(fh):
                rows.append({k: (float(v) if v != "" else None) for k, v in r.items()})
        return cls(rows, json.loads((d / "track.json").read_text()))

    def __getattr__(self, name):
        if name in ("corners", "marshal_lights", "marshal_sectors", "timing_lines", "pit_lane", "fia", "pit_loss_s"):
            return self.facts.get(name)
        raise AttributeError(name)

    def _pair(self, s: float):
        s %= self.length
        i = int(s)
        return self.rows[i], self.rows[(i + 1) % self.length], s - i

    def value(self, column: str, s: float):
        a, b, u = self._pair(s)
        va, vb = a.get(column), b.get(column)
        if va is None or vb is None:
            return va if u < 0.5 else vb
        return va + (vb - va) * u

    def at(self, s: float) -> tuple[float, float | None, float]:
        a, b, u = self._pair(s)
        x = a["x"] + (b["x"] - a["x"]) * u
        z = a["z"] + (b["z"] - a["z"]) * u
        y = self.value("y", s)
        return x, y, z

    def heading(self, s: float) -> float:
        a, b, _ = self._pair(s)
        return math.degrees(math.atan2(b["z"] - a["z"], b["x"] - a["x"]))

    def s_of(self, x: float, z: float) -> tuple[int, float]:
        if self._grid is None:
            self._grid = {}
            for i, r in enumerate(self.rows):
                self._grid.setdefault((int(r["x"] // 16), int(r["z"] // 16)), []).append(i)
        gx, gz = int(x // 16), int(z // 16)
        for reach in (1, 3, 8, 40):
            cand = [i for dx in range(-reach, reach + 1) for dz in range(-reach, reach + 1)
                    for i in self._grid.get((gx + dx, gz + dz), [])]
            if cand:
                i = min(cand, key=lambda k: (self.rows[k]["x"] - x) ** 2 + (self.rows[k]["z"] - z) ** 2)
                return i, math.hypot(self.rows[i]["x"] - x, self.rows[i]["z"] - z)
        return 0, math.inf

    def corner_at(self, s: float):
        cs = self.corners or []
        if not cs:
            return None
        d = lambda c: min(abs(c["s"] - s), self.length - abs(c["s"] - s))
        return min(cs, key=d)
