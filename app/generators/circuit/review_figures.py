"""The review figures: measurements read from the saved world, for critics to read instead of scanning.

    PYTHONPATH=app python3 app/generators/circuit/review_figures.py <slug> [--no-floating]

Flush the world first (`bridge cmd "save-all flush"`). Writes app/out/circuit/<slug>/review_figures.json
and prints one line. Figures, not verdicts: `checks.py` turns them into pass/fail lines.

- pit_lane_steps: the lane's own surface (`pit.json`'s centre line, inside its half-width less a
  block at each edge), one height a column, a bottom slab counting half; every pair of neighbouring
  columns whose heights differ by a whole block or more is a step.
- fast_lane: every block from 1 m to 6 m over the fast lane's surface (`pit.lanes.fast_m` wide: by the
  track inside `pit.mirror`, by the pit wall outside it, the mirror's ramps left out).
- footbridges: for each bridge in `raceday.json`, found within 32 m of its station: the deck's height,
  the air under it over the road (metres), and on each side of the track the stair flight's top and
  foot against the deck and the ground.
- floating: `generators/floating.py` over the circuit's frame, its group counts and the largest groups.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Raster, circuit_dir, out_dir, say  # noqa: E402
from generators.circuit.strip import Track, in_range, interp, interp_c  # noqa: E402

SEE_THROUGH = {"air", "cave_air", "void_air", "light", "structure_void"}


def name_of(block: str) -> str:
    return block.removeprefix("minecraft:")


def top_height(block: str, y: int) -> float:
    """The height of a block's top: a bottom slab is half a block, anything else whole. A slab saved
    with no properties is in its default state, the bottom half (26.x saves store those as a bare name)."""
    b = name_of(block)
    if "_slab" in b and "type=top" not in b and "type=double" not in b:
        return y + 0.5
    return y + 1.0


def surface(world, x: int, z: int, y0: int, up: int = 3, down: int = 8):
    """(height of the top, block) of the first solid block from y0+up down to y0-down, or None."""
    for y in range(y0 + up, y0 - down - 1, -1):
        b = world.block(x, y, z)
        if name_of(b).split("[")[0] not in SEE_THROUGH and "water" not in b:
            return top_height(b, y), name_of(b)
    return None


class Lane:
    """The pit lane's centre line from pit.json: centre, unit normal away from the track, road y."""

    def __init__(self, tr: Track, pit: dict):
        self.tr, self.pit = tr, pit
        self.C = [complex(*c) for c in pit["centre"]]
        self.sign = 1 if pit["side"] == "left" else -1
        self.hw = pit["half_width_m"]

    def at(self, u: int):
        C = self.C
        dirn = C[min(len(C) - 1, u + 1)] - C[max(0, u - 1)]
        dirn = dirn / abs(dirn)
        nl = dirn * -1j if self.sign > 0 else dirn * 1j
        return C[u], nl, self.tr.f.y(self.pit["y_m"][u])


def lane_cells(tr: Track, lane: Lane, d_range):
    """{(x, z): (lane station, y)} for the columns between d_range(s) = (lo, hi) metres along the normal."""
    f = tr.f
    cells = {}
    for u, s in enumerate(lane.pit["s"]):
        rng = d_range(s)
        if rng is None:
            continue
        c, nl, y = lane.at(u)
        d = rng[0]
        while d <= rng[1] + 1e-9:
            q = c + nl * f.blocks(d)
            cells.setdefault((math.floor(q.real), math.floor(q.imag)), (s, y))
            d += f.scale / 2
    return cells


def pit_lane_steps(tr: Track, lane: Lane, world) -> dict:
    edge = tr.f.scale  # a block in from each edge: the edge columns are the wall's and the kerb's
    cells = lane_cells(tr, lane, lambda s: (-lane.hw + edge, lane.hw - edge))
    tops = {xz: surface(world, xz[0], xz[1], y) for xz, (s, y) in cells.items()}
    steps, seen = [], set()
    for (x, z), t in tops.items():
        if t is None:
            continue
        for nx, nz in ((x + 1, z), (x, z + 1)):
            o = tops.get((nx, nz))
            if o is None or abs(o[0] - t[0]) < 1.0 or ((x, z), (nx, nz)) in seen:
                continue
            seen.add(((x, z), (nx, nz)))
            lo, hi = ((x, z), t), ((nx, nz), o)
            if o[0] < t[0]:
                lo, hi = hi, lo
            steps.append({"s": cells[(x, z)][0], "low": [lo[0][0], math.floor(lo[1][0] - 0.5), lo[0][1]],
                          "high": [hi[0][0], math.floor(hi[1][0] - 0.5), hi[0][1]],
                          "rise_blocks": hi[1][0] - lo[1][0], "high_block": hi[1][1]})
    steps.sort(key=lambda st: ((st["s"] - lane.pit["from"]) % tr.n, st["low"]))
    walls = [st for st in steps if st["rise_blocks"] >= 2]
    steps = [st for st in steps if st["rise_blocks"] < 2]
    return {"columns": len(cells), "no_surface": sum(1 for t in tops.values() if t is None),
            "steps": len(steps), "standing_in_lane": len(walls),
            "about": "steps: neighbouring surface columns a block or 1.5 apart; standing_in_lane: 2 blocks "
                     "or more, a wall, post or light inside the lane's width",
            "where": steps, "standing_where": walls}


def fast_lane(tr: Track, lane: Lane, world) -> dict:
    pit = tr.cfg["pit"]
    fast = (pit.get("lanes") or {}).get("fast_m")
    if not fast:
        return {"skipped": "no fast lane in the pit config"}
    mir = pit.get("mirror")
    hw, f = lane.hw, tr.f

    def band(s):
        if mir:
            r = mir.get("ramp", 10.0)
            if in_range(s, mir["from"] - r, mir["from"] + r, tr.n) or in_range(s, mir["to"] - r, mir["to"] + r, tr.n):
                return None  # the divider crosses over here
            if in_range(s, mir["from"], mir["to"], tr.n):
                return (hw - fast, hw - f.scale)    # away from the track: the harbour half
        return (-hw + f.scale, -hw + fast)          # by the track

    cells = lane_cells(tr, lane, band)
    lo, hi = round(1.0 / f.vscale), round(6.0 / f.vscale)
    hits, blocks = [], {}
    for (x, z), (s, y) in cells.items():
        t = surface(world, x, z, y)
        base = math.floor(t[0]) if t else y + 1     # the first block of air over the surface
        for yy in range(base + lo - 1, base + hi):
            b = name_of(world.block(x, yy, z))
            if b.split("[")[0] in SEE_THROUGH:
                continue
            hits.append({"s": s, "at": [x, yy, z], "m_up": round((yy - base + 1) * f.vscale, 1), "block": b})
            k = b.split("[")[0]
            blocks[k] = blocks.get(k, 0) + 1
    hits.sort(key=lambda h: ((h["s"] - lane.pit["from"]) % tr.n, h["at"]))
    return {"columns": len(cells), "band_m": [1.0, 6.0], "cells_in_band": len(hits),
            "blocks": dict(sorted(blocks.items(), key=lambda kv: -kv[1])), "where": hits[:200]}


def footbridges(tr: Track, world, slug: str) -> dict:
    cfg = json.loads((circuit_dir(slug) / "raceday.json").read_text())
    f, Y, n = tr.f, tr.t["y_m"], tr.n
    G = Raster.load(f, "ground")

    def at_lat(s, d):
        p, nn = interp_c(tr.P, s % n), interp_c(tr.N, s % n)
        q = p + nn / abs(nn) * f.blocks(d)
        return math.floor(q.real), math.floor(q.imag)

    def deck_over(s):
        x, z = at_lat(s, 0.0)
        y = f.y(interp(Y, s % n))
        for yy in range(y + 2, y + 40):
            if name_of(world.block(x, yy, z)).split("[")[0] not in SEE_THROUGH:
                return yy, y
        return None

    out = []
    for b in cfg.get("footbridges", []):
        found = []
        s = b["s"] - 32.0
        while s <= b["s"] + 32.0:
            got = deck_over(s)
            if got:
                found.append((s, *got))
            s += f.scale / 2
        if not found:
            out.append({"asked_s": b["s"], "found": False})
            continue
        mid = found[len(found) // 2]
        s0, deck, road = mid
        flights = {}
        width = cfg.get("footbridge", {}).get("width_m", 3.0)
        for side, sg in (("left", 1), ("right", -1)):
            d = 0.0      # the deck's end on this side: walk out along it
            while d < 60 and name_of(world.block(*at_lat_y(at_lat, s0, sg * (d + f.scale / 2), deck))).split("[")[0] not in SEE_THROUGH:
                d += f.scale / 2
            x, z = at_lat(s0, sg * d)
            g = G.at(x, z)
            drop_m = (deck - (f.y(g) if g == g else f.sea_y)) * f.vscale
            reach = drop_m * f.vscale / f.scale + 3.0     # a flight runs a block out for each block down
            stairs = []
            a = -(width / 2 + reach)
            while a <= width / 2 + reach:
                dd = d - 3.0
                while dd <= d + reach:
                    x, z = at_lat(s0 + a, sg * dd)
                    for yy in range(deck - 40, deck + 1):
                        if "_stairs" in world.block(x, yy, z):
                            g = G.at(x, z)
                            stairs.append((yy, f.y(g) if g == g else f.sea_y))
                    dd += f.scale / 2
                a += f.scale / 2
            flights[side] = {"deck_end_m": round(d, 1)}
            if stairs:
                top = max(y for y, _ in stairs)
                foot, ground = min(stairs)
                flights[side].update({"stair_blocks": len(set(stairs)), "top_below_deck": deck - top,
                                      "foot_over_ground": foot - ground})
            else:
                flights[side]["stair_blocks"] = 0
        out.append({"asked_s": b["s"], "found": True, "s": round(s0, 1), "deck_y": deck,
                    "clear_m": round((deck - road - 1) * f.vscale, 1), "stairs": flights})
    return {"bridges": out}


def at_lat_y(at_lat, s, d, y):
    x, z = at_lat(s, d)
    return x, y, z


def floating(slug: str) -> dict:
    fr = json.loads((circuit_dir(slug) / "frame.json").read_text())
    box = [fr["x0"], fr["z0"], fr["x0"] + fr["cols"] - 1, fr["z0"] + fr["rows"] - 1]
    run = subprocess.run([sys.executable, str(APP / "generators" / "floating.py"), "--box", *map(str, box)],
                         cwd=APP, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(APP)})
    from bridge import worlds
    path = APP / "out" / "floating" / f"{worlds.level()}_box.json"
    if run.returncode not in (0, 1) or not path.is_file():
        return {"error": (run.stderr or run.stdout).strip().splitlines()[-1:]}
    d = json.loads(path.read_text())
    groups = d["groups"]
    return {"box": box, "groups": len(groups), "blocks": sum(g["blocks"] for g in groups),
            "leaves_only": len(d["leaves_only"]), "afloat_on_water": len(d["afloat"]),
            "largest": groups[:20], "detail": str(path.relative_to(APP.parent))}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--no-floating", action="store_true", help="skip the whole-frame floating scan (a minute or two)")
    a = ap.parse_args()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge import worlds
    from bridge.region import World
    tr = Track(a.slug)
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    pit = json.loads((out_dir(a.slug) / "pit.json").read_text())
    lane = Lane(tr, pit)
    figures = {"slug": a.slug, "world": worlds.level(),
               "read_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "pit_lane_steps": pit_lane_steps(tr, lane, world),
               "fast_lane": fast_lane(tr, lane, world),
               "footbridges": footbridges(tr, world, a.slug)}
    if not a.no_floating:
        figures["floating"] = floating(a.slug)
    path = out_dir(a.slug) / "review_figures.json"
    path.write_text(json.dumps(figures, indent=1) + "\n")
    st, fl = figures["pit_lane_steps"], figures["fast_lane"]
    fb = figures["footbridges"]["bridges"]
    stairs_ok = sum(1 for b in fb if b.get("found") and all(v.get("stair_blocks") for v in b["stairs"].values()))
    fo = figures.get("floating", {})
    say(f"review figures: {st['steps']} pit-lane steps and {st['standing_in_lane']} columns with something "
        f"standing in the lane, over {st['columns']} columns; "
        f"{fl.get('cells_in_band', '-')} blocks 1-6 m over the fast lane; "
        f"{stairs_ok}/{len(fb)} footbridges with stairs both sides, clearance "
        f"{', '.join(str(b.get('clear_m', '?')) for b in fb)} m; "
        + (f"{fo.get('groups', '?')} floating groups ({fo.get('blocks', '?')} blocks); " if fo else "")
        + f"detail {path.relative_to(APP.parent)}")


if __name__ == "__main__":
    main()
