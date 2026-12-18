"""Advertising boards on the track's barriers, generic (no brands): every barrier column outside the
tunnels that faces the track gets its two stack blocks recoloured in 6 m panels, a colour pair each
(the tunnel's hoarding cycle), a lighter band through the middle of each panel and dark joints.

    PYTHONPATH=app python3 app/generators/circuit/ads.py <slug> plan
    PYTHONPATH=app python3 app/generators/circuit/ads.py <slug> write --server-stopped [--say "..."]

The boards are part of the strip, so the cells are saved in out/circuit/<slug>/ads_cells.json, which
checks.py reads as dressing (like the tunnel's). Config: `ads` in circuits/<slug>/raceday.json:
{"panel_m": 6, "skip": [[from, to], ...]}. Run after `strip.py write` (which repaints the barriers).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import circuit_dir, out_dir, say, write_pass  # noqa: E402
from generators.circuit.strip import BLOCKS, Track, in_range, load_mask, plan  # noqa: E402
from generators.circuit.tunnel import PANELS  # noqa: E402

STACK_BASE = {"polished_andesite", "red_concrete", "smooth_stone"}   # the first block of a barrier's stack
TRACK_SIDE = {"stone_bricks", BLOCKS["asphalt"], BLOCKS["racing_line"], BLOCKS["paint"], BLOCKS["kerb"]}


def boards(tr: Track, cells: dict, cfg: dict) -> dict:
    """{(x, y, z): block} for the boards."""
    mask = load_mask(tr.slug)
    panel = cfg.get("panel_m", 6.0)
    skip = cfg.get("skip", [])
    # stations by bucket, to find the one nearest a column fast
    buckets: dict = {}
    for i, p in enumerate(tr.P):
        buckets.setdefault((int(p.real // 16), int(p.imag // 16)), []).append(i)

    def station(x: float, z: float) -> int:
        bx, bz = int(x // 16), int(z // 16)
        near = [i for dx in (-1, 0, 1) for dz in (-1, 0, 1) for i in buckets.get((bx + dx, bz + dz), [])]
        return min(near, key=lambda i: abs(tr.P[i] - complex(x, z))) if near else -1

    out = {}
    for (x, z), (lo, hi, tun) in mask.items():
        if tun:
            continue
        for y in range(lo, hi):
            if cells.get((x, y, z)) == "stone" and cells.get((x, y + 1, z)) in STACK_BASE \
                    and (x, y + 2, z) in cells and cells[(x, y + 2, z)] != "air":
                break
        else:
            continue
        if not any(cells.get((x + dx, y, z + dz)) in TRACK_SIDE for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1))):
            continue
        if cells.get((x, y + 3, z)) == "smooth_stone":   # a pit wall or tunnel wall: no boards
            continue
        s = station(x + 0.5, z + 0.5)
        if s < 0 or any(in_range(s, a, b, tr.n) for a, b in skip):
            continue
        i = int(s // panel)
        pos = s - i * panel
        bg, band = PANELS[(i * 3) % len(PANELS)]
        joint = pos < 0.5
        out[(x, y + 1, z)] = "black_concrete" if joint else bg
        out[(x, y + 2, z)] = "black_concrete" if joint else (band if 1.5 < pos < panel - 1.5 else bg)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    a = ap.parse_args()
    tr = Track(a.slug)
    cfg = json.loads((circuit_dir(a.slug) / "raceday.json").read_text()).get("ads", {})
    cells = boards(tr, plan(tr), cfg)
    (out_dir(a.slug) / "ads_cells.json").write_text(
        json.dumps({f"{x},{y},{z}": b for (x, y, z), b in cells.items()}, separators=(",", ":")) + "\n")
    if a.what == "plan":
        say(f"ads: {len(cells):,} board cells on the barriers", a.slug, {"cells": len(cells)}, "ads_plan")
        return

    def cells_for(box):
        x1, z1, x2, z2 = box
        return {k: v for k, v in cells.items() if x1 <= k[0] <= x2 and z1 <= k[2] <= z2}
    fig = write_pass(a.slug, f"{a.slug}-ads", a.say or f"{a.slug}: advertising boards on the barriers", "claude",
                     cells_for, tr.f.box, sources=["generic colours, no brands"], server_stopped=a.server_stopped)
    say(f"ads written: {fig['cells']:,} cells", a.slug, fig, "ads_write")


if __name__ == "__main__":
    main()
