"""Blocks that float: every group of blocks with no face-to-face path to the ground.

    PYTHONPATH=app python3 app/generators/floating.py [--box X1 Z1 X2 Z2] [--min N] [--world NAME]

Reads the active world's saved overworld (flush first: `bridge cmd "save-all flush"`), all of it
or a box. A block is grounded when a chain of blocks touching face to face joins it to the ground:
each column's lowest blocks up to its first gap (the world is a thin crust over empty space, so
that run is the crust and whatever stands on it). Air, water, lava, bubble columns and light
blocks join nothing. Corners and edges do
not count. Every other group is reported, largest first, with its box, size and blocks, to
app/out/floating/<world>[_box].json; the summary line says how many groups and blocks float, and how
many of those are all leaves (custom trees whose leaves touch only at corners: judge those apart)
and how many touch water (boats, pontoons: afloat as they should be). Exit status 1 when any
other group of --min blocks or more (default 1) floats.

How: a column's ground run is grounded outright (the crust, walls, anything standing on it). The rest are candidates; a candidate group is grounded when any
of its blocks touches the side of a grounded run in the next column. Uniform chunk sections (all
air or all solid) are never unpacked, so the whole world reads in a minute or two on all cores.
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import struct
import sys
import zlib
from array import array
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP)]

from bridge.region import block_name, parse_nbt, section_blocks  # noqa: E402

BOTTOM = -64
EMPTY = {"air", "cave_air", "void_air", "water", "lava", "bubble_column", "light", "structure_void"}
NONE_TOP = BOTTOM - 1


def base(name: str) -> str:
    return name.split("[")[0]


def key(x: int, y: int, z: int) -> int:
    return ((x + 32768) << 32) | ((z + 32768) << 12) | (y + 1024)


def unkey(k: int) -> tuple[int, int, int]:
    return (k >> 32) - 32768, (k & 0xFFF) - 1024, ((k >> 12) & 0xFFFFF) - 32768


DX, DZ = 1 << 32, 1 << 12


def scan_chunk(cx: int, cz: int, sections: dict[int, object]):
    """sections: {Y: 'air' | 'solid:<name>' | [4096 names]}. Returns (bots, tops, candidates): each
    column's ground run (its lowest blocks up to the first gap: the crust and whatever stands on
    it; arrays of 256, index z*16+x, NONE_TOP where the column is empty), and {key: name} of every
    block above that gap."""
    bots = array("h", [NONE_TOP] * 256)
    tops = array("h", [NONE_TOP] * 256)
    cands: dict[int, str] = {}
    if not sections:
        return bots, tops, cands
    lo, hi = min(sections), max(sections)
    for c in range(256):
        x, z = cx * 16 + (c & 15), cz * 16 + (c >> 4)
        state, bot, top = 0, NONE_TOP, NONE_TOP  # 0 below the ground, 1 in its run, 2 above it
        for sy in range(lo, hi + 1):
            sec = sections.get(sy, "air")
            y0 = sy * 16
            if sec == "air":
                if state == 1:
                    state = 2
                continue
            if isinstance(sec, str):  # uniform solid
                if state == 0:
                    state, bot = 1, y0
                if state == 1:
                    top = y0 + 15
                else:
                    name = sec[6:]
                    for dy in range(16):
                        cands[key(x, y0 + dy, z)] = name
                continue
            for dy in range(16):
                name = sec[(dy << 8) | c]
                if base(name) in EMPTY:
                    if state == 1:
                        state = 2
                elif state == 0:
                    state, bot, top = 1, y0 + dy, y0 + dy
                elif state == 1:
                    top = y0 + dy
                else:
                    cands[key(x, y0 + dy, z)] = name
        bots[c], tops[c] = bot, top
    return bots, tops, cands


def read_sections(body: bytes) -> dict[int, object]:
    out: dict[int, object] = {}
    for sec in parse_nbt(body).get("sections", []):
        st = sec.get("block_states")
        if not st:
            continue
        palette = [block_name(e) for e in st["palette"]]
        empty = [base(n) in EMPTY for n in palette]
        if all(empty):
            out[sec["Y"]] = "air"
        elif len(palette) == 1:
            out[sec["Y"]] = "solid:" + palette[0]
        else:
            out[sec["Y"]] = section_blocks(palette, st.get("data"))
    return out


def scan_region(job):
    path, box = job
    _, rx, rz, _ = Path(path).name.split(".")
    rx, rz = int(rx), int(rz)
    raw = Path(path).read_bytes()
    tops: dict[tuple[int, int], bytes] = {}
    cands: dict[int, str] = {}
    for k in range(1024):
        off = int.from_bytes(raw[4 * k:4 * k + 3], "big") * 4096
        if not off:
            continue
        cx, cz = rx * 32 + (k & 31), rz * 32 + (k >> 5)
        if box and (cx * 16 > box[2] or cx * 16 + 15 < box[0] or cz * 16 > box[3] or cz * 16 + 15 < box[1]):
            continue
        (length,) = struct.unpack(">i", raw[off:off + 4])
        kind, body = raw[off + 4], raw[off + 5:off + 4 + length]
        body = gzip.decompress(body) if kind == 1 else zlib.decompress(body) if kind == 2 else body
        b, t, c = scan_chunk(cx, cz, read_sections(body))
        tops[cx, cz] = b.tobytes() + t.tobytes()
        cands.update(c)
    return tops, cands


def floating(cands: dict[int, str], ground_at) -> list[list[int]]:
    """Groups of candidate keys that touch no ground run. ground_at(x, z) -> (bottom, top) of the
    column's ground run ((NONE_TOP, NONE_TOP) where nothing is, or the chunk was never saved)."""
    seen: set[int] = set()
    groups = []
    for start in cands:
        if start in seen:
            continue
        seen.add(start)
        stack, group, grounded = [start], [], False
        while stack:
            k = stack.pop()
            group.append(k)
            x, y, z = unkey(k)
            if not grounded:
                for nx, nz in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                    b, t = ground_at(nx, nz)
                    if b <= y <= t:
                        grounded = True
                        break
            for n in (k + DX, k - DX, k + DZ, k - DZ, k + 1, k - 1):
                if n in cands and n not in seen:
                    seen.add(n)
                    stack.append(n)
        if not grounded:
            groups.append(group)
    return groups


WET = {"water", "bubble_column", "kelp", "kelp_plant", "seagrass", "tall_seagrass"}


def afloat(group: list[int], block_at) -> bool:
    """True when the group touches water (a boat, a pontoon, a buoy: it floats as it should).
    block_at(x, y, z) -> block name from the saved world."""
    for k in group:
        x, y, z = unkey(k)
        for nx, ny, nz in ((x, y - 1, z), (x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1)):
            name = block_at(nx, ny, nz)
            if base(name) in WET or "waterlogged=true" in name:
                return True
    return False


TREE = ("leaves", "_log", "_wood", "vine", "vines", "glow_lichen", "propagule")


def is_leafy(names) -> bool:
    """A tree's own parts only (crowns whose leaves or bent trunk touch only at an edge)."""
    return all(base(n).endswith(TREE) for n in names)


def describe(group: list[int], cands: dict[int, str]) -> dict:
    pts = [unkey(k) for k in group]
    xs, ys, zs = zip(*pts)
    names = Counter(base(cands[k]) for k in group)
    return {"blocks": len(group), "box": [min(xs), min(ys), min(zs), max(xs), max(ys), max(zs)],
            "at": list(pts[0]), "kinds": dict(names.most_common(5)), "leaves_only": is_leafy(names)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", type=int, nargs=4, metavar=("X1", "Z1", "X2", "Z2"))
    ap.add_argument("--min", type=int, default=1)
    ap.add_argument("--world")
    ap.add_argument("--margin", type=int, default=48, help="blocks read beyond --box (support from outside)")
    a = ap.parse_args()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge import worlds
    region = Path(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir(a.world))
    world = a.world or worlds.level()
    read_box = None
    if a.box:
        x1, z1, x2, z2 = a.box
        x1, x2, z1, z2 = min(x1, x2), max(x1, x2), min(z1, z2), max(z1, z2)
        a.box = [x1, z1, x2, z2]
        read_box = [x1 - a.margin, z1 - a.margin, x2 + a.margin, z2 + a.margin]
    jobs = []
    for p in sorted(region.glob("r.*.*.mca")):
        _, rx, rz, _ = p.name.split(".")
        rx, rz = int(rx), int(rz)
        b = read_box
        if b and (rx * 512 > b[2] or rx * 512 + 511 < b[0] or rz * 512 > b[3] or rz * 512 + 511 < b[1]):
            continue
        jobs.append((str(p), read_box))
    tops: dict[tuple[int, int], array] = {}
    cands: dict[int, str] = {}
    with Pool() as pool:
        for t, c in pool.imap_unordered(scan_region, jobs):
            for ck, raw in t.items():
                arr = array("h")
                arr.frombytes(raw)
                tops[ck] = arr
            cands.update(c)

    def ground_at(x: int, z: int) -> tuple[int, int]:
        arr = tops.get((x >> 4, z >> 4))
        if arr is None:
            return NONE_TOP, NONE_TOP
        i = ((z & 15) << 4) | (x & 15)
        return arr[i], arr[256 + i]

    from bridge.region import World
    w = World(region)
    groups = []
    for g in floating(cands, ground_at):
        d = describe(g, cands)
        d["afloat"] = afloat(g, w.block)
        groups.append(d)
    if a.box:
        x1, z1, x2, z2 = a.box
        groups = [g for g in groups if not (g["box"][3] < x1 or g["box"][0] > x2 or g["box"][5] < z1 or g["box"][2] > z2)]
    groups.sort(key=lambda g: -g["blocks"])
    solid = [g for g in groups if not g["leaves_only"] and not g["afloat"]]
    leafy = [g for g in groups if g["leaves_only"] and not g["afloat"]]
    wet = [g for g in groups if g["afloat"]]
    out = APP / "out" / "floating"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{world}{'_box' if a.box else ''}.json"
    path.write_text(json.dumps({"world": world, "box": a.box, "chunks": len(tops), "candidates": len(cands),
                                "groups": solid, "leaves_only": leafy, "afloat": wet}, indent=1))
    fail = [g for g in solid if g["blocks"] >= a.min]
    print(f"floating: {len(solid)} groups ({sum(g['blocks'] for g in solid)} blocks), "
          f"{len(leafy)} leaves-only ({sum(g['blocks'] for g in leafy)} blocks), "
          f"{len(wet)} afloat on water ({sum(g['blocks'] for g in wet)} blocks); "
          f"{len(tops)} chunks read; detail {path.relative_to(APP.parent)}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
