"""Bring a pass already in the world up to its changed design, without undoing anything laid over it since.

    PYTHONPATH=app python3 app/generators/circuit/rework.py <slug> buildings|ground --osm <map> \
        [--since HEAD] plan|write [--server-stopped] [--say "..."]

The pass's design as committed at `--since` (its script and the circuit's styles.json, read from git)
is laid out beside the design in the working tree, region by region. A cell is written only where the
two differ and the world still holds what the old design put there: a landmark, the race-day kit, a
tree or any later pass that has replaced it is left alone. A cell only the new design has (a lift
housing on a roof) goes in only where that column's old cells are still in the world and the cell is
air; a cell only the old design had is cleared only where it is still there. One line out; figures in
out/circuit/<slug>/rework_<pass>.json.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
REPO = APP.parent
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, circuit_dir, out_dir, say, write_pass  # noqa: E402

SCRIPTS = {"buildings": "app/generators/circuit/buildings.py", "ground": "app/generators/circuit/ground.py",
           "boats": "app/generators/circuit/boats.py", "trees": "app/generators/circuit/trees.py"}


def base(b: str | None) -> str:
    return (b or "air").removeprefix("minecraft:").split("[")[0]


def old_module(slug: str, what: str, rev: str):
    src = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{SCRIPTS[what]}"], capture_output=True,
                         text=True, check=True).stdout
    p = out_dir(slug) / f"_old_{what}.py"
    p.write_text(src)
    spec = importlib.util.spec_from_file_location(f"_old_{what}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def old_styles(slug: str, rev: str) -> dict:
    rel = (circuit_dir(slug) / "styles.json").resolve().relative_to(REPO)
    src = subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{rel}"], capture_output=True, text=True,
                         check=True).stdout
    return json.loads(src)


def make(slug: str, what: str, osm: str, rev: str):
    if what == "buildings":
        from generators.circuit.buildings import Buildings
        old = old_module(slug, what, rev).Buildings(slug, osm)
        old.cfg = old_styles(slug, rev)
        return old, Buildings(slug, osm)
    if what == "trees":
        from generators.circuit.trees import Trees
        return old_module(slug, what, rev).Trees(slug, osm), Trees(slug, osm)
    if what == "boats":
        from generators.circuit.boats import Boats
        return old_module(slug, what, rev).Boats(slug, osm), Boats(slug, osm)
    from generators.circuit.ground import Ground
    return old_module(slug, what, rev).Ground(slug, osm), Ground(slug, osm)


def changed(old_for, new_for, region_dir: Path, fig: dict, ground_y=None, below="keep", free=("air",),
            need_column=True):
    """ground_y(x, z): with it, a cell only the old design had is cleared only above that height (a
    building taken away leaves the ground it stood on)."""
    from bridge.region import World

    def cells_for(box):
        w = World(region_dir)   # a fresh reader a box: the last box's chunks are let go
        old, new = old_for(box), new_for(box)
        out = {}
        cols_ok: dict = {}

        def column_intact(x, z):
            if (x, z) not in cols_ok:
                mine = [(c, b) for c, b in old_cols.get((x, z), [])]
                cols_ok[(x, z)] = bool(mine) and all(base(w.block(*c)) == base(b) for c, b in mine[:6])
            return cols_ok[(x, z)]
        old_cols: dict = {}
        for c, b in old.items():
            old_cols.setdefault((c[0], c[2]), []).append((c, b))
        for c, b in new.items():
            o = old.get(c)
            if o is not None and base(o) == base(b) and o == b:
                continue
            cur = base(w.block(*c))
            if o is not None:
                if cur == base(o):
                    out[c] = b
                else:
                    fig["kept"] += 1
            elif cur in free and (not need_column or column_intact(c[0], c[2])):
                out[c] = b
            else:
                fig["kept"] += 1
        for c, o in old.items():
            if c not in new and base(w.block(*c)) == base(o):
                if ground_y is not None and c[1] <= ground_y(c[0], c[2]):
                    if below != "keep":
                        out[c] = below   # under the new ground: filled, never a pocket of air
                    continue
                out[c] = "air"
        fig["changed"] += len(out)
        return out
    return cells_for


REPAIR_BELOW = 0.9
TRACK_BLOCKS = {"smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block", "lodestone",
                "chiseled_tuff"}


def repair(b, slug: str, region_dir: Path, fig: dict):
    """cells_for(box): every building whose first cell is in the box and whose planned blocks the world
    holds less than REPAIR_BELOW of, written whole; never in the strip, a keep box or a landmark's box,
    and never over a track block."""
    from bridge.region import World
    from generators.circuit.common import out_dir
    keep = [tuple(k) for k in json.loads((circuit_dir(slug) / "raceday.json").read_text()).get("keep", [])]
    for p in (out_dir(slug) / "landmarks").glob("*_scan.json"):
        d = json.loads(p.read_text())
        keep.append((d["x1"], d["z1"], d["x2"], d["z2"]))
    mask = set()
    mp = out_dir(slug) / "strip_mask.json"
    if mp.exists():
        mask = {tuple(map(int, k.split(","))) for k in json.loads(mp.read_text())}

    def base(s):
        return s.removeprefix("minecraft:").split("[")[0]

    def cells_for(box):
        x1, z1, x2, z2 = box
        w = World(region_dir)
        out = {}
        for bid, district, cells, tags in b.items:
            x, z = min(cells)
            if not (x1 <= x <= x2 and z1 <= z <= z2):
                continue
            plan = b.building(bid, district, cells, tags)
            if not plan:
                continue
            held = sum(1 for c, v in plan.items() if base(w.block(*c)) == base(v))
            if held >= REPAIR_BELOW * len(plan):
                continue
            n = 0
            for c, v in plan.items():
                if (c[0], c[2]) in mask or any(a <= c[0] <= bb and cz <= c[2] <= d for a, cz, bb, d in keep):
                    continue
                got = base(w.block(*c))
                if got in TRACK_BLOCKS or got == base(v):
                    continue
                out[c] = v
                n += 1
            fig["repaired"] = fig.get("repaired", 0) + 1
            fig["changed"] += n
        return out
    return cells_for


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=sorted(SCRIPTS))
    ap.add_argument("action", choices=["plan", "write", "repair-plan", "repair"],
                    help="repair: buildings only; rewrite whole any building the world holds less than "
                         "REPAIR_BELOW of (a building an earlier pass left half-written reads as pillars)")
    ap.add_argument("--osm", required=True)
    ap.add_argument("--since", default="HEAD")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    a = ap.parse_args()
    f = Frame.load(a.slug)
    old, new = make(a.slug, a.what, a.osm, a.since)
    here = os.getcwd()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    rdir = Path(region_dir()).resolve()
    os.chdir(here)
    fig = {"changed": 0, "kept": 0}
    gy = None
    if a.what == "buildings":
        G = new.G
        gy = lambda x, z: f.y(G.at(x, z)) if G.at(x, z) == G.at(x, z) else -10 ** 6   # noqa: E731
    below = "keep"
    if a.what == "trees":   # a tree taken away leaves the ground under it
        from generators.circuit.common import Raster
        G = Raster.load(f, "ground")
        gy = lambda x, z: f.y(G.at(x, z)) if G.at(x, z) == G.at(x, z) else -10 ** 6   # noqa: E731
    if a.what == "boats":
        gy = lambda x, z: f.sea_y   # noqa: E731
        below = "water"   # an old hull under the water line goes back to sea
    if a.what == "ground":
        top, cols, x0, z0 = new.top, new.cols, f.x0, f.z0
        gy = lambda x, z: top[(z - z0) * cols + (x - x0)]   # noqa: E731
        below = "stone"
    loose = a.what == "boats"   # a hull goes into open water or air, wherever the old one lay
    free = ("air", "water") if loose else ("air",)
    if a.what == "ground":   # the ground's own fill (stone, the sea bed's blocks, water) may be reshaped
        free = ("air", "water", "stone", "sand", "gravel", "clay", "mud", "tuff", "dirt")
    cells_for = changed(old.cells_for, new.cells_for, rdir, fig, gy, below, free, not loose)
    if a.action.startswith("repair"):
        if a.what != "buildings":
            raise SystemExit("repair is for buildings")
        cells_for = repair(new, a.slug, rdir, fig)
    if a.action in ("plan", "repair-plan"):
        from generators.circuit.common import regions
        for box in regions(f.box):
            cells_for(box)
        if a.action == "repair-plan":
            say(f"repair: {fig.get('repaired', 0)} buildings, {fig['changed']:,} cells", a.slug, fig, "rework_repair")
            return
        say(f"rework {a.what}: {fig['changed']:,} cells to change, {fig['kept']:,} left as later passes made them",
            a.slug, fig, f"rework_{a.what}")
        return
    got = write_pass(a.slug, f"{a.slug}-{a.what}-rework", a.say or f"{a.slug}: {a.what} brought up to the review",
                     "keralis" if a.what == "buildings" else "claude", cells_for, f.box,
                     skills=["keralis-build", "fwhip-critique"] if a.what == "buildings" else ["fwhip-critique"],
                     sources=["OpenStreetMap (ODbL)", "IGN LiDAR HD (Etalab Open Licence 2.0)",
                              "IGN aerial photos (IGN-F / Geoportail)", "fwhip review docs/reviews/monaco05_fwhip.md"],
                     server_stopped=a.server_stopped)
    say(f"rework {a.what} written: {got['cells']:,} cells; {fig['kept']:,} left as later passes made them",
        a.slug, {**fig, **got}, f"rework_{a.what}")


if __name__ == "__main__":
    main()
