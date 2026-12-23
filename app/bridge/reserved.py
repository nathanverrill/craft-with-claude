"""The circuit reservation in a world: columns nothing may be built in.

A world can have a reservation mask, `builds/.worlds/<world>/reservation.json` and `.u8`, written by
the circuit's platform adapter (mvp/playback/minecraft_reservation.py) from the geographic
reservation (mvp/place/reservation.py). One byte per column of a box of the world: 0 free, 1 and up
a reserved class (circuit, pit lane, garages, other vehicle areas), 255 the protected perimeter
around them. A reserved column is reserved over the world's whole height.

The mask is the rule. The coloured blocks and glass in the world only show it: taking them away
changes nothing here, and nothing here reads them.

Every way the bridge writes blocks asks here first: the region-file writer (`anvil.Writer.write`),
the command sender (`placing.send`: build, spec, put, run, undo), a raw `cmd`, and `place`. A write
that touches a reserved column is refused whole, with a report of what met what. Nothing is clipped
to fit, and nothing is moved: the structure is redesigned, moved or listed as a conflict by whoever
plans it. Structures that rightly cross the circuit overhead or below (tunnels, bridges, gantries)
wait for a later pass with its own clearance rules; until then they are refused like the rest.

    python3 -m bridge reserved                    # the active world's reservation, if it has one
    python3 -m bridge reserved X1 Z1 X2 Z2        # would a box of columns touch it?
"""

import json
import os
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from . import worlds
from .common import APP

PERIMETER = 255
_cache: dict[str, "Mask | None"] = {}
_marking = False


class Reserved(SystemExit):
    """A write reaches into the reservation. Carries the report as `.report`."""

    def __init__(self, message: str, report: dict):
        super().__init__(message)
        self.report = report


class Mask:
    def __init__(self, head: dict, data: bytes):
        self.head = head
        self.world = head["world"]
        self.x0, self.z0, self.cols, self.rows = head["x0"], head["z0"], head["cols"], head["rows"]
        if len(data) != self.cols * self.rows:
            raise SystemExit(f"The reservation mask of {self.world} is {len(data)} bytes, not {self.cols} x {self.rows}")
        self.data = data
        self.names = {int(k): v for k, v in head["values"].items()}
        if "chunks" in head:
            self.chunks = {tuple(c) for c in head["chunks"]}
        else:
            self.chunks = {((self.x0 + c) >> 4, (self.z0 + r) >> 4) for r in range(self.rows) for c in range(self.cols)
                           if data[r * self.cols + c]}

    def kind(self, x: int, z: int) -> int:
        c, r = x - self.x0, z - self.z0
        return self.data[r * self.cols + c] if 0 <= c < self.cols and 0 <= r < self.rows else 0

    def name(self, kind: int) -> str:
        return self.names.get(kind, f"class {kind}")

    def in_box(self, x1: int, z1: int, x2: int, z2: int) -> Counter:
        """Reserved columns in a box of columns (inclusive), by class."""
        c1, c2 = max(min(x1, x2) - self.x0, 0), min(max(x1, x2) - self.x0, self.cols - 1)
        r1, r2 = max(min(z1, z2) - self.z0, 0), min(max(z1, z2) - self.z0, self.rows - 1)
        found: Counter = Counter()
        if c1 > c2 or r1 > r2:
            return found
        for r in range(r1, r2 + 1):
            row = self.data[r * self.cols + c1:r * self.cols + c2 + 1]
            if row.count(0) != len(row):
                found.update(b for b in row if b)
        return found


def folder(world: str) -> Path:
    return Path(os.environ.get("BRIDGE_RESERVATION_DIR") or APP / worlds.LEDGERS) / world


def world_of(region_dir) -> str:
    from .anvil import level_dir
    return level_dir(Path(region_dir)).name


def mask(world: str | None = None) -> Mask | None:
    """The world's reservation mask, or None if it has none."""
    world = world or worlds.level()
    key = str(folder(world))
    if key not in _cache:
        head = folder(world) / "reservation.json"
        _cache[key] = Mask(json.loads(head.read_text()), head.with_suffix(".u8").read_bytes()) if head.exists() else None
    return _cache[key]


def save(world: str, head: dict, data: bytes) -> Path:
    """Store a world's mask (the platform adapter calls this)."""
    d = folder(world)
    d.mkdir(parents=True, exist_ok=True)
    (d / "reservation.u8").write_bytes(data)
    (d / "reservation.json").write_text(json.dumps(head | {"world": world}, separators=(",", ":")))
    _cache.pop(str(d), None)
    return d / "reservation.json"


@contextmanager
def marking():
    """Only the reservation's own marker pass writes inside it."""
    global _marking
    _marking, was = True, _marking
    try:
        yield
    finally:
        _marking = was


def _refuse(m: Mask, what: str, by_kind: Counter, columns: int, cells: int | None, box) -> None:
    kinds = ", ".join(f"{m.name(k)} {n:,}" for k, n in sorted(by_kind.items()))
    report = {"world": m.world, "what": what, "columns": columns, "cells": cells, "by_class": {m.name(k): n for k, n in by_kind.items()},
              "box_x1_z1_x2_z2": box, "when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
              "rule": "the circuit reservation is a no-build zone over the world's whole height; nothing was written"}
    try:
        out = APP / "out" / "reservation_refused.json"
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps(report, indent=1))
    except OSError:
        pass
    size = f"{cells:,} cells in {columns:,} columns" if cells is not None else f"{columns:,} columns"
    raise Reserved(f"Refused: {what} reaches into the circuit reservation of {m.world}: {size} ({kinds}), "
                   f"x {box[0]}..{box[2]}, z {box[1]}..{box[3]}. Nothing was written and nothing was cut to fit: "
                   "move or redesign it, or list it as a conflict (detail: out/reservation_refused.json).", report)


def check_chunks(by_chunk: dict, region_dir, what: str = "this write") -> None:
    """Refuse cells {(cx, cz): {(x, y, z): block}} that fall in a reserved column of the world at `region_dir`."""
    if _marking:
        return
    m = mask(world_of(region_dir))
    if m is None:
        return
    by_kind: Counter = Counter()
    cols = set()
    for key in by_chunk.keys() & m.chunks:
        for x, _, z in by_chunk[key]:
            k = m.kind(x, z)
            if k:
                by_kind[k] += 1
                cols.add((x, z))
    if cols:
        xs, zs = [c[0] for c in cols], [c[1] for c in cols]
        _refuse(m, what, by_kind, len(cols), sum(by_kind.values()), (min(xs), min(zs), max(xs), max(zs)))


def check_cells(cells, world: str | None = None, what: str = "this build") -> None:
    """Refuse cells {(x, y, z): ...} (or any iterable of positions) that fall in a reserved column."""
    if _marking:
        return
    m = mask(world)
    if m is None:
        return
    by_kind: Counter = Counter()
    cols = set()
    for x, _, z in cells:
        if ((x >> 4, z >> 4) in m.chunks) and (k := m.kind(x, z)):
            by_kind[k] += 1
            cols.add((x, z))
    if cols:
        xs, zs = [c[0] for c in cols], [c[1] for c in cols]
        _refuse(m, what, by_kind, len(cols), sum(by_kind.values()), (min(xs), min(zs), max(xs), max(zs)))


def check_boxes(boxes, world: str | None = None, what: str = "this build") -> None:
    """Refuse boxes ((x1, y1, z1), (x2, y2, z2)) whose columns include a reserved one."""
    if _marking:
        return
    m = mask(world)
    if m is None:
        return
    by_kind: Counter = Counter()
    lo, hi = [10 ** 9, 10 ** 9], [-10 ** 9, -10 ** 9]
    for a, b in boxes:
        found = m.in_box(a[0], a[2], b[0], b[2])
        if found:
            by_kind.update(found)
            lo = [min(lo[0], a[0], b[0]), min(lo[1], a[2], b[2])]
            hi = [max(hi[0], a[0], b[0]), max(hi[1], a[2], b[2])]
    if by_kind:
        _refuse(m, what, by_kind, sum(by_kind.values()), None, (lo[0], lo[1], hi[0], hi[1]))


def check_commands(cmds: list[str], world: str | None = None, what: str = "this build") -> None:
    """Refuse a list of generated commands (plain fill and setblock) that write into the reservation."""
    if _marking or mask(world) is None:
        return
    from .ledger import command_boxes
    check_boxes(command_boxes(cmds), world, what)


CHANGES_BLOCKS = ("fill", "setblock", "clone", "place")


def check_raw(command: str, world: str | None = None) -> None:
    """A command typed by hand (`bridge cmd`). In a world with a reservation, one that changes blocks
    must give whole-number world coordinates, so that it can be checked before it runs."""
    if _marking or mask(world) is None:
        return
    parts = command.split()
    if "run" in parts and parts[0] == "execute":
        inner = parts[parts.index("run") + 1:]
        if inner and inner[0] in CHANGES_BLOCKS:
            raise SystemExit("Refused: this world has a circuit reservation, so a command that changes blocks must give "
                             "world coordinates directly (not through `execute`), to be checked against it first.")
        return
    if not parts or parts[0] not in CHANGES_BLOCKS:
        return
    need = {"fill": 6, "setblock": 3, "clone": 9}.get(parts[0])
    try:
        if need is None:
            raise ValueError
        v = [int(p) for p in parts[1:1 + need]]
        if len(v) < need:
            raise ValueError
    except ValueError:
        raise SystemExit(f"Refused: this world has a circuit reservation, so `{parts[0]}` by hand must give whole-number "
                         "world coordinates (no ~ or ^; for a saved build use `bridge place`), to be checked against it first.")
    if parts[0] == "clone":
        size = [abs(v[3 + i] - v[i]) for i in range(3)]
        a, b = v[6:9], [v[6 + i] + size[i] for i in range(3)]
    else:
        a, b = v[:3], v[-3:]
    check_boxes([(tuple(map(min, a, b)), tuple(map(max, a, b)))], world, f"`{parts[0]}`")


def cmd_reserved(args) -> None:
    m = mask()
    if m is None:
        print(f"{worlds.level()} has no circuit reservation.")
        return
    if args.box:
        if len(args.box) != 4:
            raise SystemExit("Give a box of columns as X1 Z1 X2 Z2")
        x1, z1, x2, z2 = args.box
        found = m.in_box(x1, z1, x2, z2)
        if found:
            print(f"Reserved: {sum(found.values()):,} of those columns are in the circuit reservation ("
                  + ", ".join(f"{m.name(k)} {n:,}" for k, n in sorted(found.items())) + "). Nothing may be built in them.")
        else:
            print("Free: none of those columns is reserved.")
        return
    counts = Counter(m.data)
    counts.pop(0, None)
    h = m.head
    print(f"{m.world}: circuit reservation of {h.get('circuit', '?')} at {h.get('scale', '?')} m a block, "
          f"x {m.x0}..{m.x0 + m.cols - 1}, z {m.z0}..{m.z0 + m.rows - 1}: "
          + ", ".join(f"{m.name(k)} {n:,}" for k, n in sorted(counts.items())) + " columns. No build may enter them.")
