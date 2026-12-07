"""Place blocks over the live connection (the mcpq plugin, gRPC) instead of
one RCON command at a time.

RCON sends a command and waits for its reply, about a millisecond each, so a
build of scattered blocks costs thousands of round trips. mcpq takes every
position of one block type in one call. A batch of plain fill/setblock
commands is turned into its final cells, grouped by block, and placed in a
safe order: solids, then air, then fluids, then things that stand on others.

Optional: used when the mcpq Python client is installed (app/.deps, see
`python3 -m bridge setup --live`) and the plugin answers; otherwise, or for
commands with a mode (hollow, keep, replace...), or when BRIDGE_LIVE=0, the
bridge uses RCON as before. Dev only: nothing of this reaches Apex.
"""

import os
import sys
import time
from pathlib import Path

from .settings import number

DEPS = Path(__file__).resolve().parent.parent / ".deps"
MAX_CELLS = 2_000_000  # BRIDGE_LIVE_MAX_CELLS: above this a batch goes by RCON fills instead
# How a build rises (see grow_seconds and Live.place)
GROW_STEPS = 10      # BRIDGE_GROW_STEPS: the solid part shows in this many steps (0: a step a layer)
GROW_PER_LAYER = .1  # BRIDGE_GROW_PER_LAYER: seconds a solid layer, when BRIDGE_GROW is auto
GROW_MAX = 6.0       # BRIDGE_GROW_MAX: at most this many seconds, when auto
GROW_FROM = 300      # BRIDGE_GROW_FROM: smaller changes go in at once, when auto
SETTLE = 15.0        # BRIDGE_SETTLE_SECONDS: longest wait for the last block to show in the world
FLUIDS = {"water", "lava", "seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column"}
# blocks that need something under or beside them: placed last
ATTACHED = ("lily_pad", "sugar_cane", "bamboo", "short_grass", "tall_grass", "fern", "large_fern",
            "pink_petals", "flower", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower",
            "lily_of_the_valley", "poppy", "dandelion", "lilac", "peony", "rose_bush", "sunflower",
            "azalea", "sapling", "torch", "lantern", "carpet", "rail", "button", "lever", "pressure_plate",
            "door", "sign", "banner", "vine", "ladder", "snow", "moss_carpet", "candle", "bed", "fence",
            "wall", "pane", "bars", "chain", "dripleaf", "berry", "mushroom", "hanging", "roots")


# Blocks the live connection breaks: one half of a door, bed or tall plant
# goes in as the block's default (the other half), which knocks out the half
# already there, and hanging pieces go in standing and fall. They go by RCON
# setblock instead, which sets the exact state, after everything they rest on.
TALL_PLANTS = ("tall_grass", "large_fern", "sunflower", "lilac", "rose_bush", "peony",
               "pitcher_plant", "tall_seagrass", "small_dripleaf")


def fragile(block: str) -> bool:
    name, _, states = block.removeprefix("minecraft:").partition("[")
    return ("half=lower" in states or "half=upper" in states or "part=" in states
            or "hanging=true" in states or name in TALL_PLANTS
            or name in ("pointed_dripstone", "big_dripleaf_stem", "cave_vines", "cave_vines_plant",
                        "weeping_vines", "weeping_vines_plant", "twisting_vines", "twisting_vines_plant"))


def hangs(block: str) -> bool:
    """Grows down from what holds it, so it goes in from the top down."""
    name, _, states = block.removeprefix("minecraft:").partition("[")
    return ("vertical_direction=down" in states or name.startswith(("cave_vines", "weeping_vines"))
            or "hanging=true" in states)


def fragile_commands(cells: dict) -> list[str]:
    """setblock commands for the fragile cells: standing ones from the bottom
    up (a lower half before its upper half), hanging ones from the top down."""
    pick = [(pos, b) for pos, b in cells.items() if fragile(b)]
    pick.sort(key=lambda pb: (hangs(pb[1]), -pb[0][1] if hangs(pb[1]) else pb[0][1], pb[1]))
    return [f"setblock {x} {y} {z} {b}" for (x, y, z), b in pick]


def _order(block: str) -> int:
    name = block.split("[")[0].removeprefix("minecraft:")
    if name in FLUIDS:
        return 2
    if name.endswith("_leaves"):
        return 0  # leaves are solid enough
    if any(k in name for k in ATTACHED):
        return 3
    return 1 if name in ("air", "cave_air") else 0


def is_plain(cmd: str) -> bool:
    """A fill or setblock with no mode: something the live connection can place."""
    p = cmd.split()
    return bool(p) and ((p[0] == "fill" and len(p) == 8) or (p[0] == "setblock" and len(p) == 5))


def plain_prefix(cmds: list[str]) -> int:
    """How many commands at the start are plain (the rest, such as a final
    `replace gravel` sweep, go by RCON after them)."""
    n = 0
    while n < len(cmds) and is_plain(cmds[n]):
        n += 1
    return n


def cells_of(cmds: list[str]) -> dict | None:
    """{(x, y, z): block} after the commands run in order, or None if any
    command has a mode, is not fill/setblock, or the batch is too large."""
    cells, total = {}, 0
    for cmd in cmds:
        p = cmd.split()
        if p and p[0] == "fill" and len(p) == 8:
            x1, y1, z1, x2, y2, z2 = map(int, p[1:7])
            n = (abs(x2 - x1) + 1) * (abs(y2 - y1) + 1) * (abs(z2 - z1) + 1)
            total += n
            if total > number("BRIDGE_LIVE_MAX_CELLS", MAX_CELLS, 0):
                return None
            for x in range(min(x1, x2), max(x1, x2) + 1):
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    for z in range(min(z1, z2), max(z1, z2) + 1):
                        cells[x, y, z] = p[7]
        elif p and p[0] == "setblock" and len(p) == 5:
            cells[tuple(map(int, p[1:4]))] = p[4]
            total += 1
        else:
            return None
    return cells


def steps(cells: dict) -> list[list[tuple[str, list]]]:
    """The cells as steps of (block, positions) calls, in the order a build
    should appear: air cleared from the top down (so loose blocks above have
    nothing to fall into), then solids layer by layer from the bottom up (the
    part worth watching), then fluids, then things that stand on others."""
    phases = {0: {}, 1: {}, 2: {}, 3: {}}
    for pos, block in cells.items():
        phases[_order(block)].setdefault(pos[1], {}).setdefault(block, []).append(pos)
    out = []
    for phase, top_down in ((1, True), (0, False), (2, False), (3, False)):
        for y in sorted(phases[phase], reverse=top_down):
            out.append(sorted(phases[phase][y].items()))
    return out


def grow_seconds(cells: dict, setting: str | None = None) -> float:
    """How long a build takes to rise: BRIDGE_GROW (seconds, or 0 for at
    once); by default (auto) BRIDGE_GROW_PER_LAYER seconds a solid layer, at
    most BRIDGE_GROW_MAX, and at once below BRIDGE_GROW_FROM cells."""
    setting = (setting if setting is not None else os.environ.get("BRIDGE_GROW", "auto")).strip() or "auto"
    if setting != "auto":
        try:
            return max(0.0, float(setting))
        except ValueError:
            return 0.0
    if len(cells) < number("BRIDGE_GROW_FROM", GROW_FROM, 0):
        return 0.0
    layers = {y for (_, y, _), b in cells.items() if _order(b) == 0}
    return min(number("BRIDGE_GROW_MAX", GROW_MAX, 0.0), number("BRIDGE_GROW_PER_LAYER", GROW_PER_LAYER, 0.0) * len(layers))


def grow_pauses(todo: list, grow: float, stages: int | None = None) -> dict[int, float]:
    """{index of a step: seconds to wait after it}. The solid layers are
    split into `stages` runs of about equal length (BRIDGE_GROW_STEPS; 0 is
    one a layer) and the wait comes after each run, so a build shows a tenth
    at a time by default instead of in many small waits."""
    solid = [i for i, step in enumerate(todo) if _order(step[0][0]) == 0]
    if not grow or not solid:
        return {}
    stages = number("BRIDGE_GROW_STEPS", GROW_STEPS, 0) if stages is None else stages
    stages = min(stages, len(solid)) if stages > 0 else len(solid)
    return {solid[(k + 1) * len(solid) // stages - 1]: grow / stages for k in range(stages)}


def groups(cells: dict) -> list[tuple[str, list]]:
    """(block, positions) in placing order."""
    by = {}
    for pos, block in cells.items():
        by.setdefault(block, []).append(pos)
    return sorted(by.items(), key=lambda kv: (_order(kv[0]), kv[0]))


def ground():
    """A function (x, z) -> y of the highest block there, or None without a
    live connection."""
    conn = Live.connect()
    return (lambda x, z: conn.mc.getHeight(x, z)) if conn else None


class Live:
    def __init__(self, mc, Block, Vec3):
        self.mc, self.Block, self.Vec3 = mc, Block, Vec3

    @classmethod
    def connect(cls):
        """A live connection, or None (not installed, switched off, or no answer)."""
        if os.environ.get("BRIDGE_LIVE", "1") == "0":
            return None
        if DEPS.is_dir() and str(DEPS) not in sys.path:
            sys.path.append(str(DEPS))
        try:
            from mcpq import Block, Minecraft, Vec3
            mc = Minecraft(os.environ.get("MCPQ_HOST", "127.0.0.1"), int(os.environ.get("MCPQ_PORT", "1789")))
            mc.getPluginVersion()  # fails fast if the plugin is not there
            return cls(mc, Block, Vec3)
        except Exception:  # noqa: BLE001  (any failure means: use RCON)
            return None

    def place(self, cells: dict, progress=None, grow: float = 0.0,
              stages: int | None = None) -> tuple[int, set[str]]:
        """Set the cells; return (calls made, distinct errors). With `grow`
        (seconds), the solid layers go in one after another over that long so
        the build is seen rising. Waits until the last block is really in the
        world (writes land on the next tick)."""
        problems, calls, last = set(), 0, None
        todo = steps(cells)
        pauses = grow_pauses(todo, grow, stages)
        for i, step in enumerate(todo, 1):
            for block, positions in step:
                try:
                    self.mc.setBlockList(self.Block(block), [self.Vec3(*p) for p in positions])
                    if _order(block) <= 1 or last is None:  # wait on something that stays put
                        last = (block, positions[-1])
                except Exception as e:  # noqa: BLE001
                    problems.add(f"{block}: {e}"[:200])
                calls += 1
            if pauses.get(i - 1):
                time.sleep(pauses[i - 1])
            if progress:
                progress(i, len(todo))
        if last:
            want = last[0].split("[")[0].removeprefix("minecraft:")
            end = time.time() + number("BRIDGE_SETTLE_SECONDS", SETTLE, 0.0)
            while time.time() < end and self.mc.getBlock(self.Vec3(*last[1])) != want:
                time.sleep(.01)
        return calls, problems
