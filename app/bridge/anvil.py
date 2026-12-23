"""Write blocks straight into the world's region files (Anvil format).

The fast way to place a finished grid: no commands, no server in the loop.
The bridge opens each region file (`r.X.Z.mca`) the cells fall in, changes
the block states of the chunks they touch, and writes the file back whole,
through a temporary file and a rename. Only while the server is stopped:
the server keeps region files open and its own map of where each chunk
sits, so a file written under it would be lost or broken (`guard`).

For each chunk it changes, the writer
- sets the cells in the 16x16x16 sections' palettes and bit-packed
  `block_states`, creating a section (air, the biome of the section below)
  or a whole chunk ("minecraft:full", the DataVersion of the world's other
  chunks) that does not exist yet; biomes are not touched;
- drops the heightmaps, so the server works them out again on load;
- marks the chunk unlit (`isLightOn` 0, Paper's `starlight.light_version`
  and every section's stored light removed), and its existing neighbours
  too, so the server relights them on load;
- removes the block entities of replaced cells, and gives a block that
  needs one (a chest, a sign, a bed) an empty one;
- leaves entities (their own files) and everything else alone.

Block strings are the grids' (`oak_log[axis=x]`); the world's rules are
applied as `put` applies them (`geometry.world_block`: leaves persistent).
A state names only the properties it sets; the game fills in the rest
with the block's defaults when it loads the chunk, as it does for a
command. With `BRIDGE_BLOCKS_REPORT` set to the game's own `blocks.json`
(from its data generator), every block and property is checked first, so a
typo is refused instead of being dropped by the game on load.
"""

import fcntl
import json
import os
import struct
import time
import zlib
from pathlib import Path

from .geometry import world_block
from .region import block_name

SECTOR = 4096
MIN_SECTION, MAX_SECTION = -4, 19  # the overworld: y -64 .. 319
BLOCK_ENTITY_EXEMPT = ("piston_head",)

# NBT tag ids
END, BYTE, SHORT, INT, LONG, FLOAT, DOUBLE, BYTES, STRING, LIST, COMPOUND, INTS, LONGS = range(13)
SCALAR = {BYTE: ">b", SHORT: ">h", INT: ">i", LONG: ">q", FLOAT: ">f", DOUBLE: ">d"}
ARRAY = {BYTES: 1, INTS: 4, LONGS: 8}


class AnvilError(Exception):
    pass


# -- NBT, keeping every tag's type so a chunk is written back as it was read ----
#
# A value is (tag, payload). A compound's payload is {name: (tag, payload)};
# a list's is (element tag, [payloads]); byte, int and long arrays stay raw
# big-endian bytes; strings keep any byte the game wrote (surrogateescape).

def read_nbt(data: bytes) -> tuple[str, tuple]:
    pos = 0
    unpack = struct.unpack_from

    def string() -> str:
        nonlocal pos
        (n,) = unpack(">H", data, pos)
        pos += 2 + n
        return data[pos - n:pos].decode("utf-8", "surrogateescape")

    def payload(tag: int):
        nonlocal pos
        if tag in SCALAR:
            fmt = SCALAR[tag]
            (v,) = unpack(fmt, data, pos)
            pos += struct.calcsize(fmt)
            return v
        if tag == STRING:
            return string()
        if tag in ARRAY:
            (n,) = unpack(">i", data, pos)
            pos += 4 + n * ARRAY[tag]
            return bytes(data[pos - n * ARRAY[tag]:pos])
        if tag == LIST:
            kind = data[pos]
            (n,) = unpack(">i", data, pos + 1)
            pos += 5
            return kind, [payload(kind) for _ in range(n)]
        if tag == COMPOUND:
            out = {}
            while (kind := data[pos]) != END:
                pos += 1
                key = string()
                out[key] = (kind, payload(kind))
            pos += 1
            return out
        raise AnvilError(f"unknown NBT tag {tag}")

    root = data[0]
    pos = 1
    name = string()
    return name, (root, payload(root))


def write_nbt(name: str, value: tuple) -> bytes:
    out = bytearray()
    pack = struct.pack

    def string(s: str) -> None:
        raw = s.encode("utf-8", "surrogateescape")
        out.extend(pack(">H", len(raw)))
        out.extend(raw)

    def payload(tag: int, v) -> None:
        if tag in SCALAR:
            out.extend(pack(SCALAR[tag], v))
        elif tag == STRING:
            string(v)
        elif tag in ARRAY:
            out.extend(pack(">i", len(v) // ARRAY[tag]))
            out.extend(v)
        elif tag == LIST:
            kind, items = v
            out.append(kind)
            out.extend(pack(">i", len(items)))
            for item in items:
                payload(kind, item)
        elif tag == COMPOUND:
            for key, (kind, item) in v.items():
                out.append(kind)
                string(key)
                payload(kind, item)
            out.append(END)
        else:
            raise AnvilError(f"unknown NBT tag {tag}")

    tag, v = value
    out.append(tag)
    string(name)
    payload(tag, v)
    return bytes(out)


def plain(value: tuple):
    """A typed value as plain Python (for block_name and checks)."""
    tag, v = value
    if tag == COMPOUND:
        return {k: plain(item) for k, item in v.items()}
    if tag == LIST:
        kind, items = v
        return [plain((kind, item)) for item in items]
    return v


# -- block states ------------------------------------------------------------

def parse_block(block: str) -> tuple[str, dict]:
    name, _, states = block.removeprefix("minecraft:").partition("[")
    pairs = (kv.partition("=") for kv in states.rstrip("]").split(",") if kv)
    return name, {k.strip(): v.strip() for k, _, v in pairs}


def canonical(block: str) -> str:
    """'oak_log[axis=x]' as region.block_name gives it: no namespace, sorted states."""
    name, props = parse_block(block)
    return name + ("[" + ",".join(f"{k}={props[k]}" for k in sorted(props)) + "]" if props else "")


def palette_entry(key: str):
    """A palette entry as the game writes one now: a bare id for a block
    with no states, else {id, properties}."""
    name, props = parse_block(key)
    ident = "minecraft:" + name
    if not props:
        return STRING, ident
    return COMPOUND, {"id": (STRING, ident),
                      "properties": (COMPOUND, {k: (STRING, v) for k, v in props.items()})}


def palette_list(entries: list[tuple]) -> tuple:
    """A list of strings when every entry is one; else compounds, a bare
    string wrapped as {"": id} as the game does in a mixed list."""
    if all(tag == STRING for tag, _ in entries):
        return LIST, (STRING, [v for _, v in entries])
    return LIST, (COMPOUND, [v if tag == COMPOUND else {"": (STRING, v)} for tag, v in entries])


def block_entity_id(name: str) -> str | None:
    """The block entity a block needs, or None."""
    if name in BLOCK_ENTITY_EXEMPT:
        return None
    if name.endswith("hanging_sign"):
        return "hanging_sign"
    for suffix, kind in (("_sign", "sign"), ("_banner", "banner"), ("shulker_box", "shulker_box"),
                         ("_skull", "skull"), ("_head", "skull"), ("_shelf", "shelf"),
                         ("copper_golem_statue", "copper_golem_statue")):
        if name.endswith(suffix):
            return kind
    return {"chest": "chest", "trapped_chest": "trapped_chest", "ender_chest": "ender_chest", "barrel": "barrel",
            "furnace": "furnace", "blast_furnace": "blast_furnace", "smoker": "smoker", "lectern": "lectern",
            "bell": "bell", "brewing_stand": "brewing_stand", "enchanting_table": "enchanting_table",
            "hopper": "hopper", "dispenser": "dispenser", "dropper": "dropper", "jukebox": "jukebox",
            "beacon": "beacon", "conduit": "conduit", "spawner": "mob_spawner", "decorated_pot": "decorated_pot",
            "chiseled_bookshelf": "chiseled_bookshelf", "crafter": "crafter", "trial_spawner": "trial_spawner",
            "vault": "vault", "sculk_sensor": "sculk_sensor", "calibrated_sculk_sensor": "calibrated_sculk_sensor",
            "sculk_catalyst": "sculk_catalyst", "sculk_shrieker": "sculk_shrieker", "comparator": "comparator",
            "daylight_detector": "daylight_detector", "creaking_heart": "creaking_heart",
            "suspicious_sand": "brushable_block", "suspicious_gravel": "brushable_block",
            "end_gateway": "end_gateway", "end_portal": "end_portal", "moving_piston": "piston",
            "campfire": "campfire", "soul_campfire": "campfire", "beehive": "beehive", "bee_nest": "beehive",
            "potent_sulfur": "potent_sulfur", "structure_block": "structure_block", "jigsaw": "jigsaw",
            "test_block": "test_block", "test_instance_block": "test_instance_block"}.get(name)


_REPORT: dict | None = None


def known_blocks() -> dict | None:
    """{block: {property: [values]}} from the game's blocks.json, if BRIDGE_BLOCKS_REPORT names one."""
    global _REPORT
    path = os.environ.get("BRIDGE_BLOCKS_REPORT", "").strip()
    if not path:
        return None
    if _REPORT is None:
        report = json.loads(Path(path).read_text())
        _REPORT = {k.removeprefix("minecraft:"): v.get("properties", {}) for k, v in report.items()}
    return _REPORT


def check_block(block: str) -> str:
    """The block held to the world's rules and in canonical form; AnvilError
    if the world does not allow it, or the game's report does not know it."""
    try:
        block = world_block(block)
    except ValueError as e:
        raise AnvilError(str(e)) from e
    name, props = parse_block(block)
    if not name or not all(c.isalnum() or c == "_" for c in name):
        raise AnvilError(f"not a block id: {block!r}")
    known = known_blocks()
    if known is not None:
        if name not in known:
            raise AnvilError(f"the game has no block {name!r}")
        for k, v in props.items():
            if v not in known[name].get(k, ()):
                raise AnvilError(f"{name} has no state {k}={v}")
    return canonical(block)


# -- bit-packed block states --------------------------------------------------

def bits_for(size: int) -> int:
    """Bits per entry the game uses for a block palette of this size (none for one)."""
    return max(4, (size - 1).bit_length()) if size > 1 else 0


def unpack_states(raw: bytes | None, size: int) -> list[int]:
    if not raw or size <= 1:
        return [0] * 4096
    bits = bits_for(size)
    per, mask = 64 // bits, (1 << bits) - 1
    longs = struct.unpack(f">{len(raw) // 8}Q", raw)
    shifts = range(0, per * bits, bits)
    out = [(v >> s) & mask for v in longs for s in shifts]
    return out[:4096]


def pack_states(indices: list[int], size: int) -> bytes | None:
    bits = bits_for(size)
    if not bits:
        return None
    per = 64 // bits
    shifts = range(0, per * bits, bits)
    longs = [sum(p << s for p, s in zip(indices[i:i + per], shifts)) for i in range(0, 4096, per)]
    return struct.pack(f">{len(longs)}Q", *longs)


# -- the region file -----------------------------------------------------------

class Region:
    """One region file in memory: each chunk's stored bytes (compression type
    and payload, as on disk) and timestamp, so chunks not touched are copied as they are."""

    def __init__(self, path: Path):
        self.path = path
        self.chunks: dict[int, tuple[int, bytes]] = {}
        self.times: dict[int, int] = {}
        if not path.exists() or path.stat().st_size < 2 * SECTOR:
            return
        raw = path.read_bytes()
        for i in range(1024):
            loc = int.from_bytes(raw[4 * i:4 * i + 3], "big")
            count = raw[4 * i + 3]
            if not loc or not count:
                continue
            start = loc * SECTOR
            if start + 5 > len(raw):
                continue
            (length,) = struct.unpack(">i", raw[start:start + 4])
            kind = raw[start + 4]
            self.chunks[i] = (kind, raw[start + 5:start + 4 + length])
            self.times[i] = struct.unpack(">i", raw[SECTOR + 4 * i:SECTOR + 4 * i + 4])[0]

    def external(self, i: int) -> Path:
        x, z = self.base()
        return self.path.with_name(f"c.{x + (i & 31)}.{z + (i >> 5)}.mcc")

    def base(self) -> tuple[int, int]:
        _, rx, rz, _ = self.path.name.split(".")
        return int(rx) * 32, int(rz) * 32

    def chunk(self, i: int) -> tuple[str, tuple] | None:
        """The chunk's NBT, or None if it was never saved."""
        if i not in self.chunks:
            return None
        kind, body = self.chunks[i]
        if kind & 128:  # stored in its own file beside the region
            body = self.external(i).read_bytes()
            kind &= 127
        if kind == 1:
            import gzip
            body = gzip.decompress(body)
        elif kind == 2:
            body = zlib.decompress(body)
        elif kind != 3:
            raise AnvilError(f"{self.path.name}: chunk {i} uses compression {kind}, which the bridge does not read")
        return read_nbt(body)

    def put(self, i: int, chunk: tuple[str, tuple], when: int) -> None:
        body = zlib.compress(write_nbt(*chunk), 6)
        self.chunks[i] = (2, body)
        self.times[i] = when

    def save(self) -> None:
        """Write the whole file through a temporary one and a rename."""
        header, stamps, data = bytearray(SECTOR), bytearray(SECTOR), bytearray()
        sector = 2
        externals = []
        for i in sorted(self.chunks):
            kind, body = self.chunks[i]
            if not kind & 128 and len(body) + 5 > 255 * SECTOR:  # too big for the file: its own .mcc
                externals.append((self.external(i), body))
                kind, body = kind | 128, b""
                self.chunks[i] = (kind, body)
            blob = struct.pack(">iB", len(body) + 1, kind) + body
            blob += b"\0" * (-len(blob) % SECTOR)
            n = len(blob) // SECTOR
            header[4 * i:4 * i + 4] = sector.to_bytes(3, "big") + bytes([n])
            stamps[4 * i:4 * i + 4] = struct.pack(">i", self.times.get(i, 0))
            data += blob
            sector += n
        for path, body in externals:
            _atomic(path, body)
        _atomic(self.path, bytes(header) + bytes(stamps) + bytes(data))
        for i, (kind, _) in self.chunks.items():  # a chunk that now fits in the file needs no .mcc
            if not kind & 128 and self.external(i).exists():
                self.external(i).unlink()


def _atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(path.name + ".bridge-tmp")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


# -- the chunk -----------------------------------------------------------------

def _section_list(root: dict) -> list[dict]:
    if "sections" not in root:
        root["sections"] = (LIST, (COMPOUND, []))
    kind, items = root["sections"][1]
    if kind != COMPOUND:
        root["sections"] = (LIST, (COMPOUND, []))
        items = root["sections"][1][1]
    return items


def _unlight(root: dict) -> None:
    """The chunk is relit by the server when it loads (vanilla and Paper)."""
    root["isLightOn"] = (BYTE, 0)
    root.pop("starlight.light_version", None)
    for sec in _section_list(root):
        for key in ("BlockLight", "SkyLight", "starlight.blocklight_state", "starlight.skylight_state"):
            sec.pop(key, None)


def new_chunk(cx: int, cz: int, data_version: int, biome: tuple | None) -> tuple[str, tuple]:
    """An empty generated chunk: every section air, the biome given (or plains)."""
    biome = biome or (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:plains"]))})
    sections = [{"Y": (BYTE, y), "block_states": (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:air"]))}),
                 "biomes": biome} for y in range(MIN_SECTION, MAX_SECTION + 1)]
    root = {"DataVersion": (INT, data_version), "xPos": (INT, cx), "yPos": (INT, MIN_SECTION), "zPos": (INT, cz),
            "Status": (STRING, "minecraft:full"), "LastUpdate": (LONG, 0), "InhabitedTime": (LONG, 0),
            "isLightOn": (BYTE, 0), "sections": (LIST, (COMPOUND, sections)),
            "block_entities": (LIST, (COMPOUND, [])), "Heightmaps": (COMPOUND, {}),
            "fluid_ticks": (LIST, (COMPOUND, [])), "block_ticks": (LIST, (COMPOUND, [])),
            "PostProcessing": (LIST, (LIST, [(END, []) for _ in range(MAX_SECTION - MIN_SECTION + 1)])),
            "structures": (COMPOUND, {"References": (COMPOUND, {}), "starts": (COMPOUND, {})})}
    return "", (COMPOUND, root)


def write_section(sec: dict, cells: dict[int, str], before: dict | None, base) -> None:
    """Set cells {index y*256+z*16+x: canonical block} in one section; with
    `before`, record what each held as {(x, y, z): block} (base: the section's corner)."""
    states = sec.get("block_states")
    if states is None:
        states = sec["block_states"] = (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:air"]))})
    st = states[1]
    kind, items = st["palette"][1]
    entries = [(STRING, v[""][1]) if kind == COMPOUND and len(v) == 1 and "" in v else (kind, v) for v in items]
    keys = [block_name(plain(e)) for e in entries]
    indices = unpack_states(st["data"][1] if "data" in st else None, len(entries))
    lookup: dict[str, int] = {}
    for n, k in enumerate(keys):
        lookup.setdefault(k, n)
    bx, by, bz = base
    for i, block in cells.items():
        if before is not None:
            before[bx + (i & 15), by + (i >> 8), bz + ((i >> 4) & 15)] = keys[indices[i]]
        n = lookup.get(block)
        if n is None:
            n = lookup[block] = len(entries)
            entries.append(palette_entry(block))
            keys.append(block)
        indices[i] = n
    used = sorted(set(indices))  # only what the section still holds, in the order it had
    remap = {old: new for new, old in enumerate(used)}
    entries = [entries[n] for n in used]
    indices = [remap[n] for n in indices]
    st["palette"] = palette_list(entries)
    packed = pack_states(indices, len(entries))
    if packed is None:
        st.pop("data", None)
    else:
        st["data"] = (LONGS, packed)


def write_chunk(root: dict, cells: dict[tuple[int, int, int], str], before: dict | None) -> None:
    """Set world cells {(x, y, z): canonical block} that lie in this chunk."""
    cx, cz = root["xPos"][1], root["zPos"][1]
    sections = _section_list(root)
    by_y = {s["Y"][1]: s for s in sections}
    grouped: dict[int, dict[int, str]] = {}
    for (x, y, z), block in cells.items():
        grouped.setdefault(y >> 4, {})[((y & 15) << 8) | ((z & 15) << 4) | (x & 15)] = block
    for sy, sec_cells in grouped.items():
        if not MIN_SECTION <= sy <= MAX_SECTION:
            raise AnvilError(f"y {sy * 16}..{sy * 16 + 15} is outside the world (y -64 to 319)")
        sec = by_y.get(sy)
        if sec is None:  # a section never saved: air, with the biome of the nearest one below
            near = [s for y, s in sorted(by_y.items()) if y < sy and "biomes" in s] or \
                   [s for y, s in sorted(by_y.items()) if "biomes" in s]
            sec = {"Y": (BYTE, sy), "block_states": (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:air"]))})}
            if near:
                sec["biomes"] = near[-1]["biomes"] if near[-1]["Y"][1] < sy else near[0]["biomes"]
            else:
                sec["biomes"] = (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:plains"]))})
            sections.append(sec)
            by_y[sy] = sec
        write_section(sec, sec_cells, before, (cx * 16, sy * 16, cz * 16))
    sections.sort(key=lambda s: s["Y"][1])
    # block entities: none left for a replaced cell; an empty one for a block that needs one
    kind, items = root.get("block_entities", (LIST, (COMPOUND, [])))[1]
    kept = [be for be in items if (be.get("x", (INT, None))[1], be.get("y", (INT, None))[1],
                                   be.get("z", (INT, None))[1]) not in cells]
    needs = {b: block_entity_id(parse_block(b)[0]) for b in set(cells.values())}
    for (x, y, z), block in cells.items():
        if kind_id := needs[block]:
            kept.append({"id": (STRING, "minecraft:" + kind_id), "x": (INT, x), "y": (INT, y), "z": (INT, z),
                         "keepPacked": (BYTE, 0)})
    root["block_entities"] = (LIST, (COMPOUND, kept))
    if root.get("Status", (STRING, ""))[1] != "minecraft:full":
        root["Status"] = (STRING, "minecraft:full")  # never generated over: what is written is the chunk
    root["Heightmaps"] = (COMPOUND, {})  # the server works them out again
    _unlight(root)


# -- refusing to write under a running server ---------------------------------

class ServerRunning(AnvilError):
    pass


def level_dir(region_dir: Path) -> Path:
    """The world folder above a region folder (26.x: <world>/dimensions/minecraft/overworld/region)."""
    region_dir = Path(region_dir).resolve()
    for parent in region_dir.parents:
        if (parent / "level.dat").exists():
            return parent
    return region_dir.parent


def lock_held(world: Path) -> bool:
    """Whether another process holds the world's session.lock (a server running it on this machine)."""
    lock = world / "session.lock"
    if not lock.exists():
        return False
    try:
        with open(lock, "rb+") as fh:
            try:
                fcntl.lockf(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.lockf(fh, fcntl.LOCK_UN)
    except OSError:
        return False
    return False


def server_answers() -> bool:
    """Whether the bridge's server answers over RCON now (as `bridge play` checks)."""
    import socket
    try:  # a real connection, never the offline stand-in: is anything listening?
        socket.create_connection((os.environ.get("RCON_HOST", "127.0.0.1"),
                                  int(os.environ.get("RCON_PORT", "25575"))), timeout=3).close()
        return True
    except OSError:
        return False


def is_live(region_dir: Path) -> bool:
    """Whether the folder is inside the server's own folder (app/server), where the running server reads."""
    from .common import APP
    server = (APP / "server").resolve()
    here = Path(region_dir).resolve()
    return here == server or server in here.parents


def guard(region_dir, server_stopped: bool = False, answers=None, live=None) -> None:
    """Refuse to write where a running server could have the files open.
    A copy of a world (anywhere but app/server) only needs its session.lock
    free. The live world also needs --server-stopped, said by the person who
    stopped it, and no answer over RCON."""
    region_dir = Path(region_dir)
    answers, live = answers or server_answers, live or is_live
    if lock_held(level_dir(region_dir)):
        raise ServerRunning("A server has this world open (its session.lock is held). Stop it first.")
    if live(region_dir):
        if not server_stopped:
            raise ServerRunning("This is the server's own world: stop the server "
                                "(docker compose --project-directory app stop) and pass --server-stopped.")
        if answers():
            raise ServerRunning("The server is still running (it answers over RCON): it may have these "
                                "region files open. Stop it first.")


# -- the writer ----------------------------------------------------------------

class Writer:
    """Writes cells into one dimension's region folder.

        w = Writer(region_dir)
        before = w.write({(x, y, z): "stone", ...})   # what the cells held, for undo
        w.save()                                       # every changed region file, atomically
    """

    def __init__(self, region_dir, relight_neighbours: bool = True):
        self.dir = Path(region_dir)
        self.regions: dict[tuple[int, int], Region] = {}
        self.changed: dict[tuple[int, int], tuple[str, tuple]] = {}  # chunk -> NBT, until saved
        self.relight_neighbours = relight_neighbours
        self.created = 0  # chunks made new
        self.promoted = 0  # chunks only partly generated, now marked full
        self.written: set[tuple[int, int]] = set()
        self.status: dict[tuple[int, int], str | None] = {}  # neighbours' generation status, None: never generated
        self._version: int | None = None

    def region(self, rx: int, rz: int) -> Region:
        if (rx, rz) not in self.regions:
            self.regions[rx, rz] = Region(self.dir / f"r.{rx}.{rz}.mca")
        return self.regions[rx, rz]

    def load(self, cx: int, cz: int):
        if (cx, cz) in self.changed:
            return self.changed[cx, cz]
        return self.region(cx >> 5, cz >> 5).chunk((cx & 31) + (cz & 31) * 32)

    def data_version(self, near: tuple[int, int]) -> int:
        """The DataVersion of the world's own chunks: the nearest saved one
        in the same region, else any region's, else level.dat's."""
        if self._version is not None:
            return self._version
        cx, cz = near
        reg = self.region(cx >> 5, cz >> 5)
        order = sorted(reg.chunks, key=lambda i: abs((i & 31) - (cx & 31)) + abs((i >> 5) - (cz & 31)))
        for i in order[:8]:
            chunk = reg.chunk(i)
            if chunk and "DataVersion" in chunk[1][1]:
                self._version = chunk[1][1]["DataVersion"][1]
                return self._version
        for path in sorted(self.dir.glob("r.*.mca")):
            _, rx, rz, _ = path.name.split(".")
            reg = self.region(int(rx), int(rz))
            for i in list(reg.chunks)[:4]:
                chunk = reg.chunk(i)
                if chunk and "DataVersion" in chunk[1][1]:
                    self._version = chunk[1][1]["DataVersion"][1]
                    return self._version
        level = level_dir(self.dir) / "level.dat"
        if level.exists():
            import gzip
            _, (_, root) = read_nbt(gzip.decompress(level.read_bytes()))
            data = root.get("Data", (COMPOUND, {}))[1]
            if "DataVersion" in data:
                self._version = data["DataVersion"][1]
                return self._version
        raise AnvilError("No chunk or level.dat says which game version this world is: "
                         "cannot make a new chunk for it")

    def _neighbour_biome(self, cx: int, cz: int):
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            chunk = self.load(cx + dx, cz + dz)
            if chunk:
                for sec in chunk[1][1].get("sections", (LIST, (COMPOUND, [])))[1][1]:
                    if "biomes" in sec and sec["Y"][1] == 4:  # y 64..79, the surface
                        return sec["biomes"]
        return None

    def write(self, cells: dict, keep_before: bool = True, rules: bool = True) -> dict | None:
        """Set world cells {(x, y, z): block}. Returns what each held before
        (region.block_name form), or None without `keep_before`. Without
        `rules` (an undo), blocks go in exactly as given."""
        checked: dict[str, str] = {}
        by_chunk: dict[tuple[int, int], dict] = {}
        for (x, y, z), block in cells.items():
            if block not in checked:
                checked[block] = check_block(block) if rules else canonical(block)
            by_chunk.setdefault((x >> 4, z >> 4), {})[x, y, z] = checked[block]
        from . import reserved
        reserved.check_chunks(by_chunk, self.dir)  # a world's circuit reservation: refused whole, nothing clipped
        before: dict | None = {} if keep_before else None
        for (cx, cz), chunk_cells in by_chunk.items():
            chunk = self.load(cx, cz)
            if chunk is None:
                chunk = new_chunk(cx, cz, self.data_version((cx, cz)), self._neighbour_biome(cx, cz))
                self.created += 1
            elif chunk[1][1].get("Status", (STRING, ""))[1] != "minecraft:full" and (cx, cz) not in self.written:
                self.promoted += 1
            write_chunk(chunk[1][1], chunk_cells, before)
            self.changed[cx, cz] = chunk
            self.written.add((cx, cz))
        for cx, cz in list(by_chunk):
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    key = (cx + dx, cz + dz)
                    if key in self.written or key in self.status:
                        continue
                    chunk = self.load(*key)
                    full = chunk is not None and chunk[1][1].get("Status", (STRING, ""))[1] == "minecraft:full"
                    self.status[key] = chunk and chunk[1][1].get("Status", (STRING, ""))[1]
                    if full and self.relight_neighbours and key not in self.changed:
                        _unlight(chunk[1][1])
                        self.changed[key] = chunk
        return before

    def edges(self) -> int:
        """Written chunks beside land never fully generated. When the server
        generates that land, its ores, trees and lakes can reach a chunk or so
        into them (as at the edge of any generated world): compare again once
        the server has loaded them."""
        return sum(any((cx + dx, cz + dz) not in self.written
                       and self.status.get((cx + dx, cz + dz)) != "minecraft:full"
                       for dx in (-1, 0, 1) for dz in (-1, 0, 1)) for cx, cz in self.written)

    def save(self) -> int:
        """Write every changed region file. Returns how many chunks were written."""
        now = int(time.time())
        touched = set()
        for (cx, cz), chunk in self.changed.items():
            self.region(cx >> 5, cz >> 5).put((cx & 31) + (cz & 31) * 32, chunk, now)
            touched.add((cx >> 5, cz >> 5))
        self.dir.mkdir(parents=True, exist_ok=True)
        for key in sorted(touched):
            self.regions[key].save()
        n = len(self.changed)
        self.changed.clear()
        return n


def write_cells(region_dir, cells: dict, keep_before: bool = True) -> tuple[dict | None, dict]:
    """Write cells and save; (what they held before, figures)."""
    began = time.time()
    w = Writer(region_dir)
    before = w.write(cells, keep_before)
    chunks = w.save()
    return before, {"chunks": chunks, "created": w.created, "promoted": w.promoted, "edges": w.edges(),
                    "regions": len({(cx >> 5, cz >> 5) for cx, cz in
                                                                          {(x >> 4, z >> 4) for x, _, z in cells}}),
                    "seconds": round(time.time() - began, 3)}
