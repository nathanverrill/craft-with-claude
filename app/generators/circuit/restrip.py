"""Move a track strip after its config changes (a pit lane rerouted, a run-off moved), without
leaving the old strip behind or a building over the new one.

    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> plan          # saves the new mask
    PYTHONPATH=app python3 app/generators/circuit/restrip.py <slug> --old-mask <old strip_mask.json> \
        --osm <map> [--landmarks-except Casino] [--keep X1 Z1 X2 Z2 ...] --server-stopped
    PYTHONPATH=app python3 app/generators/circuit/strip.py <slug> write --server-stopped

Columns the old strip owned and the new one does not are cleared up to the old strip's top, then
get their ground, buildings (the town, and landmark shells unless named in --landmarks-except) and
trees back, from the same scripts that laid them. Columns the new strip takes lose the buildings
that stood in them (the strip clears only a few metres over its road). Boxes given with --keep
(a landmark built by hand) are left alone. Then write the strip itself.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, say, write_pass  # noqa: E402
from generators.circuit.strip import load_mask  # noqa: E402


def columns(old: dict, new: dict) -> tuple[set, set]:
    """(freed, taken): columns only the old strip owned, and columns only the new one owns."""
    return set(old) - set(new), set(new) - set(old)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--old-mask", required=True)
    ap.add_argument("--osm", required=True)
    ap.add_argument("--landmarks-except", nargs="*", default=[])
    ap.add_argument("--keep", type=int, nargs="*", default=[], help="boxes X1 Z1 X2 Z2 left alone")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--say")
    a = ap.parse_args()
    f = Frame.load(a.slug)
    old = {tuple(map(int, k.split(","))): tuple(v) for k, v in json.loads(Path(a.old_mask).read_text()).items()}
    new = load_mask(a.slug)
    freed, taken = columns(old, new)
    keep = [a.keep[i:i + 4] for i in range(0, len(a.keep), 4)]

    def kept(x, z):
        return any(x1 <= x <= x2 and z1 <= z <= z2 for x1, z1, x2, z2 in keep)

    freed = {c for c in freed if not kept(*c)}
    taken = {c for c in taken if not kept(*c)}
    from generators.circuit.buildings import Buildings
    from generators.circuit.ground import Ground
    from generators.circuit.trees import Trees
    ground = Ground(a.slug, a.osm)
    town = Buildings(a.slug, a.osm)
    shells = Buildings(a.slug, a.osm, a.landmarks_except)
    trees = Trees(a.slug, a.osm)
    touched = freed | taken
    built: dict = {}
    for b in (town, shells):
        for bid, d, cells, tags in b.items:
            if cells & touched:
                for k, v in b.building(bid, d, cells, tags).items():
                    if (k[0], k[2]) in touched:
                        built[k] = v
    say(f"restrip: {len(freed):,} columns freed, {len(taken):,} taken; {len(built):,} building cells in them")

    def cells_for(box):
        x1, z1, x2, z2 = box
        out = {}
        for (x, z) in freed:
            if x1 <= x <= x2 and z1 <= z <= z2:
                lo, hi = old[(x, z)][0], old[(x, z)][1]
                for y in range(lo, hi + 13):
                    out[(x, y, z)] = "air"
        for k, v in ground.cells_for(box).items():
            if (k[0], k[2]) in freed:
                out[k] = v
        for (x, y, z), v in built.items():
            if not (x1 <= x <= x2 and z1 <= z <= z2):
                continue
            if (x, z) in freed:
                out[(x, y, z)] = v
            elif (x, z) in taken and y > new[(x, z)][1]:
                out[(x, y, z)] = "air"   # a building standing in the new strip's way goes
        for k, v in trees.cells_for(box).items():
            if (k[0], k[2]) in freed:
                out[k] = v
        return out

    fig = write_pass(a.slug, f"{a.slug}-restrip", a.say or f"{a.slug}: the old strip's columns given back", "claude",
                     cells_for, f.box, skills=["real-terrain"],
                     sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "OpenStreetMap (ODbL)"],
                     server_stopped=a.server_stopped, dry_run=a.dry_run)
    say(f"restrip {'planned' if a.dry_run else 'written'}: {fig['cells']:,} cells", a.slug, fig, "restrip")


if __name__ == "__main__":
    main()
