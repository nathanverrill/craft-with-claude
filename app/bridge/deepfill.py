"""Solid ground under land written offline (`bridge deepfill`).

    python3 -m bridge deepfill X1 Z1 X2 Z2 [--dry-run] [--server-stopped] [--say "..."]

A chunk the server never generated is made by the region writer (`anvil.py`)
all air except the cells written. A ground builder's shell, a few blocks
thick, then floats over empty air down to y -64: no bedrock, a fall into the
void. Deepfill gives every such column ground under it.

For each column in the box whose lowest block is above y -64, the air below
that block is filled down to the bottom of the world: bedrock at -64,
deepslate from -63 to -1, stone from 0 up, with sparse ores (coal, iron,
copper, redstone, now and then gold, lapis or diamond; the deepslate kinds
below 0) and a little granite, diorite, andesite and tuff. Nothing above a
column's lowest block is touched, so tunnels, basements and water stay as
they are (under water, the sea floor gets ground beneath it). A column whose
lowest block is at -64 is generated land and is left alone, as is a chunk
the server has only partly generated (it finishes it itself), and a column
with no blocks at all (open void), which is counted and reported.

Fast because it works a section (16x16x16) at a time: a section wholly
below every column's lowest block takes a ready-made, ready-packed section
of rock (one of a few dozen variants per height, picked by the chunk's
position); only the section that meets the shell is filled column by
column. Each region file is read and written once through `anvil.Writer`,
several region files at a time in separate processes, all under the
region-write lock (`offline.writing`).

The fill keeps no undo snapshot (it replaced air): its build list entry has
undo None. Restore a backup to take it away.
"""

import os
import random
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

from . import anvil
from .anvil import BYTE, COMPOUND, LIST, LONGS, STRING
from .region import AIR, block_name

BOTTOM = -64
VARIANTS = 24

# (block, blobs per section on average, blob size range); stone above y 0, deepslate below.
STONE_ORES = (("coal_ore", 5.0, (3, 9)), ("iron_ore", 3.0, (2, 6)), ("copper_ore", 2.0, (3, 7)),
              ("redstone_ore", 0.6, (2, 5)), ("gold_ore", 0.25, (2, 4)), ("lapis_ore", 0.2, (2, 4)))
STONE_PATCHES = (("granite", 0.35, (14, 40)), ("diorite", 0.3, (14, 40)), ("andesite", 0.35, (14, 40)))
DEEP_ORES = (("deepslate_coal_ore", 1.5, (2, 6)), ("deepslate_iron_ore", 3.0, (2, 6)),
             ("deepslate_copper_ore", 1.5, (3, 6)), ("deepslate_redstone_ore", 2.0, (2, 6)),
             ("deepslate_gold_ore", 0.5, (2, 4)), ("deepslate_lapis_ore", 0.35, (2, 4)),
             ("deepslate_diamond_ore", 0.3, (1, 4)))
DEEP_PATCHES = (("tuff", 0.35, (14, 40)),)


def base_block(y: int) -> str:
    if y == BOTTOM:
        return "bedrock"
    return "deepslate[axis=y]" if y < 0 else "stone"


class Template:
    """One section of rock: its palette (keys and NBT entries), 4096 indices, packed data and counts."""

    def __init__(self, sy: int, variant: int):
        rng = random.Random(f"deepfill:{sy}:{variant}")
        y0 = sy * 16
        blocks = [base_block(y0 + (i >> 8)) for i in range(4096)]
        deep = y0 < 0
        for name, mean, (lo, hi) in (DEEP_PATCHES + DEEP_ORES) if deep else (STONE_PATCHES + STONE_ORES):
            count = int(mean) + (rng.random() < mean - int(mean))
            for _ in range(count):
                x, y, z = rng.randrange(16), rng.randrange(16), rng.randrange(16)
                for _ in range(rng.randint(lo, hi)):  # a random walk: a blob, not a cube
                    i = (y << 8) | (z << 4) | x
                    if blocks[i] != "bedrock":
                        blocks[i] = name
                    axis = rng.randrange(3)
                    step = rng.choice((-1, 1))
                    if axis == 0:
                        x = min(15, max(0, x + step))
                    elif axis == 1:
                        y = min(15, max(0, y + step))
                    else:
                        z = min(15, max(0, z + step))
        self.keys = sorted(set(blocks))
        lookup = {k: n for n, k in enumerate(self.keys)}
        self.indices = [lookup[b] for b in blocks]
        self.entries = [anvil.palette_entry(k) for k in self.keys]
        self.packed = anvil.pack_states(self.indices, len(self.keys))
        self.counts = Counter(blocks)


_TEMPLATES: dict[tuple[int, int], Template] = {}


def template(sy: int, cx: int, cz: int) -> Template:
    variant = ((cx * 73856093) ^ (cz * 19349663) ^ (sy * 83492791)) % VARIANTS
    key = (sy, variant)
    if key not in _TEMPLATES:
        _TEMPLATES[key] = Template(sy, variant)
    return _TEMPLATES[key]


def _palette(st: dict) -> tuple[list, list[str]]:
    """A section's palette entries (a bare id kept bare) and their block_name keys."""
    kind, items = st["palette"][1]
    entries = [(STRING, v[""][1]) if kind == COMPOUND and len(v) == 1 and "" in v else (kind, v) for v in items]
    return entries, [block_name(anvil.plain(e)) for e in entries]


def _is_air(key: str) -> bool:
    return key.partition("[")[0] in AIR


def lowest_blocks(by_y: dict, wanted: list[int]) -> dict[int, int]:
    """{column index z*16+x: y of its lowest non-air block} for the wanted columns that have one."""
    lowest: dict[int, int] = {}
    left = set(wanted)
    for sy in sorted(by_y):
        if not left:
            break
        st = by_y[sy].get("block_states")
        if st is None:
            continue
        entries, keys = _palette(st[1])
        solid = [not _is_air(k) for k in keys]
        if not any(solid):
            continue
        if all(solid):
            for c in left:
                lowest[c] = sy * 16
            left.clear()
            break
        data = st[1]["data"][1] if "data" in st[1] else None
        indices = anvil.unpack_states(data, len(keys))
        if len(keys) <= 256:
            table = bytes(int(s) for s in solid) + bytes(256 - len(keys))
            flags = bytes(indices).translate(table)
        else:
            flags = bytes(int(solid[i]) for i in indices)
        for c in list(left):
            k = flags[c::256].find(1)
            if k >= 0:
                lowest[c] = sy * 16 + k
                left.discard(c)
    return lowest


def fill_chunk(root: dict, wanted: list[int]) -> dict:
    """Fill under the wanted columns of one chunk (its NBT root, changed in place). Returns figures:
    cells, kinds, columns filled, generated (lowest at -64), void (no block), top (highest y filled)."""
    cx, cz = root["xPos"][1], root["zPos"][1]
    sections = anvil._section_list(root)
    by_y = {s["Y"][1]: s for s in sections}
    lowest = lowest_blocks(by_y, wanted)
    fig = {"cells": 0, "kinds": Counter(), "filled": 0, "generated": 0, "void": 0, "top": None}
    fill: dict[int, int] = {}  # column -> lowest block's y: fill BOTTOM .. y-1
    for c in wanted:
        y = lowest.get(c)
        if y is None:
            fig["void"] += 1
        elif y <= BOTTOM:
            fig["generated"] += 1
        else:
            fill[c] = y
    if not fill:
        return fig
    fig["filled"] = len(fill)
    top = max(fill.values()) - 1
    fig["top"] = top
    for sy in range(BOTTOM >> 4, (top >> 4) + 1):
        y0 = sy * 16
        counts = {c: min(16, y - y0) for c, y in fill.items() if y > y0}
        if not counts:
            continue
        tmpl = template(sy, cx, cz)
        sec = by_y.get(sy)
        if sec is None:  # never saved: air, with the biome of the nearest section
            near = min(by_y.values(), key=lambda s: abs(s["Y"][1] - sy), default=None)
            sec = {"Y": (BYTE, sy), "block_states": (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:air"]))}),
                   "biomes": near["biomes"] if near and "biomes" in near else
                   (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:plains"]))})}
            sections.append(sec)
            by_y[sy] = sec
        if len(counts) == 256 and all(n == 16 for n in counts.values()):
            # wholly below every column's lowest block, so all air now: the ready-made section
            sec["block_states"] = (COMPOUND, {"palette": anvil.palette_list(list(tmpl.entries)),
                                              **({"data": (LONGS, tmpl.packed)} if tmpl.packed else {})})
            fig["kinds"].update(tmpl.counts)
            fig["cells"] += 4096
            continue
        st = sec.get("block_states")
        if st is None:
            st = sec["block_states"] = (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:air"]))})
        st = st[1]
        entries, keys = _palette(st)
        indices = anvil.unpack_states(st["data"][1] if "data" in st else None, len(keys))
        lookup: dict[str, int] = {}
        for n, k in enumerate(keys):
            lookup.setdefault(k, n)
        tmap = []
        for k, e in zip(tmpl.keys, tmpl.entries):
            if k not in lookup:
                lookup[k] = len(entries)
                entries.append(e)
                keys.append(k)
            tmap.append(lookup[k])
        mapped = [tmap[i] for i in tmpl.indices]
        used = Counter()
        for c, n in counts.items():
            stop = c + 256 * n
            indices[c:stop:256] = mapped[c:stop:256]
            used.update(tmpl.indices[c:stop:256])
            fig["cells"] += n
        fig["kinds"].update({tmpl.keys[i]: k for i, k in used.items()})
        keep = sorted(set(indices))
        remap = {old: new for new, old in enumerate(keep)}
        st["palette"] = anvil.palette_list([entries[n] for n in keep])
        packed = anvil.pack_states([remap[n] for n in indices], len(keep))
        if packed is None:
            st.pop("data", None)
        else:
            st["data"] = (LONGS, packed)
    sections.sort(key=lambda s: s["Y"][1])
    root["Heightmaps"] = (COMPOUND, {})  # the server works them out again
    anvil._unlight(root)
    return fig


def columns_in(cx: int, cz: int, box) -> list[int]:
    x1, z1, x2, z2 = box
    xs = [x for x in range(16) if x1 <= cx * 16 + x <= x2]
    zs = [z for z in range(16) if z1 <= cz * 16 + z <= z2]
    return [z * 16 + x for z in zs for x in xs]


def fill_region(region_dir: str, rx: int, rz: int, box, dry_run: bool) -> dict:
    """Fill every chunk of one region file inside the box, and save it once (not on a dry run)."""
    began = time.time()
    writer = anvil.Writer(region_dir)
    reg = writer.region(rx, rz)
    x1, z1, x2, z2 = box
    total = {"cells": 0, "kinds": Counter(), "filled": 0, "generated": 0, "void": 0, "top": None,
             "chunks": 0, "unfinished": 0}
    for i in sorted(reg.chunks):
        cx, cz = rx * 32 + (i & 31), rz * 32 + (i >> 5)
        if not (x1 >> 4 <= cx <= x2 >> 4 and z1 >> 4 <= cz <= z2 >> 4):
            continue
        chunk = writer.load(cx, cz)
        if chunk is None:
            continue
        root = chunk[1][1]
        wanted = columns_in(cx, cz, box)
        if root.get("Status", (STRING, ""))[1] != "minecraft:full":
            total["unfinished"] += 1  # the server finishes it, bedrock and all
            continue
        fig = fill_chunk(root, wanted)
        for k in ("cells", "filled", "generated", "void"):
            total[k] += fig[k]
        total["kinds"].update(fig["kinds"])
        if fig["top"] is not None:
            total["top"] = max(total["top"] if total["top"] is not None else fig["top"], fig["top"])
        if fig["cells"]:
            writer.changed[cx, cz] = chunk
            writer.written.add((cx, cz))
    if writer.written:  # light: written chunks' neighbours in this file are relit too
        for cx, cz in list(writer.written):
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    key = (cx + dx, cz + dz)
                    if key in writer.changed or (key[0] >> 5, key[1] >> 5) != (rx, rz):
                        continue
                    chunk = writer.load(*key)
                    if chunk and chunk[1][1].get("Status", (STRING, ""))[1] == "minecraft:full":
                        anvil._unlight(chunk[1][1])
                        writer.changed[key] = chunk
    total["chunks"] = len(writer.written)
    if not dry_run and writer.changed:
        writer.save()
    total["seconds"] = round(time.time() - began, 2)
    return total


def regions_in(box) -> list[tuple[int, int]]:
    x1, z1, x2, z2 = box
    return [(rx, rz) for rx in range(x1 >> 9, (x2 >> 9) + 1) for rz in range(z1 >> 9, (z2 >> 9) + 1)]


def deepfill(region_dir, box, dry_run: bool = False, workers: int | None = None, progress=print) -> dict:
    """Fill under every column of the box (x1, z1, x2, z2) that needs it; the figures."""
    x1, z1, x2, z2 = box
    box = (min(x1, x2), min(z1, z2), max(x1, x2), max(z1, z2))
    todo = [(rx, rz) for rx, rz in regions_in(box) if (anvil.Path(region_dir) / f"r.{rx}.{rz}.mca").exists()]
    workers = max(1, min(workers or os.cpu_count() or 1, len(todo) or 1))
    total = {"cells": 0, "kinds": Counter(), "filled": 0, "generated": 0, "void": 0, "top": None,
             "chunks": 0, "unfinished": 0, "regions": len(todo)}
    began = time.time()

    def add(fig):
        for k in ("cells", "filled", "generated", "void", "chunks", "unfinished"):
            total[k] += fig[k]
        total["kinds"].update(fig["kinds"])
        if fig["top"] is not None:
            total["top"] = max(total["top"] if total["top"] is not None else fig["top"], fig["top"])

    if workers == 1:
        for n, (rx, rz) in enumerate(todo, 1):
            add(fig := fill_region(str(region_dir), rx, rz, box, dry_run))
            progress(f"  r.{rx}.{rz}.mca: {fig['filled']} columns, {fig['cells']:,} cells "
                     f"in {fig['seconds']}s ({n}/{len(todo)})")
    else:
        with ProcessPoolExecutor(workers) as pool:
            futures = {pool.submit(fill_region, str(region_dir), rx, rz, box, dry_run): (rx, rz) for rx, rz in todo}
            from concurrent.futures import as_completed
            for n, fut in enumerate(as_completed(futures), 1):
                rx, rz = futures[fut]
                add(fig := fut.result())
                progress(f"  r.{rx}.{rz}.mca: {fig['filled']} columns, {fig['cells']:,} cells "
                         f"in {fig['seconds']}s ({n}/{len(todo)})")
    total["seconds"] = round(time.time() - began, 2)
    total["box"] = box
    return total


def run(args) -> dict:
    """`bridge deepfill X1 Z1 X2 Z2`: guarded, locked, logged and entered in the build list."""
    from . import ledger, stats
    from .offline import region_dir, writing
    offline_window = os.environ.get("BRIDGE_OFFLINE", "").strip().lower() in ("1", "true", "yes")
    stopped = args.server_stopped or offline_window
    rdir = region_dir(args)
    if not args.dry_run:
        if not stopped:
            raise SystemExit("deepfill writes the region files: only in an offline window (BRIDGE_OFFLINE=1) "
                             "or with --server-stopped once you have stopped the server.")
        try:
            anvil.guard(rdir, server_stopped=stopped)
        except anvil.ServerRunning as e:
            raise SystemExit(str(e)) from e
    box = (args.x1, args.z1, args.x2, args.z2)
    label = f"deepfill {min(args.x1, args.x2)} {min(args.z1, args.z2)} {max(args.x1, args.x2)} {max(args.z1, args.z2)}"
    print(f"{'Measuring' if args.dry_run else 'Filling'} under {label.removeprefix('deepfill ')}"
          f"{' (dry run: nothing is written)' if args.dry_run else ''}")
    if args.dry_run:
        fig = deepfill(rdir, box, dry_run=True, workers=args.workers)
    else:
        with writing():
            fig = deepfill(rdir, box, dry_run=False, workers=args.workers)
    kinds = {k.partition("[")[0]: n for k, n in fig["kinds"].most_common()}
    entry = None
    if not args.dry_run and fig["cells"]:
        bx1, bz1, bx2, bz2 = fig["box"]
        say = args.say or label
        entry = ledger.record(((bx1, BOTTOM, bz1), (bx2, fig["top"], bz2)), None, name=label, say=say)["id"]
        stats.log_event("blocks", label=label, transport="region", commands=0, calls=0, errors=0,
                        error_examples=[], seconds=fig["seconds"], pace=0, cells=kinds, cell_count=fig["cells"],
                        say=say, request=say, entry=entry, chunks_written=fig["chunks"], columns=fig["filled"],
                        void_columns=fig["void"], regions=fig["regions"])
    rate = fig["cells"] / max(fig["seconds"], 1e-6)
    print(f"{'Would fill' if args.dry_run else 'Filled'} {fig['filled']:,} columns, {fig['cells']:,} cells in "
          f"{fig['chunks']:,} chunks of {fig['regions']} region files in {fig['seconds']}s ({rate:,.0f} cells/s)"
          + (f", build #{entry} (no undo: restore a backup to take it away)" if entry else "") + ".")
    print(f"Left alone: {fig['generated']:,} columns of generated land (bedrock at -64), "
          f"{fig['void']:,} columns with no blocks at all (open void), "
          f"{fig['unfinished']:,} chunks the server has only partly generated.")
    if kinds:
        print("Blocks: " + ", ".join(f"{n:,} {k}" for k, n in list(kinds.items())[:12]))
    return fig
