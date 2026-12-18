"""Open a view: take out the trees between an eye and a landmark, so it reads from where people look.

    PYTHONPATH=app python3 app/generators/circuit/viewline.py <slug> <name> --eye X Y Z \
        --target X1 Y1 Z1 X2 Y2 Z2 [--radius 2] [--near N] plan|write [--server-stopped]

Rays run from the eye to points over the target box's face (every 2 blocks). Every leaf and log within
`--radius` blocks of a ray is taken out; leaves then left more than 6 blocks of leaves from any log (as
the game counts it) go too, within 10 blocks of the cut, so nothing floats. Only trees: leaves, logs,
wood and stripped logs; nothing else is touched. Reads the saved world (flush first); writes need the
server stopped. One line out; figures in out/circuit/<slug>/viewline_<name>.json.
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Frame, out_dir, say, write_pass  # noqa: E402
from generators.circuit.tunnel import world  # noqa: E402


def is_leaf(b: str) -> bool:
    return b.endswith("_leaves")


def is_wood(b: str) -> bool:
    return b.endswith("_log") or b.endswith("_wood")


def name(b: str) -> str:
    return b.removeprefix("minecraft:").split("[")[0]


def rays(eye, box, step=2):
    """Points over the target box's faces that look towards the eye (the far ones are hidden anyway)."""
    x1, y1, z1, x2, y2, z2 = box
    fx = x2 if eye[0] > x2 else x1 if eye[0] < x1 else None
    fz = z2 if eye[2] > z2 else z1 if eye[2] < z1 else None
    for x in range(x1, x2 + 1, step):
        for y in range(y1, y2 + 1, step):
            for z in range(z1, z2 + 1, step):
                if (fx is not None and x == fx) or (fz is not None and z == fz):
                    yield (x + 0.5, y + 0.5, z + 0.5)


def cut(w, eye, box, radius: float, near: float = 0.0) -> dict:
    """near > 0: only trees within this many blocks (across) of the target box."""
    tube: set = set()
    cx, cy, cz = (box[0] + box[3]) / 2, (box[1] + box[4]) / 2, (box[2] + box[5]) / 2
    stop = 6.0   # stop short of the landmark itself
    for t in rays(eye, box):
        d = [t[i] - eye[i] for i in range(3)]
        n = math.sqrt(sum(v * v for v in d))
        k = 0.0
        while k < n - stop:
            p = [eye[i] + d[i] * k / n for i in range(3)]
            r = math.ceil(radius)
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    for dz in range(-r, r + 1):
                        if dx * dx + dy * dy + dz * dz <= radius * radius:
                            tube.add((math.floor(p[0]) + dx, math.floor(p[1]) + dy, math.floor(p[2]) + dz))
            k += 1.0
    out = {}
    if near:
        tube = {c for c in tube if box[0] - near <= c[0] <= box[3] + near and box[2] - near <= c[2] <= box[5] + near}
    for c in tube:
        b = name(w.block(*c))
        if is_leaf(b) or is_wood(b):
            out[c] = "air"
    # leaves cut off from their logs: within 10 blocks of the cut, BFS from the remaining logs
    if not out:
        return out
    xs = [c[0] for c in out]; ys = [c[1] for c in out]; zs = [c[2] for c in out]
    lo = (min(xs) - 10, min(ys) - 10, min(zs) - 10)
    hi = (max(xs) + 10, max(ys) + 10, max(zs) + 10)
    blocks = {}
    for x in range(lo[0], hi[0] + 1):
        for z in range(lo[2], hi[2] + 1):
            for y in range(lo[1], hi[1] + 1):
                if (x, y, z) in out:
                    continue
                b = name(w.block(x, y, z))
                if is_leaf(b) or is_wood(b):
                    blocks[(x, y, z)] = b
    dist = {c: 0 for c, b in blocks.items() if is_wood(b)}
    q = collections.deque(dist)
    while q:
        c = q.popleft()
        if dist[c] >= 6:
            continue
        for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
            n = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
            if n in blocks and n not in dist and is_leaf(blocks[n]):
                dist[n] = dist[c] + 1
                q.append(n)
    edge = 1   # leaves on the search box's own edge may belong to a log outside it: leave them
    for c, b in blocks.items():
        if is_leaf(b) and c not in dist and all(lo[i] + edge < c[i] < hi[i] - edge for i in range(3)):
            out[c] = "air"
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("name")
    ap.add_argument("what", choices=["plan", "write"])
    ap.add_argument("--eye", type=float, nargs=3, required=True)
    ap.add_argument("--target", type=int, nargs=6, required=True)
    ap.add_argument("--radius", type=float, default=2.0)
    ap.add_argument("--near", type=float, default=0.0, help="only trees this close (blocks, across) to the target")
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say")
    a = ap.parse_args()
    f = Frame.load(a.slug)
    cells = cut(world(), tuple(a.eye), tuple(a.target), a.radius, a.near)
    fig = {"cells": len(cells), "eye": a.eye, "target": a.target}
    (out_dir(a.slug) / f"viewline_{a.name}.json").write_text(json.dumps(fig) + "\n")
    if a.what == "plan" or not cells:
        say(f"view {a.name}: {len(cells):,} tree cells to take out", a.slug, fig, f"viewline_{a.name}")
        return

    def cells_for(box):
        x1, z1, x2, z2 = box
        return {k: v for k, v in cells.items() if x1 <= k[0] <= x2 and z1 <= k[2] <= z2}
    got = write_pass(a.slug, f"{a.slug}-view-{a.name}", a.say or f"{a.slug}: open the view to {a.name}", "claude",
                     cells_for, f.box, server_stopped=a.server_stopped)
    say(f"view {a.name}: {got['cells']:,} tree cells taken out", a.slug, {**fig, **got}, f"viewline_{a.name}")


if __name__ == "__main__":
    main()
