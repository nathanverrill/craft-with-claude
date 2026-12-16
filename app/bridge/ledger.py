"""Remember what was built where, so it can be named, repeated and undone.

Every build made through the bridge gets an entry in its world's build list
(builds/.worlds/<level>/index.json, see worlds.py): its
name, the box it covers, the frame it was built in (origin and facing) and,
for box specs, the spec itself. Just before the blocks go in, the cells the
commands are about to change are read from the saved world and kept in
.undo/ beside the list, so `bridge undo` can put them back with plain fill/setblock.
Block entities (chest contents, sign text) are not kept. A build that changes
more than SNAPSHOT_LIMIT cells is recorded without an undo: use a backup.
"""

import contextlib
import fcntl
import gzip
import os
import json
import re
import time
from pathlib import Path

from . import worlds
from .settings import number

SNAPSHOT_LIMIT = 10_000_000  # BRIDGE_UNDO_MAX_CELLS: cells; above this a build has no undo
KEEP = 200  # BRIDGE_KEEP_BUILDS: entries; older ones and their snapshots are dropped
JOIN = 1800  # BRIDGE_JOIN_SECONDS: a step asked for in the same words this soon after the last is the same build


def default_index() -> Path:
    return worlds.ledger_dir() / "index.json"


def undo_path(stored: str, index: Path | None = None) -> Path:
    """An entry's undo file. New entries keep a bare file name, found in the
    .undo folder beside their list, so a world's list can move with it; older
    entries kept a path from app/."""
    if "/" in stored:
        return Path(stored)
    return (index or default_index()).parent / ".undo" / stored


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_") or "build"


def command_boxes(cmds: list[str]):
    """The (lo, hi) box of every fill/setblock in `cmds`."""
    for cmd in cmds:
        parts = cmd.split()
        n = {"fill": 6, "setblock": 3}.get(parts[0] if parts else "")
        if n:
            v = [int(p) for p in parts[1:1 + n]]
            a, b = v[:3], v[-3:]
            yield tuple(map(min, a, b)), tuple(map(max, a, b))


def snapshot(world, cmds: list[str], limit: int | None = None):
    """{(x, y, z): block} for every cell `cmds` may change, or None if that
    is more than `limit` cells (BRIDGE_UNDO_MAX_CELLS by default)."""
    limit = number("BRIDGE_UNDO_MAX_CELLS", SNAPSHOT_LIMIT, 0) if limit is None else limit
    cells = {}
    for (x1, y1, z1), (x2, y2, z2) in command_boxes(cmds):
        if (x2 - x1 + 1) * (y2 - y1 + 1) * (z2 - z1 + 1) > limit:
            return None
        for x in range(x1, x2 + 1):
            for y in range(y1, y2 + 1):
                for z in range(z1, z2 + 1):
                    if (x, y, z) not in cells:
                        cells[x, y, z] = world.block(x, y, z)
        if len(cells) > limit:
            return None
    return cells


def save_cells(path: Path, cells: dict) -> None:
    """Written as it goes, so a build of millions of cells needs no second copy in memory."""
    palette: dict[str, int] = {}
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", compresslevel=6) as fh:
        fh.write('{"cells":[')
        for n, ((x, y, z), block) in enumerate(cells.items()):
            fh.write(f'{"," if n else ""}[{x},{y},{z},{palette.setdefault(block, len(palette))}]')
        fh.write('],"palette":' + json.dumps(list(palette)) + "}")


def load_cells(path: Path) -> dict:
    saved = json.loads(gzip.decompress(Path(path).read_bytes()))
    palette = saved["palette"]
    return {(x, y, z): palette[i] for x, y, z, i in saved["cells"]}


def entries(index: Path | None = None) -> list[dict]:
    index = index or default_index()
    try:
        return json.loads(index.read_text())
    except (OSError, ValueError):
        return []


@contextlib.contextmanager
def _exclusive(index: Path):
    """One writer at a time: each reads the list, changes it and saves it whole,
    so two builders saving at once would otherwise lose an entry or collide."""
    index.parent.mkdir(parents=True, exist_ok=True)
    with open(index.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def _write(items: list[dict], index: Path) -> None:
    keep = number("BRIDGE_KEEP_BUILDS", KEEP, 1)
    for old in items[:-keep]:
        for path in old.get("undo") or []:
            undo_path(path, index).unlink(missing_ok=True)
    index.parent.mkdir(parents=True, exist_ok=True)
    tmp = index.with_suffix(f".{os.getpid()}.tmp")  # its own file: builders save side by side
    tmp.write_text(json.dumps(items[-keep:], indent=1))
    tmp.replace(index)


def find(name: str | None = None, index: Path | None = None) -> dict | None:
    """The newest entry, or the newest whose name matches `name` (a number
    is an id; otherwise any entry whose name contains the words)."""
    items = entries(index)
    if name is None:
        return items[-1] if items else None
    want = slug(name)
    for entry in reversed(items):
        if str(entry["id"]) == name.lstrip("#") or want in slug(entry["name"]):
            return entry
    return None


def recent(say: str | None, index: Path | None = None, now: float | None = None) -> dict | None:
    """The build last stepped within JOIN seconds that was asked for in these
    words, so the next step of it joins it (whoever runs it, whatever else is open)."""
    if not say:
        return None
    now = now or time.time()
    join = number("BRIDGE_JOIN_SECONDS", JOIN, 0.0)
    for entry in reversed(entries(index)):
        if (entry.get("say") or entry["name"]) == say and now - entry.get("updated", entry["time"]) < join:
            return entry
    return None


def _update(entry_id: int, index: Path | None = None, **fields) -> None:
    index = index or default_index()
    items = entries(index)
    for entry in items:
        if entry["id"] == entry_id:
            entry.update(fields)
    _write(items, index)


def _record(site, cells, *, name: str, say: str | None = None, origin=None, facing=None,
           spec: str | None = None, into: int | None = None, index: Path | None = None,
           undo_dir: Path | None = None) -> dict:
    """Add a build, or with `into` (an entry id) add one more step to it.
    `cells` is the snapshot taken before the step, or None if there is none."""
    index = index or default_index()
    undo_dir = undo_dir or index.parent / ".undo"
    items = entries(index)
    entry = next((e for e in items if e["id"] == into), None) if into else None
    if entry is None:
        entry = {"id": max((e["id"] for e in items), default=0) + 1, "name": name,
                 "say": say, "time": int(time.time()), "lo": list(site[0]),
                 "hi": list(site[1]), "origin": origin and list(origin), "facing": facing,
                 "spec": spec, "undo": []}
        items.append(entry)
    else:
        entry["lo"] = list(map(min, entry["lo"], site[0]))
        entry["hi"] = list(map(max, entry["hi"], site[1]))
    entry["updated"] = int(time.time())
    if cells is None:
        entry["undo"] = None  # one step without a snapshot: the build can't be undone
    elif entry["undo"] is not None:
        n = len(entry["undo"])
        while (path := undo_dir / f"{entry['id']}-{n}.json.gz").exists():
            n += 1  # a name freed and taken again (a credit lectern placed anew) is never overwritten
        save_cells(path, cells)
        entry["undo"].append(str(path) if undo_dir != index.parent / ".undo" else path.name)
    _write(items, index)
    return entry


def _remove(entry_id: int, index: Path | None = None) -> None:
    index = index or default_index()
    items = entries(index)
    for entry in items:
        if entry["id"] == entry_id:
            for path in entry.get("undo") or []:
                undo_path(path, index).unlink(missing_ok=True)
    _write([e for e in items if e["id"] != entry_id], index)


def update(entry_id: int, index: Path | None = None, **fields) -> None:
    index = index or default_index()
    with _exclusive(index):
        _update(entry_id, index, **fields)


def record(site, cells, *, index: Path | None = None, **kw) -> dict:
    """Add a build, or with `into` (an entry id) add one more step to it (see `_record`)."""
    index = index or default_index()
    with _exclusive(index):
        return _record(site, cells, index=index, **kw)


def remove(entry_id: int, index: Path | None = None) -> None:
    index = index or default_index()
    with _exclusive(index):
        _remove(entry_id, index)


def describe(entry: dict, now: float | None = None) -> str:
    (x1, y1, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    age = int((now or time.time()) - entry["time"])
    ago = f"{age // 3600}h ago" if age >= 3600 else f"{age // 60}m ago"
    frame = f", origin {' '.join(map(str, entry['origin']))} facing {entry['facing']}" \
        if entry.get("origin") else ""
    undo = "" if entry.get("undo") else ", no undo"
    return (f"#{entry['id']} {entry['name']}: {x2 - x1 + 1}x{y2 - y1 + 1}x{z2 - z1 + 1} "
            f"from {x1} {y1} {z1} to {x2} {y2} {z2}{frame}, {ago}{undo}")
