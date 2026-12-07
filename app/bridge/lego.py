"""A build as a real LEGO model: an LDraw file and a parts list to order.

`bridge lego` takes a grid or `.nbt` (or a box of the world, or a build from
the list) and writes, in app/out/:

- `<name>.ldr`: the model in LDraw, the open format BrickLink Studio, LeoCAD
  and LDView read; one step a layer, so Studio can make building
  instructions from it;
- `<name>.bricklink.xml`: a BrickLink wanted list (part, colour, quantity),
  to upload and order;
- `<name>.parts.csv`: the same list to read.

Two scales. `brick` (default): a block is a 1 x 1 brick, 8 mm square and 9.6 mm
tall, so the model is a fifth taller than the build. `cube`: a block is 2 x 2
studs and a brick plus two plates tall (16 mm each way), true to shape and
four to ten times the parts. Each layer is merged into the largest bricks or
plates that fit (up to 2 x 8), long sides crossing from layer to layer so the
layers bind. A layer of plates under the bottom one holds it together
(`--no-base` leaves it off). `--hollow` leaves out cells hidden on all six
sides, which saves parts but can leave a roof or a floor with nothing under
it: the command says how many separate pieces the model falls into. Only
plain bricks and plates are used: stairs and slabs become whole
blocks, glass becomes clear bricks, water light blue, and thin things
(torches, flowers, carpets, panes, doors) are left out and counted.

Not every part is made in every colour: check the wanted list against what
sellers have before ordering. Sizes and part numbers are from the LDraw
parts library and the LDraw file format; colour codes from LDraw's
LDConfig and BrickLink's colour guide.
"""

import os
from pathlib import Path

from .image import BLOCK_COLOURS, _lab
from .region import AIR
from .survey import color, is_plant

# (BrickLink name, LDraw code, BrickLink id, RGB) - solid colours in production
SOLID = [
    ("Black", 0, 11, "1B2A34"), ("White", 15, 1, "F4F4F4"), ("Light Bluish Gray", 71, 86, "969696"),
    ("Dark Bluish Gray", 72, 85, "646464"), ("Red", 4, 5, "B40000"), ("Dark Red", 320, 59, "720012"),
    ("Blue", 1, 7, "1E5AA8"), ("Dark Blue", 272, 63, "19325A"), ("Medium Blue", 73, 42, "7396C8"),
    ("Medium Azure", 322, 156, "68C3E2"), ("Yellow", 14, 3, "FAC80A"), ("Bright Light Yellow", 226, 103, "FFEC6C"),
    ("Bright Light Orange", 191, 110, "FCAC00"), ("Orange", 25, 4, "D67923"), ("Dark Orange", 484, 68, "91501C"),
    ("Green", 2, 6, "00852B"), ("Dark Green", 288, 80, "00451A"), ("Bright Green", 10, 36, "58AB41"),
    ("Lime", 27, 34, "A5CA18"), ("Sand Green", 378, 48, "708E7C"), ("Olive Green", 330, 155, "77774E"),
    ("Tan", 19, 2, "D7BA8C"), ("Dark Tan", 28, 69, "897D62"), ("Reddish Brown", 70, 88, "5F3109"),
    ("Dark Brown", 308, 120, "352100"), ("Medium Nougat", 84, 150, "AA7D55"), ("Nougat", 92, 28, "BB805A"),
    ("Bright Pink", 29, 104, "FF9ECD"), ("Dark Pink", 5, 47, "D3359D"), ("Magenta", 26, 71, "901F76"),
    ("Medium Lavender", 30, 157, "A06EB9"), ("Dark Turquoise", 3, 39, "069D9F"), ("Sand Blue", 379, 55, "70819A"),
]
# Transparent colours; their BrickLink ids were read from a summary of BrickLink's guide, not its text.
CLEAR = [
    ("Trans-Clear", 47, 12, "FCFCFC"), ("Trans-Light Blue", 43, 15, "AEE9EF"), ("Trans-Red", 36, 17, "C91A09"),
    ("Trans-Yellow", 46, 19, "F5CD2F"), ("Trans-Orange", 57, 98, "F08F1C"), ("Trans-Green", 34, 20, "237841"),
]
# (short side, long side) in studs -> part; the long side lies along LDraw x
BRICKS = {(1, 1): "3005", (1, 2): "3004", (1, 3): "3622", (1, 4): "3010", (1, 6): "3009", (1, 8): "3008",
          (2, 2): "3003", (2, 3): "3002", (2, 4): "3001", (2, 6): "2456", (2, 8): "3007"}
PLATES = {(1, 1): "3024", (1, 2): "3023", (1, 3): "3623", (1, 4): "3710", (1, 6): "3666", (1, 8): "3460",
          (2, 2): "3022", (2, 3): "3021", (2, 4): "3020", (2, 6): "3795", (2, 8): "3034"}
STUD, BRICK_H, PLATE_H = 20, 24, 8  # LDraw units; -y is up
SCALES = {"brick": (1, ["brick"]), "cube": (2, ["brick", "plate", "plate"])}  # studs a block, layers a block

# Blocks too thin or small to be a brick: left out of the model.
THIN = ("torch", "lantern", "button", "lever", "pressure_plate", "carpet", "rail", "sign", "banner", "ladder",
        "pane", "bars", "chain", "candle", "head", "skull", "cobweb", "tripwire", "door", "fence", "wall_",
        "flower_pot", "end_rod", "lightning_rod", "campfire", "bell", "anvil", "dripstone", "amethyst_",
        "frame", "painting", "scaffolding", "vine", "lichen", "petals", "moss_carpet", "lily_pad",
        "_wall", "trapdoor")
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


def _rgb(hexa: str) -> tuple[int, int, int]:
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))


_LAB = {name: _lab(_rgb(h)) for name, _, _, h in SOLID + CLEAR}
COLOUR = {c[0]: c for c in SOLID + CLEAR}


def _nearest(rgb, table) -> str:
    lab = _lab(rgb)
    return min(table, key=lambda c: sum((a - b) ** 2 for a, b in zip(_LAB[c[0]], lab)))[0]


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
    if any(k in name for k in THIN):
        return None
    base = name.removesuffix("_slab").removesuffix("_stairs")
    if "glass" in name:
        tint = BLOCK_COLOURS.get(name.replace("stained_glass", "concrete"))
        return _nearest(tint, CLEAR) if tint and "tinted" not in name else "Trans-Clear"
    return _nearest(block_rgb(base), SOLID)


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


def merge(studs: dict, kind: str, cross: bool) -> list[tuple]:
    """One layer of {(x, z): colour} as parts: [(part, colour, x, z, dx, dz)],
    each the largest that fits, long sides along x, or along z when `cross`."""
    sizes = sorted(BRICKS if kind == "brick" else PLATES, key=lambda s: -s[0] * s[1])
    free = dict(studs)
    out = []
    for x, z in sorted(studs, key=lambda p: (p[1], p[0]) if not cross else p):
        if (x, z) not in free:
            continue
        col = free[(x, z)]
        for short, long in sizes:
            shapes = [(short, long), (long, short)] if cross else [(long, short), (short, long)]
            for dx, dz in dict.fromkeys(shapes):
                spot = [(x + i, z + j) for i in range(dx) for j in range(dz)]
                if all(free.get(s) == col for s in spot):
                    for s in spot:
                        del free[s]
                    table = BRICKS if kind == "brick" else PLATES
                    out.append((table[(short, long)], col, x, z, dx, dz))
                    break
            else:
                continue
            break
    return out


def model(cells: dict, scale: str = "brick", hollow: bool = False, base: bool = True) -> dict:
    """{(right, up, forward): block} -> the model: layers of parts, what was
    left out, and its size. Right becomes LDraw x, forward LDraw z. With
    `base`, a layer of plates in the bottom layer's commonest colour goes
    under it, so bricks side by side at the bottom are held together."""
    per, kinds = SCALES[scale]
    colours, left_out = {}, {}
    for pos, block in cells.items():
        col = lego_colour(block)
        if col:
            colours[pos] = col
        elif block.partition("[")[0].removeprefix("minecraft:") not in AIR:
            name = block.partition("[")[0]
            left_out[name] = left_out.get(name, 0) + 1
    shown = visible(colours) if hollow else colours
    if not shown:
        return {"layers": [], "left_out": left_out, "hidden": 0, "size": (0, 0, 0), "per": per, "kinds": kinds}
    r0 = min(p[0] for p in shown)
    f0 = min(p[2] for p in shown)
    u0 = min(p[1] for p in shown)
    top = max(p[1] for p in shown)
    layers = []
    for u in range(u0, top + 1):
        studs = {}
        for (r, uu, f), col in shown.items():
            if uu == u:
                for i in range(per):
                    for j in range(per):
                        studs[((r - r0) * per + i, (f - f0) * per + j)] = col
        if base and not layers and studs:
            common = max(set(studs.values()), key=list(studs.values()).count)
            layers.append(("plate", merge(dict.fromkeys(studs, common), "plate", cross=False)))
        for kind in kinds:
            n = len(layers)
            layers.append((kind, merge(studs, kind, cross=n % 2 == 1) if studs else []))
    size = ((max(p[0] for p in shown) - r0 + 1) * per, (max(p[2] for p in shown) - f0 + 1) * per, top - u0 + 1)
    return {"layers": layers, "left_out": left_out, "hidden": len(colours) - len(shown), "size": size,
            "per": per, "kinds": kinds}


def pieces(layers: list) -> int:
    """How many separate pieces the model falls into: parts join when one
    sits on another's studs."""
    parent = {}

    def find(a):
        while parent.setdefault(a, a) != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    below = {}
    for n, (_, parts) in enumerate(layers):
        here = {}
        for k, (_, _, x, z, dx, dz) in enumerate(parts):
            find((n, k))
            for i in range(dx):
                for j in range(dz):
                    here[(x + i, z + j)] = (n, k)
                    if (x + i, z + j) in below:
                        parent[find((n, k))] = find(below[(x + i, z + j)])
        below = here
    return len({find(a) for a in parent})


def ldraw(m: dict, name: str, source: str) -> str:
    """The model as an LDraw file: one step a layer, bottom first."""
    lines = [f"0 {name}", f"0 Name: {name}.ldr", "0 Author: Craft with Claude (bridge lego)",
             f"0 // from {source}", ""]
    y = 0
    for kind, parts in m["layers"]:
        y -= BRICK_H if kind == "brick" else PLATE_H
        for part, col, x, z, dx, dz in parts:
            cx, cz = (x + dx / 2) * STUD, (z + dz / 2) * STUD
            turn = "0 0 1 0 1 0 -1 0 0" if dz > dx else "1 0 0 0 1 0 0 0 1"
            lines.append(f"1 {COLOUR[col][1]} {cx:g} {y} {cz:g} {turn} {part}.dat")
        lines.append("0 STEP")
    return "\n".join(lines) + "\n"


def parts_list(m: dict) -> list[tuple]:
    """[(part, kind name, colour, count)], most first."""
    count = {}
    for kind, parts in m["layers"]:
        for part, col, _, _, dx, dz in parts:
            key = (part, f"{kind.capitalize()} {min(dx, dz)} x {max(dx, dz)}", col)
            count[key] = count.get(key, 0) + 1
    return sorted(((p, n, c, q) for (p, n, c), q in count.items()), key=lambda t: (-t[3], t[0], t[2]))


def bricklink_xml(rows) -> str:
    items = "".join(f"<ITEM><ITEMTYPE>P</ITEMTYPE><ITEMID>{p}</ITEMID><COLOR>{COLOUR[c][2]}</COLOR>"
                    f"<MINQTY>{q}</MINQTY></ITEM>\n" for p, _, c, q in rows)
    return f"<INVENTORY>\n{items}</INVENTORY>\n"


def size_mm(m: dict) -> tuple[float, float, float]:
    w, d, _ = m["size"]
    h = sum(9.6 if kind == "brick" else 3.2 for kind, _ in m["layers"])
    return w * 8.0, d * 8.0, round(h, 1)


# -- the command -------------------------------------------------------------

def cmd_lego(args) -> None:
    """Write a build as an LDraw model and a parts list (see the module text)."""
    from . import cube, ledger, worlds
    from .common import connect, flush_if_changed, shown
    from .region import World
    if args.file:
        header, _, cells = cube.load(args.file)
        name = args.name or header.get("name") or Path(args.file).stem
        source = shown(Path(args.file))
    else:
        if args.build:
            entry = ledger.find(args.build)
            if not entry or not entry.get("lo"):
                raise SystemExit(f"No build {args.build} in the list: see `python3 -m bridge list`")
            lo, hi, name = entry["lo"], entry["hi"], args.name or entry["name"]
        elif args.box:
            lo, hi, name = args.box[:3], args.box[3:], args.name or "box"
        else:
            raise SystemExit("Give a grid or .nbt file, --build \"#N\", or --box X1 Y1 Z1 X2 Y2 Z2.")
        lo, hi = [min(a, b) for a, b in zip(lo, hi)], [max(a, b) for a, b in zip(lo, hi)]
        with connect() as rcon:
            flush_if_changed(rcon, args.flush)
        world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
        cells = {(x - lo[0], y - lo[1], z - lo[2]): world.block(x, y, z) for x in range(lo[0], hi[0] + 1)
                 for y in range(lo[1], hi[1] + 1) for z in range(lo[2], hi[2] + 1)}
        source = "{} {} {} to {} {} {}".format(*lo, *hi)
    m = model(cells, args.scale, args.hollow, not args.no_base)
    if not m["layers"]:
        raise SystemExit("Nothing in it becomes a brick (only air or thin things).")
    stem = ledger.slug(name)
    out = Path("out")
    out.mkdir(exist_ok=True)
    rows = parts_list(m)
    (out / f"{stem}.ldr").write_text(ldraw(m, stem, source))
    (out / f"{stem}.bricklink.xml").write_text(bricklink_xml(rows))
    (out / f"{stem}.parts.csv").write_text("part,description,colour,ldraw_colour,bricklink_colour,quantity\n" + "".join(
        f"{p},{n},{c},{COLOUR[c][1]},{COLOUR[c][2]},{q}\n" for p, n, c, q in rows))
    total = sum(r[3] for r in rows)
    w, d, h = size_mm(m)
    print(f"{name}: {total:,} parts in {len(rows)} lots, {len({r[2] for r in rows})} colours, "
          f"{m['size'][0]} x {m['size'][1]} studs, {w / 10:.1f} x {d / 10:.1f} x {h / 10:.1f} cm, {len(m['layers'])} layers "
          f"({args.scale} scale)")
    split = pieces(m["layers"])
    if split > 1:
        print(f"It falls into {split} separate pieces: parts that touch nothing above or below, "
              "or overhangs held by nothing. Join them before building it.")
    if m["hidden"]:
        print(f"{m['hidden']:,} cells hidden on every side were left out (--hollow).")
    if m["left_out"]:
        top = sorted(m["left_out"].items(), key=lambda kv: -kv[1])
        print("Left out, too thin for a brick: " + ", ".join(f"{n} {k}" for k, n in top[:8])
              + (f" and {len(top) - 8} more kinds" if len(top) > 8 else ""))
    print(f"Wrote {shown(out / (stem + '.ldr'))} (open in BrickLink Studio or LeoCAD), "
          f"{shown(out / (stem + '.bricklink.xml'))} (upload as a BrickLink wanted list) and "
          f"{shown(out / (stem + '.parts.csv'))}. Check each part is made in its colour before ordering.")
