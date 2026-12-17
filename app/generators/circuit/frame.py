"""Stage 0: place a circuit in the world and line its blocks up with the laser-scan raster.

    PYTHONPATH=app python3 app/generators/circuit/frame.py <slug> --bbox S W N E --scale 0.5 \
        --centre X Z --sea-y -16 [--scan <name in out/geo>]

Writes app/generators/circuits/<slug>/frame.json. With --scan, also turns the scan's
`<name>.ign_ground.json` and `<name>.ign_surface.json` (from `bridge geo ign`, same box and scale)
into ground.f32 and surface.f32 under app/out/circuit/<slug>/: one float a block, NaN for no data.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from array import array
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
from generators.circuit.common import GEO, M_PER_DEG, Frame, Raster, circuit_dir, say  # noqa: E402


def size(bbox, scale: float) -> tuple[int, int]:
    """Columns and rows of a box at `scale` metres a sample: exactly as `bridge geo ign` makes them."""
    s, w, n, e = bbox
    lat0 = (s + n) / 2
    return (max(1, round((e - w) * M_PER_DEG * math.cos(math.radians(lat0)) / scale)),
            max(1, round((n - s) * M_PER_DEG / scale)))


def make(slug: str, bbox, scale: float, centre, sea_y: int, vscale: float | None = None) -> dict:
    cols, rows = size(bbox, scale)
    cx, cz = centre
    return {"slug": slug, "bbox": list(bbox), "scale": scale, "vscale": vscale or scale,
            "cols": cols, "rows": rows, "x0": cx - cols // 2, "z0": cz - rows // 2, "sea_y": sea_y,
            "height_rule": f"y = {sea_y} + round(metres above sea / {vscale or scale})",
            "alignment": "block (x, z) is scan column x - x0, row z - z0 (row 0 north); north is -z"}


def raster_from_scan(frame: Frame, path: Path) -> Raster:
    d = json.loads(path.read_text())
    if d["size"] != [frame.cols, frame.rows]:
        raise SystemExit(f"{path.name}: size {d['size']} is not the frame's {[frame.cols, frame.rows]}")
    v = array("f", (math.nan if h is None else h for row in d["heights"] for h in row))
    return Raster(frame, v)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--bbox", nargs=4, type=float, required=True)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--centre", nargs=2, type=int, required=True)
    ap.add_argument("--sea-y", type=int, default=63)
    ap.add_argument("--scan")
    a = ap.parse_args()
    d = make(a.slug, a.bbox, a.scale, a.centre, a.sea_y)
    circuit_dir(a.slug).mkdir(parents=True, exist_ok=True)
    (circuit_dir(a.slug) / "frame.json").write_text(json.dumps(d, indent=1) + "\n")
    f = Frame(d)
    msg = f"{a.slug}: {f.cols} x {f.rows} blocks at {f.scale} m, x {f.box[0]}..{f.box[2]}, z {f.box[1]}..{f.box[3]}, sea y {f.sea_y}"
    if a.scan:
        for kind in ("ground", "surface"):
            r = raster_from_scan(f, GEO / f"{a.scan}.ign_{kind}.json")
            r.save(kind)
            nan = sum(1 for v in r.v if math.isnan(v))
            msg += f"; {kind} {100 * nan / len(r.v):.1f}% no data"
    say(msg)


if __name__ == "__main__":
    main()
