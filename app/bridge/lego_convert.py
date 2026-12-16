"""A Minecraft build turned into a LEGO brick file: one way into `bridge lego`.

A LEGO model designed in parts (see `lego.py`) is the better model: a 3 x 3
slab is one 3 x 3 plate there, where a build of blocks becomes a part per
block's worth of studs. This turns a grid, a `.nbt`, a build from the list or a
box of the world into placed parts anyway, as a starting point to refine.

Two scales. `brick` (default): a block is a 1 x 1 brick, so the model is a fifth
taller than the build. `cube`: a block is 2 x 2 studs and a brick plus two
plates tall, 16 mm each way, true to shape. Each layer is merged, colour by
colour, into the largest bricks or plates that fit, crossing direction every
layer, on a layer of plates (`--no-base` leaves it off). Blocks take the
nearest LEGO colour; stairs and slabs become whole bricks, glass clear, water
light blue; thin things (torches, flowers, carpets, panes, doors, fences) are
left out and counted. `--hollow` leaves out cells hidden on every side.
Reading the world needs only its saved files: the server is asked to save
first when it is running.
"""

import os
from pathlib import Path

from .image import BLOCK_COLOURS
from .lego import CLEAR, Placed, merge, nearest, placed_from
from .region import AIR
from .survey import color, is_plant

# Blocks too thin or small to be a brick: left out of the model.
THIN = ("torch", "lantern", "button", "lever", "pressure_plate", "carpet", "rail", "sign", "banner", "ladder",
        "pane", "bars", "chain", "candle", "head", "skull", "cobweb", "tripwire", "door", "fence", "wall_",
        "flower_pot", "end_rod", "lightning_rod", "campfire", "bell", "anvil", "dripstone", "amethyst_",
        "frame", "painting", "scaffolding", "vine", "lichen", "petals", "moss_carpet", "lily_pad",
        "_wall", "trapdoor", "wheat", "carrots", "potatoes", "beetroots")
# Whole blocks whose names hold one of those words.
WHOLE = {"sea_lantern", "amethyst_block", "budding_amethyst"}
SOLID_PLANTS = ("_leaves", "_log", "_wood", "_mushroom_block", "mushroom_stem")
# Common building blocks the mural table lacks (approximate average colours).
MORE_COLOURS = {
    "stone_bricks": (138, 137, 138), "mossy_stone_bricks": (120, 128, 108), "cobblestone": (136, 135, 136),
    "mossy_cobblestone": (110, 118, 94), "bricks": (150, 97, 83), "smooth_stone": (159, 159, 159),
    "deepslate_bricks": (70, 70, 71), "deepslate_tiles": (54, 54, 55), "cobbled_deepslate": (77, 77, 80),
    "blackstone": (42, 36, 41), "polished_blackstone_bricks": (48, 42, 49), "tuff_bricks": (98, 102, 95),
    "mud_bricks": (137, 104, 79), "quartz_block": (235, 229, 222), "nether_bricks": (44, 21, 26),
    "red_nether_bricks": (69, 7, 9), "prismarine_bricks": (99, 171, 158), "end_stone_bricks": (218, 224, 162),
    "oak_log": (98, 64, 32), "spruce_log": (58, 37, 16), "birch_log": (216, 215, 210),
    "dark_oak_log": (60, 47, 26), "jungle_log": (90, 62, 28), "acacia_log": (103, 96, 86),
    "cherry_log": (54, 33, 44), "mangrove_log": (84, 66, 36),
    "oak_leaves": (60, 120, 40), "spruce_leaves": (40, 80, 45), "birch_leaves": (90, 130, 60),
    "dark_oak_leaves": (45, 95, 30), "jungle_leaves": (50, 130, 30), "acacia_leaves": (80, 125, 35),
    "cherry_leaves": (230, 172, 196), "azalea_leaves": (90, 115, 45), "mangrove_leaves": (80, 120, 40),
    "copper_block": (192, 107, 79), "exposed_copper": (161, 125, 103), "weathered_copper": (108, 153, 110),
    "oxidized_copper": (82, 162, 132), "gold_block": (246, 208, 61), "iron_block": (220, 220, 220),
    "hay_block": (166, 136, 38), "pumpkin": (198, 118, 24), "melon": (111, 145, 30), "glowstone": (171, 131, 84),
    "sea_lantern": (172, 199, 190), "obsidian": (15, 10, 24), "netherrack": (97, 38, 38),
}
PREFIXES = ("waxed_", "polished_", "smooth_", "cut_", "chiseled_", "cracked_", "stripped_", "infested_")


def lego_colour(block: str) -> str | None:
    """The LEGO colour a block becomes, or None if it is left out (air, thin things)."""
    name = block.removeprefix("minecraft:").partition("[")[0]
    if name in AIR or name == "snow" or name == "light":
        return None
    if name == "water":
        return "Trans-Light Blue"
    if name == "lava":
        return "Trans-Orange"
    if is_plant(name) and not name.endswith(SOLID_PLANTS):
        return None
    if is_thin(name):
        return None
    base = name.removesuffix("_slab").removesuffix("_stairs")
    if "glass" in name:
        tint = BLOCK_COLOURS.get(name.replace("stained_glass", "concrete"))
        return nearest(tint, CLEAR) if tint and "tinted" not in name else "Trans-Clear"
    return nearest(block_rgb(base))


def is_thin(name: str) -> bool:
    """Whether a block is too thin or small to be a brick or a cube."""
    return name not in WHOLE and any(k in name for k in THIN)


def block_rgb(base: str) -> tuple[int, int, int]:
    """A block's average colour: the tables first, trying the plural, planks
    and the name without a finish (polished, cut, stripped...), then a guess
    from words in its name."""
    plain = "_".join(w for w in base.split("_") if w + "_" not in PREFIXES)
    names = [base, plain] if plain and plain != base else [base]
    for n in names:
        for c in (n, n + "s", n + "_block", n + "_planks", n.replace("_wood", "_log")):
            rgb = MORE_COLOURS.get(c) or BLOCK_COLOURS.get(c)
            if rgb:
                return rgb
    return color(base)


def visible(cells: dict) -> dict:
    """The cells with at least one face open (hidden ones carry nothing to see)."""
    def shut(p):
        x, y, z = p
        return all((x + dx, y + dy, z + dz) in cells for dx, dy, dz in
                   ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)))
    return {p: c for p, c in cells.items() if not shut(p)}


def blocks_to_parts(cells: dict, scale: str = "brick", hollow: bool = False, base: bool = True,
                    covers: list | None = None):
    """{(right, up, forward): block} -> (placed parts, {left-out block: count}, hidden cells).
    `covers`, when given, gets one {cell: studs} per part: which of `cells` the part stands for
    and with how many of its studs (the base plates stand for the bottom layer's cells)."""
    per, kinds = {"brick": (1, ["brick"]), "cube": (2, ["brick", "plate", "plate"])}[scale]
    colours, left_out = {}, {}
    for pos, block in cells.items():
        col = lego_colour(block)
        name = block.partition("[")[0].removeprefix("minecraft:")
        if col:
            colours[pos] = col
        elif name not in AIR:
            left_out[name] = left_out.get(name, 0) + 1
    shown = visible(colours) if hollow else colours
    if not shown:
        return [], left_out, 0
    r0, u0, f0 = (min(p[i] for p in shown) for i in range(3))
    top = max(p[1] for p in shown)
    parts, y, layer = [], 0, 0
    for u in range(u0, top + 1):
        studs, owner = {}, {}
        for (r, uu, f), col in shown.items():
            if uu == u:
                for i in range(per):
                    for j in range(per):
                        studs[((r - r0) * per + i, (f - f0) * per + j)] = col
                        owner[((r - r0) * per + i, (f - f0) * per + j)] = (r, uu, f)

        def cover(x, z, dx, dz):
            if covers is not None:
                got: dict = {}
                for i in range(dx):
                    for j in range(dz):
                        c = owner[(x + i, z + j)]
                        got[c] = got.get(c, 0) + 1
                covers.append(got)
        if base and not parts and studs:
            for p, x, z, dx, dz in merge(set(studs), "plate"):
                parts.append(placed_from(p, max(set(studs.values()), key=list(studs.values()).count), x, y, z, dx, dz))
                cover(x, z, dx, dz)
            y += 1
        for kind in kinds:
            for col in sorted(set(studs.values())):
                mine = {s for s, c in studs.items() if c == col}
                for p, x, z, dx, dz in merge(mine, kind, cross=layer % 2 == 1):
                    parts.append(placed_from(p, col, x, y, z, dx, dz))
                    cover(x, z, dx, dz)
            y += 3 if kind == "brick" else 1
            layer += 1
    return parts, left_out, len(colours) - len(shown)


def read_source(args) -> dict:
    """What a conversion starts from: {name, cells, note, local, source, world, lo, file}. cells are
    {position: block}; local: positions are (right, up, forward) of a cube, not world x y z from
    the box's low corner `lo`. source: how a `.brick` names it (`box X1 Y1 Z1 X2 Y2 Z2`,
    `build #N`, `file <path>`)."""
    from . import cube, ledger, worlds
    from .common import connect, flush_if_changed, shown as show
    from .rcon import RconError
    from .region import World
    if args.file:
        header, _, cells = cube.load(args.file)
        name = args.name or header.get("name") or Path(args.file).stem
        where = show(Path(args.file))
        return {"name": name, "cells": cells, "note": f"from {where}", "local": True, "source": f"file {where}",
                "world": None, "lo": None, "file": str(Path(args.file).resolve())}
    if args.build:
        entry = ledger.find(args.build)
        if not entry or not entry.get("lo"):
            raise SystemExit(f"No build {args.build} in the list: see `python3 -m bridge list`")
        lo, hi, name = entry["lo"], entry["hi"], args.name or entry["name"]
        source = f"build #{entry['id']}" if entry.get("id") else f"build {args.build}"
    elif args.box:
        lo, hi, name = args.box[:3], args.box[3:], args.name or "box"
        source = None
    else:
        raise SystemExit("Give a .brick, grid or .nbt file, --build \"#N\", or --box X1 Y1 Z1 X2 Y2 Z2.")
    lo, hi = [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]
    try:
        with connect() as rcon:
            flush_if_changed(rcon, args.flush)
    except (RconError, OSError):
        print("The server isn't answering: reading the world as it was last saved.")
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    cells = {(x - lo[0], y - lo[1], z - lo[2]): world.block(x, y, z) for x in range(lo[0], hi[0] + 1)
             for y in range(lo[1], hi[1] + 1) for z in range(lo[2], hi[2] + 1)}
    box = "{} {} {} {} {} {}".format(*lo, *hi)
    return {"name": name, "cells": cells, "note": "from the world, {} {} {} to {} {} {}".format(*lo, *hi),
            "local": False, "source": f"{source}, box {box}" if source else f"box {box}",
            "world": worlds.level(), "lo": lo, "file": None}


def read_cells(args) -> tuple[str, dict, str, bool]:
    """(name, {position: block}, note, local) from a grid or .nbt file, --build or --box (see read_source)."""
    got = read_source(args)
    return got["name"], got["cells"], got["note"], got["local"]


def shrink(cells: dict, k: int) -> dict:
    """The build k times smaller each way: each k x k x k group of blocks becomes one, if at least
    a quarter of it is solid, taking the block of its highest solid cell (what shows from above:
    a track's surface over its ground, a roof over its walls)."""
    if k == 1:
        return cells
    groups: dict = {}
    for (r, u, f), block in cells.items():
        if block.partition("[")[0].removeprefix("minecraft:") in AIR:
            continue
        groups.setdefault((r // k, u // k, f // k), []).append((u, block))
    need = max(1, (k ** 3) // 4)
    return {g: max(members)[1] for g, members in groups.items() if len(members) >= need}


def groups(cells: dict, k: int) -> dict:
    """{shrunk cell: [the solid cells of the build it stands for]} for `shrink(cells, k)`."""
    out: dict = {}
    for (r, u, f), block in cells.items():
        if block.partition("[")[0].removeprefix("minecraft:") not in AIR:
            out.setdefault((r // k, u // k, f // k), []).append((r, u, f))
    return out


def fit_budget(cells: dict, budget: int, scale: str, hollow: bool, base: bool, covers: list | None = None):
    """(k, parts, left_out, hidden): the smallest shrink that brings the model to `budget` parts or fewer
    (k = 1 is full size; k up to 16). `covers`: as blocks_to_parts, for the shrink chosen."""
    for k in range(1, 17):
        if covers is not None:
            covers.clear()
        parts, left_out, hidden = blocks_to_parts(shrink(cells, k), scale, hollow, base, covers)
        if len(parts) <= budget:
            return k, parts, left_out, hidden
    return k, parts, left_out, hidden


def from_minecraft(args, info: dict | None = None) -> tuple[str, list[Placed], str, list[str]]:
    """(name, parts, note, problems) from a grid or .nbt file, --build or --box. `info`, when given,
    gets what a `.brick` records and credits need: the source, world, shrink, the cells read,
    and for each part the cells it stands for ({cell: studs}) and each shrunk cell's members."""
    src = read_source(args)
    name, cells, note = src["name"], src["cells"], src["note"]
    budget = getattr(args, "budget", None)
    covers: list = []
    k = 1
    if budget:
        k, parts, left_out, hidden = fit_budget(cells, budget, args.scale, args.hollow, not args.no_base, covers)
        note += f", shrunk {k}x each way to fit {budget:,} parts" if k > 1 else f", fits {budget:,} parts at full size"
        if len(parts) > budget:
            note += f" (still {len(parts):,} parts at the smallest shrink tried)"
    else:
        parts, left_out, hidden = blocks_to_parts(cells, args.scale, args.hollow, not args.no_base, covers)
    if info is not None:
        info.update(src, k=k, budget=budget, covers=covers, groups=groups(cells, k) if k > 1 else None,
                    scale=args.scale, hollow=args.hollow)
    problems = []
    if hidden:
        problems.append(f"{hidden:,} cells hidden on every side were left out (--hollow).")
    if left_out:
        top = sorted(left_out.items(), key=lambda kv: -kv[1])
        problems.append("Left out, too thin for a brick: " + ", ".join(f"{n} {k}" for k, n in top[:8])
                        + (f" and {len(top) - 8} more kinds" if len(top) > 8 else ""))
    return name, parts, f"{note}, {args.scale} scale", problems
