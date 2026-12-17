"""Lay the reserved track blocks (generators/track_blocks.json) over each circuit's built track.

Inside the edges measured in the circuit's track model (track_model.json), every block of the track
is swapped for its reserved kind, at the height it already is (nothing is raised or moved):
the track's own surface materials become asphalt, its white lines paint and its red kerbs kerb; the
model's racing line is laid in a close shade of the asphalt (or not, with "racing_line": "off"); and
every few metres a centre-line marker is buried one block under the track's centre, out of sight,
so the lap's direction and stations can be read back from the world.

    PYTHONPATH=app python3 app/generators/track_paint.py <slug> [...]      # writes app/out/track_paint/<slug>.txt
    python3 -m bridge run app/out/track_paint/<slug>.txt --say "..."      # lays it (undo with bridge undo)

Prints one line per circuit; the counts are in the command file's first lines.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

import track_model as T  # noqa: E402

CONFIG = APP / "generators" / "track_blocks.json"
OUT = APP / "out" / "track_paint"


def palette() -> dict:
    return json.loads(CONFIG.read_text())


def reserved() -> set[str]:
    """The block names kept for tracks."""
    p = palette()
    return {v for k, v in p.items() if k not in ("about", "centre_marker_every_m") and isinstance(v, str) and v != "off"}


def plan(model: dict, pal: dict, cols=None) -> dict[tuple[int, int, int], str]:
    """{(x, y, z): block} to lay for one circuit."""
    st = model["stations"]
    n = len(st)
    track = set(model.get("track_materials") or [])
    centre = [complex(r[0], r[2]) for r in st]
    normal = []
    for k in range(n):
        t = centre[(k + 1) % n] - centre[k - 1]
        normal.append(t / abs(t) * 1j)
    cells: dict[tuple[int, int], int] = {}  # (x, z) -> station
    for k, r in enumerate(st):
        half = r[3]
        for step in range(-int(half * 2), int(half * 2) + 1):
            p = centre[k] + normal[k] * step / 2
            cells.setdefault((math.floor(p.real), math.floor(p.imag)), k)
    cols = cols or T.columns(list(cells))
    out: dict[tuple[int, int, int], str] = {}
    for (x, z), k in cells.items():
        y0 = st[k][1]
        hit = [(y, b) for y, b in T.surfaces(cols.get((x, z), [])) if abs(y - y0) <= 1]
        if not hit:
            continue
        y, b = hit[0]
        kind = "asphalt" if b in track else "paint" if b in T.PAINT else "kerb" if b in T.KERB else None
        if b in reserved():  # painted before: keep what it was laid as
            kind = next((key for key, v in pal.items() if v == b), None)
            kind = "asphalt" if kind == "racing_line" else kind
        if kind in ("asphalt", "paint", "kerb"):
            out[(x, y, z)] = pal[kind]
    top = {(x, z): (x, y, z) for x, y, z in out}
    line = pal.get("racing_line", "off")
    lay = {}
    for k, r in enumerate(st):
        q = centre[k] + normal[k] * r[4]
        for d in (-0.5, 0.0, 0.5):  # two blocks wide where it runs diagonally, so it reads as a line
            p = q + normal[k] * d
            c = (math.floor(p.real), math.floor(p.imag))
            key = top.get(c)
            if key and out[key] == pal["asphalt"]:
                lay[key] = line if line != "off" else pal["asphalt"]
    out.update(lay)
    every = max(1, round(pal.get("centre_marker_every_m", 10) / model.get("station_m", 2)))
    for k in range(0, n, every):
        c = (math.floor(centre[k].real), math.floor(centre[k].imag))
        if c in top:
            out[(c[0], top[c][1] - 1, c[1])] = pal["centre_marker"]
    return out


def commands(blocks: dict[tuple[int, int, int], str]) -> list[str]:
    """fill commands for runs along x of one block at one height."""
    rows: dict[tuple[int, int, str], list[int]] = {}
    for (x, y, z), b in blocks.items():
        rows.setdefault((y, z, b), []).append(x)
    cmds = []
    for (y, z, b), xs in sorted(rows.items()):
        xs.sort()
        a = prev = xs[0]
        for x in xs[1:] + [None]:
            if x is not None and x == prev + 1:
                prev = x
                continue
            cmds.append(f"setblock {a} {y} {z} {b}" if a == prev else f"fill {a} {y} {z} {prev} {y} {z} {b}")
            if x is not None:
                a = prev = x
    return cmds


def main() -> None:
    slugs = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not slugs:
        raise SystemExit(__doc__)
    pal = palette()
    OUT.mkdir(parents=True, exist_ok=True)
    for slug in slugs:
        p = APP / "generators" / "circuits" / slug / "track_model.json"
        model = json.loads(p.read_text())
        blocks = plan(model, pal)
        counts: dict[str, int] = {}
        for b in blocks.values():
            counts[b] = counts.get(b, 0) + 1
        cmds = commands(blocks)
        f = OUT / f"{slug}.txt"
        f.write_text("".join(f"# {b}: {k}\n" for b, k in sorted(counts.items(), key=lambda kv: -kv[1]))
                     + "\n".join(cmds) + "\n")
        print(f"{slug}: {len(blocks)} blocks in {len(cmds)} commands -> {f.relative_to(APP.parent)}")


if __name__ == "__main__":
    main()
