"""Leftover status beacons: find them in a box of the saved world and clear them.

A request's beacon (status.py) is a 3x3 iron base, a beacon on it and stained glass
on top. It is taken down when the request ends, but a run that was killed, or a
builder that never closed its bar, can leave one standing. A finished build must
leave none (WORLD_CONFIG.md), so `bridge beacons X1 Z1 X2 Z2` lists what is in a
box and `--clear` removes it: the beacon, the glass over it and the iron under it,
each only if it is still that block. Beacons of requests still open are left alone.
"""
import gzip
import struct
import zlib
from pathlib import Path

from .region import block_name, parse_nbt, section_blocks

GLASS = ("yellow_stained_glass", "green_stained_glass", "red_stained_glass")


def find(region_dir, x1: int, z1: int, x2: int, z2: int, name: str = "beacon") -> list[tuple[int, int, int]]:
    """Every cell holding `name` in the x/z box, all heights. Chunks are skipped unless
    the name appears in their bytes, so a big area reads in seconds."""
    x1, x2 = sorted((x1, x2))
    z1, z2 = sorted((z1, z2))
    folder, key, hits = Path(region_dir), name.encode(), []
    for rx in range(x1 >> 9, (x2 >> 9) + 1):
        for rz in range(z1 >> 9, (z2 >> 9) + 1):
            path = folder / f"r.{rx}.{rz}.mca"
            if not path.exists():
                continue
            raw = path.read_bytes()
            for i in range(1024):
                cx, cz = rx * 32 + (i & 31), rz * 32 + (i >> 5)
                if cx * 16 + 15 < x1 or cx * 16 > x2 or cz * 16 + 15 < z1 or cz * 16 > z2:
                    continue
                offset = int.from_bytes(raw[4 * i:4 * i + 3], "big") * 4096
                if not offset:
                    continue
                (length,) = struct.unpack(">i", raw[offset:offset + 4])
                kind, body = raw[offset + 4], raw[offset + 5:offset + 4 + length]
                body = zlib.decompress(body) if kind == 2 else gzip.decompress(body) if kind == 1 else body
                if key not in body:
                    continue
                for sec in parse_nbt(body).get("sections", []):
                    states = sec.get("block_states")
                    if not states:
                        continue
                    palette = [block_name(e) for e in states["palette"]]
                    if name not in {p.split("[")[0] for p in palette}:
                        continue
                    for k, b in enumerate(section_blocks(palette, states.get("data"))):
                        if b.split("[")[0] == name:
                            x, y, z = cx * 16 + (k & 15), sec["Y"] * 16 + (k >> 8), cz * 16 + ((k >> 4) & 15)
                            if x1 <= x <= x2 and z1 <= z <= z2:
                                hits.append((x, y, z))
    return sorted(hits)


def clearing(beacon: tuple[int, int, int]) -> list[str]:
    """The commands that take one beacon down: only cells that still hold its blocks."""
    x, y, z = beacon
    out = [f"fill {x} {y} {z} {x} {y} {z} air replace beacon"]
    out += [f"fill {x} {y + 1} {z} {x} {y + 1} {z} air replace {g}" for g in GLASS]
    out.append(f"fill {x - 1} {y - 1} {z - 1} {x + 1} {y - 1} {z + 1} air replace iron_block")
    return out


def cmd_beacons(rcon, args) -> None:
    from . import worlds
    from .atlas import loaded
    from .status import standing_markers
    rcon.command("save-all flush")
    found = find(worlds.region_dir(), args.x1, args.z1, args.x2, args.z2)
    live = standing_markers()
    left = [b for b in found if b not in live]
    print(f"{len(found)} beacon(s) in x {args.x1}..{args.x2}, z {args.z1}..{args.z2}; "
          f"{len(found) - len(left)} belong to open requests")
    if not args.clear:
        for b in left[:40]:
            print(*b)
        if len(left) > 40:
            print(f"... and {len(left) - 40} more; --clear removes them")
        return
    cleared = 0
    by_chunk: dict[tuple[int, int], list] = {}
    for b in left:
        by_chunk.setdefault((b[0] >> 4, b[2] >> 4), []).append(b)
    for (cx, cz), group in by_chunk.items():
        x0, z0 = cx * 16 - 1, cz * 16 - 1  # the iron base may reach one block into the next chunk
        if not loaded(rcon, x0, z0, x0 + 17, z0 + 17):
            print(f"chunk {cx},{cz} would not load; skipped {len(group)}")
            rcon.command(f"forceload remove {x0} {z0} {x0 + 17} {z0 + 17}")
            continue
        for b in group:
            replies = [rcon.command(c) for c in clearing(b)]
            cleared += replies[0].startswith("Successfully")
        rcon.command(f"forceload remove {x0} {z0} {x0 + 17} {z0 + 17}")
    print(f"Cleared {cleared} of {len(left)} leftover beacon(s)")
