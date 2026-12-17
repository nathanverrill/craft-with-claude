"""Turn tree canopy that an earlier buildings pass raised as buildings back into trees.

    PYTHONPATH=app python3 app/generators/circuit/regreen.py <slug> --osm <map> [--keep X1 Z1 X2 Z2 ...] \
        [--plan] --server-stopped

The buildings pass now leaves out of its scan-only buildings every cell the aerial photos show as
vegetation (`vegetation.py`). For a world written before that: the columns that were building cells
and are not any more are cleared down to the ground, get their ground back, and the trees the scan
shows there (`trees.py`). Columns of the strip, of the race-day kit (`raceday.json`) and of `keep`
boxes are left alone.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, say, write_pass  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--osm", required=True)
    ap.add_argument("--keep", type=int, nargs="*", default=[])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--plan", action="store_true")
    a = ap.parse_args()
    f = Frame.load(a.slug)
    from generators.circuit import buildings as bmod
    from generators.circuit import vegetation
    now = bmod.Buildings(a.slug, a.osm)
    real = vegetation.green_mask
    vegetation.green_mask = lambda frame, index: bytearray(frame.cols * frame.rows)   # as the pass was
    try:
        before = bmod.Buildings(a.slug, a.osm)
    finally:
        vegetation.green_mask = real
    keep = [a.keep[i:i + 4] for i in range(0, len(a.keep), 4)]
    still = set()
    for _, _, cells, _ in now.items:
        still |= cells
    gone_cells: dict = {}
    for bid, d, cells, tags in before.items:
        if not str(bid).startswith("scan-") or cells <= still:
            continue
        for (x, y, z), b in before.building(bid, d, cells, tags).items():
            if (x, z) not in still:
                gone_cells[(x, y, z)] = b
    cols = {(x, z) for x, _, z in gone_cells}
    from generators.circuit.raceday import Kit
    kit = Kit(a.slug, a.osm)
    kit_cols = {(x, z) for x, _, z in kit.build()}
    cols = {c for c in cols if c not in now.mask and c not in kit_cols
            and not any(x1 <= c[0] <= x2 and z1 <= c[1] <= z2 for x1, z1, x2, z2 in keep)}
    from generators.circuit.ground import Ground
    from generators.circuit.trees import Trees
    ground, trees = Ground(a.slug, a.osm), Trees(a.slug, a.osm)
    say(f"regreen: {len(cols):,} columns of canopy built as buildings")

    def cells_for(box):
        x1, z1, x2, z2 = box
        out = {}
        for (x, y, z) in gone_cells:
            if (x, z) in cols and x1 <= x <= x2 and z1 <= z <= z2:
                out[(x, y, z)] = "air"
        for k, v in ground.cells_for(box).items():
            if (k[0], k[2]) in cols:
                out[k] = v
        for k, v in trees.cells_for(box).items():
            if (k[0], k[2]) in cols:
                out[k] = v
        return out

    fig = write_pass(a.slug, f"{a.slug}-regreen", f"{a.slug}: tree canopy built as buildings made trees again", "claude",
                     cells_for, f.box, skills=["synn0-nature", "real-terrain"],
                     sources=["IGN aerial photos (Etalab)", "IGN LiDAR HD (Etalab Open Licence 2.0)"],
                     server_stopped=a.server_stopped, dry_run=a.plan)
    say(f"regreen {'planned' if a.plan else 'written'}: {fig['cells']:,} cells", a.slug, fig, "regreen")


if __name__ == "__main__":
    main()
