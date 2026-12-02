"""Make or update the central block list, app/bridge/blocks.json: one
two-character code for every block the server has, and for the settings that
change a block's shape (stair facing and half, slab type, log axis).

    python3 scripts/make_blocks.py   (from app/, with the server and the live connection running)

Codes already in the file never change: new blocks get new codes, so every
grid ever written keeps its meaning. Leaves always mean persistent leaves.
Settings the game works out by itself (leaf distance, stair shape, fence and
wall connections, waterlogging) are not part of any code.
"""

import itertools
import json
import string
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.append(str(Path(__file__).resolve().parent.parent / ".deps"))

OUT = Path(__file__).resolve().parent.parent / "bridge" / "blocks.json"
FIXED = {"..": "air", "~~": "water"}  # the two everyone should know at a glance
ALPHABET = string.ascii_uppercase + string.ascii_lowercase + string.digits
AXIS = ("_log", "_wood", "_stem", "_hyphae", "_pillar", "basalt", "hay_block", "bone_block",
        "bamboo_block", "froglight", "deepslate", "muddy_mangrove_roots", "chain")
NOT_AXIS = ("deepslate_", "_deepslate", "polished_deepslate", "chiseled_deepslate", "cobbled_deepslate",
            "infested_deepslate", "reinforced_deepslate")


def variants(name: str) -> list[str]:
    """The block with each shape setting that matters, the default first."""
    if name.endswith("_leaves"):
        return [f"{name}[persistent=true]"]
    if name.endswith("_stairs"):
        default = [name]
        return default + [f"{name}[facing={f},half={h}]" for h in ("bottom", "top")
                          for f in ("north", "east", "south", "west") if (f, h) != ("north", "bottom")]
    if name.endswith("_slab"):
        return [name, f"{name}[type=top]", f"{name}[type=double]"]
    if any(k in name for k in AXIS) and not (name != "deepslate" and any(k in name for k in NOT_AXIS)):
        return [name, f"{name}[axis=x]", f"{name}[axis=z]"]
    return [name]


# Blocks builders reach for most get the most memorable codes: these first,
# then the rest from the shortest name up.
CORE = ["stone", "sand", "dirt", "glass", "gravel", "grass_block", "cobblestone", "sandstone", "oak_planks",
        "oak_log", "spruce_planks", "spruce_log", "birch_planks", "birch_log", "dark_oak_planks",
        "dark_oak_log", "stone_bricks", "bricks", "andesite", "diorite", "granite", "calcite", "clay",
        "terracotta", "deepslate", "moss_block", "mud", "snow_block", "ice", "quartz_block", "smooth_stone",
        "white_concrete", "black_concrete", "red_concrete", "blue_concrete", "yellow_concrete",
        "green_concrete", "white_wool", "red_wool", "pink_wool", "gold_block", "iron_block"]


def candidates(block: str):
    """Memorable codes first: Oak Planks -> Op, Stone -> St, then St's neighbours."""
    words = block.split("[")[0].split("_")
    first = words[0]
    if len(words) > 1:
        yield first[0].upper() + words[1][0]
        yield first[0].upper() + words[-1][0]
    for c in first[1:]:
        yield first[0].upper() + c
    for w in words[1:]:
        for c in w:
            yield first[0].upper() + c


def main() -> None:
    from mcpq import Minecraft
    mc = Minecraft("127.0.0.1", 1789)
    names = sorted(str(b) for b in mc.blocks)
    old = json.loads(OUT.read_text())["codes"] if OUT.exists() else {}
    codes = dict(old)
    taken = set(codes) | set(FIXED)
    known = set(codes.values())
    spare = ("".join(p) for p in itertools.product(ALPHABET, repeat=2))
    added = 0
    for code, block in FIXED.items():
        codes.setdefault(code, block)
    order = [n for n in CORE if n in names] + sorted((n for n in names if n not in CORE), key=lambda n: (len(n), n))
    blocks = [b for n in order for b in variants(n)]
    for block in blocks:  # the plain blocks take the memorable codes first
        if "[" in block or block in known or block in FIXED.values():
            continue
        code = next((c for c in candidates(block) if c not in taken and all(ch in ALPHABET for ch in c)), None)
        if code:
            codes[code] = block
            taken.add(code)
            known.add(block)
            added += 1
    for block in blocks:
        if block in known or block in FIXED.values():
            continue
        code = next(c for c in spare if c not in taken)
        codes[code] = block
        taken.add(code)
        known.add(block)
        added += 1
    OUT.write_text(json.dumps({
        "about": "Every block, as a two-character code. Grids use these codes; `  ` (two spaces) "
                 "leaves a cell as it is. Leaves always mean persistent leaves. Made by "
                 "scripts/make_blocks.py from the server's own list; a code never changes.",
        "minecraft": mc.getMinecraftVersion(),
        "codes": dict(sorted(codes.items(), key=lambda kv: kv[1])),
    }, indent=0, sort_keys=False))
    print(f"{len(codes)} codes in {OUT.name} ({added} new)")


if __name__ == "__main__":
    main()
