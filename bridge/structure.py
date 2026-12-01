"""Save a box of the world as a vanilla structure file (.nbt) and place it back.

A structure file is the game's own way to copy blocks: no plugin or mod, and
what it leaves behind is ordinary blocks. Export reads the saved world
(`save-all flush` first), so it sees the same blocks a survey does.
Block entities (chest contents and so on) and entities are not saved.
"""

import gzip
import re
import struct

from .region import World

# The format below is the 1.21 one. The game upgrades older structure files
# on load, so stamping this version keeps the file readable by newer servers.
DATA_VERSION = 3953
BLOCK_STATE = re.compile(r"(?P<name>[a-z0-9_]+)(?:\[(?P<props>[a-z0-9_=,]+)\])?")

END, INT, STRING, LIST, COMPOUND = 0, 3, 8, 9, 10


def _string(text: str) -> bytes:
    data = text.encode("utf-8")
    return struct.pack(">H", len(data)) + data


def _named(tag: int, name: str, payload: bytes) -> bytes:
    return bytes([tag]) + _string(name) + payload


def _ints(values) -> bytes:
    return bytes([INT]) + struct.pack(">i", len(values)) + b"".join(
        struct.pack(">i", v) for v in values)


def _compound(*entries: bytes) -> bytes:
    return b"".join(entries) + bytes([END])


def _list_of_compounds(items: list[bytes]) -> bytes:
    return bytes([COMPOUND]) + struct.pack(">i", len(items)) + b"".join(items)


def _palette_entry(state: str) -> bytes:
    match = BLOCK_STATE.fullmatch(state)
    if not match:
        raise ValueError(f"Unexpected block state: {state}")
    entries = [_named(STRING, "Name", _string("minecraft:" + match["name"]))]
    if match["props"]:
        props = [_named(STRING, k, _string(v))
                 for k, v in (p.split("=") for p in match["props"].split(","))]
        entries.append(_named(COMPOUND, "Properties", _compound(*props)))
    return _compound(*entries)


def structure_bytes(size, palette: list[str], blocks: list[tuple[int, int, int, int]]) -> bytes:
    """Gzipped structure NBT. `blocks` holds (x, y, z, palette index)."""
    block_entries = [
        _compound(_named(LIST, "pos", _ints((x, y, z))), _named(INT, "state", struct.pack(">i", i)))
        for x, y, z, i in blocks
    ]
    root = _compound(
        _named(INT, "DataVersion", struct.pack(">i", DATA_VERSION)),
        _named(LIST, "size", _ints(size)),
        _named(LIST, "palette", _list_of_compounds([_palette_entry(s) for s in palette])),
        _named(LIST, "blocks", _list_of_compounds(block_entries)),
        _named(LIST, "entities", bytes([COMPOUND]) + struct.pack(">i", 0)),
    )
    return gzip.compress(_named(COMPOUND, "", root), 9, mtime=0)


def export_box(world: World, lo, hi) -> bytes:
    """Structure file for the inclusive box lo..hi (world x, y, z)."""
    (x1, y1, z1), (x2, y2, z2) = lo, hi
    if not (x1 <= x2 and y1 <= y2 and z1 <= z2):
        raise ValueError("Box corners must be given low first, then high")
    palette: dict[str, int] = {}
    blocks = []
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                state = world.block(x, y, z)
                index = palette.setdefault(state, len(palette))
                blocks.append((x - x1, y - y1, z - z1, index))
    size = (x2 - x1 + 1, y2 - y1 + 1, z2 - z1 + 1)
    return structure_bytes(size, list(palette), blocks)
