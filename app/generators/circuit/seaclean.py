"""Clear the scan's leftovers from the open water: solid patches standing in the sea that are no boat.

    PYTHONPATH=app python3 app/generators/circuit/seaclean.py <slug> plan|write --osm <map> [--server-stopped]

The ground pass lays the sea where the ground model is at sea level; the laser scan's surface over it
(moored boats, buoys, scan noise, decks the classifier kept) went in as boats (`boats.py`) or, in early
passes, as buildings and false islands. Here every 6-connected patch of solid blocks at or over sea
level on columns with water just under sea level (floating) is found, and it goes (water at sea level and under, air above) unless:
  - it touches a solid block on a column that is solid under sea level (moored to a quay, a pier, the shore),
  - most of it is a boat the boats pass plans,
  - it is in the track strip, a keep box (raceday.json) or a landmark's box, or
  - it is bigger than BIG cells (a real structure the ground model missed: left for a person to judge).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import deque
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import circuit_dir, out_dir, say, write_pass  # noqa: E402
from generators.circuit.ground import SEA, Ground  # noqa: E402

BIG = 6000
TOP = 60            # no patch over the sea stands higher than this
FLUID = {"air", "cave_air", "water", "bubble_column", "kelp", "kelp_plant", "seagrass", "tall_seagrass"}
RUBBLE = {"stone", "andesite", "cobblestone", "mossy_cobblestone", "tuff", "gravel", "diorite", "granite", "dirt",
          "sand", "clay", "smooth_stone", "polished_andesite"}
SIX = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))


def base(s: str) -> str:
    return s.removeprefix("minecraft:").split("[")[0]


def find(slug: str, osm: str, rdir: Path) -> tuple[dict, dict]:
    from bridge.region import World
    from generators.circuit.boats import Boats
    g = Ground(slug, osm)
    f = g.f
    sea_y = f.sea_y
    cols = g.cols

    def sea(x, z):
        c, r = x - f.x0, z - f.z0
        return 0 <= c < cols and 0 <= r < g.rows and g.kind[r * cols + c] == SEA

    keep = [tuple(k) for k in json.loads((circuit_dir(slug) / "raceday.json").read_text()).get("keep", [])]
    for p in (out_dir(slug) / "landmarks").glob("*_scan.json"):
        d = json.loads(p.read_text())
        keep.append((d["x1"], d["z1"], d["x2"], d["z2"]))
    mp = out_dir(slug) / "strip_mask.json"
    mask = {tuple(map(int, k.split(","))) for k in json.loads(mp.read_text())} if mp.exists() else set()
    boats = Boats(slug, osm)
    from generators.circuit.common import regions
    boat_cols = set()
    for box in regions(f.box):
        boat_cols |= {(c[0], c[2]) for c in boats.cells_for(box)}

    w = World(rdir)
    solid = {}
    under = set()   # columns with water just under sea level
    for r in range(g.rows):
        if r % 256 == 0:
            w = World(rdir)   # let the last rows' chunks go
        z = f.z0 + r
        for c in range(cols):
            if not g.area[r * cols + c]:
                continue
            x = f.x0 + c
            if base(w.block(x, sea_y - 1, z)) != "water":
                continue   # land, a quay or a hull under sea level: not floating
            under.add((x, z))
            air = 0
            for y in range(sea_y, TOP):
                b = base(w.block(x, y, z))
                if b in FLUID:
                    air += 1
                    if air >= 4:
                        break
                    continue
                air = 0
                solid[(x, y, z)] = b
    fig = {"solid_cells": len(solid), "patches": 0, "cleared": 0, "moored": 0, "boats": 0, "kept_box": 0,
           "big": 0}
    out = {}
    seen = set()
    for start in solid:
        if start in seen:
            continue
        comp, q, moored = [], deque([start]), False
        seen.add(start)
        while q:
            p = q.popleft()
            comp.append(p)
            for dx, dy, dz in SIX:
                n = (p[0] + dx, p[1] + dy, p[2] + dz)
                if n in seen:
                    continue
                if n in solid:
                    seen.add(n)
                    q.append(n)
                elif dy == 0 and (n[0], n[2]) not in under and base(w.block(*n)) not in FLUID:
                    moored = True   # touches something standing on land or a quay
        fig["patches"] += 1
        if moored:
            fig["moored"] += 1
            continue
        if sum(1 for p in comp if (p[0], p[2]) in boat_cols) * 2 > len(comp):
            fig["boats"] += 1
            continue
        rubble = all(solid[p] in RUBBLE for p in comp)   # bare rock and scan grit: no one's design
        if any((p[0], p[2]) in mask or (not rubble and any(a <= p[0] <= b and cz <= p[2] <= d
                                                            for a, cz, b, d in keep))
               for p in comp):
            fig["kept_box"] += 1
            continue
        if len(comp) > BIG:
            fig["big"] += 1
            continue
        fig["cleared"] += 1
        for p in comp:
            out[p] = "water" if p[1] <= sea_y else "air"
    shoals(g, rdir, out, fig)
    return out, fig


NATURAL = {"sand", "gravel", "clay", "dirt", "grass_block", "mud", "coarse_dirt", "rooted_dirt", "moss_block",
           "short_grass", "tall_grass", "fern", "dandelion", "poppy"}
TREE = ("_leaves", "_log", "_wood", "bamboo", "vine")


def shoals(g, rdir: Path, out: dict, fig: dict) -> None:
    """On the sea's columns (the ground model's), natural ground at or over sea level is a bank the
    scan's boats left (the hull is a boat, the sand round it is not): it goes down to the planned floor,
    water over it; trees standing on the water go too."""
    from bridge.region import World
    f, cols = g.f, g.cols
    sea_y = f.sea_y
    w = World(rdir)
    n_cols = n_trees = 0
    for r in range(g.rows):
        if r % 256 == 0:
            w = World(rdir)
        z = f.z0 + r
        for c in range(cols):
            j = r * cols + c
            if g.kind[j] != SEA or not g.area[j]:
                continue
            x = f.x0 + c
            top = None
            for y in range(sea_y + 24, g.top[j], -1):
                b = base(w.block(x, y, z))
                if b in FLUID:
                    continue
                if b.endswith(TREE):
                    out[(x, y, z)] = "water" if y <= sea_y else "air"
                    n_trees += 1
                    continue
                top = (y, b)
                break
            if top is None or top[0] < sea_y or top[1] not in NATURAL:
                continue
            for y in range(g.top[j] + 1, top[0] + 1):
                if base(w.block(x, y, z)) in NATURAL | {"stone"}:
                    out[(x, y, z)] = "water" if y <= sea_y else "air"
            n_cols += 1
    fig["shoal_columns"] = n_cols
    fig["tree_cells_on_water"] = n_trees


BED = {"sand", "gravel", "clay", "mud", "tuff", "stone", "dirt", "water", "air", "seagrass", "tall_seagrass",
       "kelp", "kelp_plant"}


def bed(slug: str, osm: str, rdir: Path) -> tuple[dict, dict]:
    """Every sea column's floor set to the ground design as it is now, whatever earlier designs left:
    only sea-bed blocks, water and air are touched (never a hull, a pier or a wall)."""
    from bridge.region import World
    from generators.circuit.ground import DEEP_MIX, MAX_DEPTH_M, SEABED_MIX, pick
    g = Ground(slug, osm)
    f, cols, sea_y = g.f, g.cols, g.f.sea_y
    deep_y = sea_y - round(MAX_DEPTH_M / f.vscale)
    out, n = {}, 0
    w = World(rdir)
    for r in range(g.rows):
        if r % 256 == 0:
            w = World(rdir)
        z = f.z0 + r
        for c in range(cols):
            j = r * cols + c
            if g.kind[j] != SEA or not g.area[j]:
                continue
            x, top = f.x0 + c, g.top[j]
            want = {(x, top, z): pick(DEEP_MIX if top <= deep_y else SEABED_MIX, x // 2, z // 2)}
            for y in range(top + 1, sea_y + 1):
                want[(x, y, z)] = "water"
            for y in range(top - 6, top):
                want[(x, y, z)] = "stone"
            ch = False
            for cell, b in want.items():
                cur = base(w.block(*cell))
                if cur != b and cur in BED and not (cell[1] < top and cur not in ("air", "water")):
                    out[cell] = b
                    ch = True
            n += ch
    return out, {"bed_columns": n, "bed_cells": len(out)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--osm", required=True)
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    ap.add_argument("--bed", action="store_true", help="instead: set the sea floor to the ground design")
    a = ap.parse_args()
    here = os.getcwd()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    rdir = Path(region_dir()).resolve()
    os.chdir(here)
    if a.bed:
        out, fig = bed(a.slug, a.osm, rdir)
    else:
        out, fig = find(a.slug, a.osm, rdir)
    if a.bed and a.what == "plan":
        say(f"sea bed: {fig['bed_columns']:,} columns, {fig['bed_cells']:,} cells", a.slug, fig, "seabed_plan")
        return
    if a.what == "plan":
        say(f"sea clean: {fig['cleared']:,} patches, {fig['shoal_columns']:,} sand-bank columns, "
            f"{fig['tree_cells_on_water']:,} tree cells on the water ({len(out):,} cells); kept {fig['moored']:,} moored, "
            f"{fig['boats']:,} boats, {fig['kept_box']:,} in kept boxes, {fig['big']:,} big", a.slug, fig,
            "seaclean_plan")
        return
    from generators.circuit.ground import Ground
    box = Ground(a.slug, a.osm).f.box
    got = write_pass(a.slug, f"{a.slug}-seaclean", a.say or f"{a.slug}: scan leftovers cleared from the sea",
                     "claude", lambda b: {k: v for k, v in out.items()
                                          if b[0] <= k[0] <= b[2] and b[1] <= k[2] <= b[3]}, box,
                     sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "DrDonut review docs/reviews/monaco05_drdonut.md"],
                     server_stopped=a.server_stopped)
    say(f"sea clean written: {fig.get('cleared', fig.get('bed_columns', 0)):,} patches or columns, {got['cells']:,} cells", a.slug, {**fig, **got},
        "seaclean_write")


if __name__ == "__main__":
    main()
