"""Read blocks straight from the world's region files (Anvil format).

RCON has no command that says which block is at a position, so surveys
read the save on disk instead. Flush it first (`save-all flush`).
"""

import gzip
import struct
import zlib
from pathlib import Path

AIR = {"air", "cave_air", "void_air"}


# NBT scalar tag id -> struct format.
SCALARS = {1: "b", 2: "h", 3: "i", 4: "q", 5: "f", 6: "d"}


def parse_nbt(data: bytes):
    """Decode an uncompressed NBT blob into plain Python values."""
    pos = 0

    def take(n: int) -> bytes:
        nonlocal pos
        chunk = data[pos:pos + n]
        pos += n
        return chunk

    def num(fmt: str):
        return struct.unpack(">" + fmt, take(struct.calcsize(fmt)))[0]

    def string() -> str:
        return take(num("H")).decode("utf-8", "replace")

    def payload(tag: int):
        if tag in SCALARS:
            return num(SCALARS[tag])
        if tag == 7:
            return take(num("i"))
        if tag == 8:
            return string()
        if tag == 9:
            kind, count = take(1)[0], num("i")
            return [payload(kind) for _ in range(count)]
        if tag == 10:
            out = {}
            while (kind := take(1)[0]) != 0:
                key = string()
                out[key] = payload(kind)
            return out
        if tag in (11, 12):
            count = num("i")
            fmt = "i" if tag == 11 else "q"
            return struct.unpack(f">{count}{fmt}", take(count * struct.calcsize(fmt)))
        raise ValueError(f"Unknown NBT tag {tag}")

    root = take(1)[0]
    string()
    return payload(root)


def section_blocks(palette: list[str], data) -> list[str]:
    """The 4096 block names of one 16x16x16 section, indexed y*256 + z*16 + x."""
    if not data:
        return [palette[0]] * 4096
    bits = max(4, (len(palette) - 1).bit_length())
    per_long, mask = 64 // bits, (1 << bits) - 1
    out = []
    for i in range(4096):
        value = data[i // per_long] & 0xFFFFFFFFFFFFFFFF
        out.append(palette[(value >> ((i % per_long) * bits)) & mask])
    return out


def block_name(entry) -> str:
    """Palette entry -> 'oak_log[axis=y]' (no namespace, sorted properties).
    Saves before 26 store {Name, Properties}. Newer ones store
    {id, properties}, or a bare string for a block with no properties,
    which NBT wraps as {"": string} when the list holds both kinds."""
    if isinstance(entry, dict) and "" in entry:
        entry = entry[""]
    if isinstance(entry, str):
        return entry.removeprefix("minecraft:")
    name = (entry.get("id") or entry["Name"]).removeprefix("minecraft:")
    props = entry.get("properties") or entry.get("Properties")
    if props:
        name += "[" + ",".join(f"{k}={v}" for k, v in sorted(props.items())) + "]"
    return name


class World:
    """Block reader over one dimension's `region/` folder."""

    def __init__(self, region_dir):
        self.dir = Path(region_dir)
        self._files: dict[Path, bytes | None] = {}
        self._chunks: dict[tuple[int, int], dict] = {}

    def _chunk(self, cx: int, cz: int) -> dict:
        """{section_y: [4096 names]} for a chunk; empty if it was never saved."""
        if (cx, cz) in self._chunks:
            return self._chunks[cx, cz]
        sections: dict[int, list[str]] = {}
        path = self.dir / f"r.{cx >> 5}.{cz >> 5}.mca"
        if path not in self._files:
            self._files[path] = path.read_bytes() if path.exists() else None
        raw = self._files[path]
        if raw:
            i = 4 * ((cx & 31) + (cz & 31) * 32)
            offset = int.from_bytes(raw[i:i + 3], "big") * 4096
            if offset:
                (length,) = struct.unpack(">i", raw[offset:offset + 4])
                kind, body = raw[offset + 4], raw[offset + 5:offset + 4 + length]
                if kind == 1:
                    body = gzip.decompress(body)
                elif kind == 2:
                    body = zlib.decompress(body)
                elif kind != 3:
                    raise ValueError(f"Chunk {cx},{cz} uses unsupported compression {kind}")
                for sec in parse_nbt(body).get("sections", []):
                    states = sec.get("block_states")
                    if states:
                        palette = [block_name(e) for e in states["palette"]]
                        sections[sec["Y"]] = section_blocks(palette, states.get("data"))
        self._chunks[cx, cz] = sections
        return sections

    def block(self, x: int, y: int, z: int) -> str:
        section = self._chunk(x >> 4, z >> 4).get(y >> 4)
        if section is None:
            return "air"
        return section[((y & 15) << 8) | ((z & 15) << 4) | (x & 15)]
