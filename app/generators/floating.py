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


TRACK = {"smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block", "lodestone", "chiseled_tuff"}
SHAPED = ("_stairs", "_slab", "_pane", "_wall", "_fence", "_trapdoor", "_door", "_button", "_sign", "_banner",
          "iron_bars", "chain", "lantern", "torch", "_carpet", "glass_pane", "lamp", "rail")


def post_block(group: list[int], cands: dict[int, str]) -> str:
    """The group's commonest plain full block (no stairs, slabs, panes, lamps ...)."""
    kinds = Counter(base(cands[k]) for k in group)
    for name, _ in kinds.most_common():
        if not name.endswith(SHAPED) and name not in TRACK and "glass" not in name:
            return name
    return "polished_andesite"


def mend(group: list[int], cands: dict[int, str], grounded, block_at, max_drop: int = 160) -> dict:
    """World cells that join a floating group to the ground: a block where it touches grounded blocks
    only at an edge or corner, else filling a short gap (up to 6) down to them, else posts from its
    lowest blocks at the far ends of its footprint down to the ground (never onto the track).
    grounded(x, y, z) -> bool; block_at(x, y, z) -> name in the world."""
    fill = post_block(group, cands)
    gset = set(group)
    cells: dict = {}
    pts = [unkey(k) for k in group]
    # a) edge or corner contact: fill the face cell between (one block)
    for x, y, z in pts:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    if abs(dx) + abs(dy) + abs(dz) < 2 or not grounded(x + dx, y + dy, z + dz):
                        continue
                    g = (x + dx, y + dy, z + dz)
                    for m in ((x, y + dy, z), (x + dx, y, z), (x, y, z + dz)):
                        if sum(abs(i - j) for i, j in zip(m, g)) != 1:
                            continue  # a corner contact: the cell between must touch both by a face
                        if m != (x, y, z) and key(*m) not in gset and base(block_at(*m)) in EMPTY:
                            cells[m] = fill
                            return cells
    # b) a short gap straight down
    bottoms: dict[tuple[int, int], int] = {}
    for x, y, z in pts:
        if (x, z) not in bottoms or y < bottoms[x, z]:
            bottoms[x, z] = y
    for (x, z), y in bottoms.items():
        for d in range(1, 7):
            if grounded(x, y - d, z):
                if base(block_at(x, y - d, z)) in TRACK:
                    break
                for k in range(1, d):
                    cells[x, y - k, z] = fill
                return cells
            if base(block_at(x, y - d, z)) not in EMPTY:
                break
    # c) posts at the far ends of the footprint
    xs = [p[0] for p in bottoms]
    zs = [p[1] for p in bottoms]
    corners = [(min(xs), min(zs)), (max(xs), max(zs)), (min(xs), max(zs)), (max(xs), min(zs))]
    want = 2 if len(group) < 200 else 4
    placed = 0
    used: list[tuple[int, int]] = []
    for cx, cz in corners:
        if placed >= want:
            break
        for (x, z) in sorted(bottoms, key=lambda p: (p[0] - cx) ** 2 + (p[1] - cz) ** 2)[:40]:
            if any(abs(x - u) + abs(z - v) < 4 for u, v in used):
                continue
            y = bottoms[x, z]
            col = []
            ok = False
            for d in range(1, max_drop):
                b = block_at(x, y - d, z)
                if grounded(x, y - d, z) or (base(b) not in EMPTY and y - d < -60):
                    ok = base(b) not in TRACK
                    break
                if base(b) not in EMPTY and base(b) not in ("water", "bubble_column"):
                    break
                col.append((x, y - d, z))
            if ok and col:
                for c in col:
                    cells[c] = fill
                used.append((x, z))
                placed += 1
                break
    return cells


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--box", type=int, nargs=4, metavar=("X1", "Z1", "X2", "Z2"))
    ap.add_argument("--min", type=int, default=1)
    ap.add_argument("--world")
    ap.add_argument("--margin", type=int, default=48, help="blocks read beyond --box (support from outside)")
    ap.add_argument("--fix", action="store_true", help="clear groups under --small blocks, join the rest to the "
                    "ground (a block at an edge contact, a short fill, or posts); tree crowns and boats are left")
    ap.add_argument("--small", type=int, default=10)
    ap.add_argument("--server-stopped", action="store_true", help="with --fix: the server is stopped (writes the files)")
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
    raw = floating(cands, ground_at)
    for g in raw:
        d = describe(g, cands)
        d["afloat"] = afloat(g, w.block)
        d["_cells"] = g
        groups.append(d)
    if a.fix:
        fix(a, region, raw, groups, cands, ground_at, w)
        return
    for d in groups:
        del d["_cells"]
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


def fix(a, region, raw, groups, cands, ground_at, w) -> None:
    from bridge import anvil, offline
    floating_keys = {k for g in raw for k in g}

    def grounded(x, y, z):
        b, t = ground_at(x, z)
        if b <= y <= t:
            return True
        k = key(x, y, z)
        return k in cands and k not in floating_keys

    if a.box:
        x1, z1, x2, z2 = a.box
        groups = [g for g in groups if not (g["box"][3] < x1 or g["box"][0] > x2 or g["box"][5] < z1 or g["box"][2] > z2)]
    cells: dict = {}
    cleared = joined = posts = 0
    for g in groups:
        if g["leaves_only"] or g["afloat"]:
            continue
        if g["blocks"] < a.small:
            for k in g["_cells"]:
                cells[unkey(k)] = "air"
            cleared += 1
            continue
        add = mend(g["_cells"], cands, grounded, w.block)
        if not add:  # nothing to stand on below: clear it
            for k in g["_cells"]:
                cells[unkey(k)] = "air"
            cleared += 1
            continue
        posts += len(add) > 6
        joined += 1
        cells.update(add)
    print(f"fix: clear {cleared} groups, join {joined} ({posts} by posts); {len(cells)} cells")
    if not a.server_stopped:
        print("dry run: stop the server and add --server-stopped to write")
        return
    anvil.guard(region, server_stopped=True)
    with offline.writing():
        writer = anvil.Writer(region)
        fig = offline.place(writer, cells, name="floating blocks fixed", say="fix floating blocks", by="claude")
        writer.save()
    offline.log_put("floating blocks fixed", cells, fig["seconds"], say="fix floating blocks", entry=fig["entry"])
    print(f"wrote {len(cells)} cells")


if __name__ == "__main__":
    main()
