"""Putting grids into the world's files while the server is stopped (`anvil.py`).

    python3 -m bridge put <grid> --offline --server-stopped [--at X Y Z --facing F] --say "..."
    python3 -m bridge offline-put <grids or folders ...> --server-stopped   # a batch, each at its own origin
    python3 -m bridge undo --offline --server-stopped
    python3 -m bridge compare <grid> --offline        # reads the files, no save-all flush
    python3 -m bridge cube ... --offline

A put this way is recorded exactly as `put` records one: the build list
entry (joined to the build asked for in the same words), the undo snapshot
(read from the region files just before the cells are written), the
builder's credit and the saved `.nbt` (`--no-nbt` skips that for tiles
whose grids are kept anyway: it is a third of the time). Its `blocks` event says
`transport: "region"`, with commands 0, so `bridge report` sets it beside
the puts made by command.

The world is `WORLD_REGION_DIR` if set (a copy), else the active world's.
The live world is only written with `--server-stopped`, and never while
the server answers over RCON (`anvil.guard`).
"""

import os
import contextlib
import fcntl
import time
from collections import Counter
from pathlib import Path

from . import anvil, ledger, stats, worlds
from .common import shown
from .geometry import FACINGS, local_to_world
from .settings import number


LOCK = Path("out/.region-write.lock")


def region_dir(args=None) -> Path:
    given = getattr(args, "region_dir", None) if args is not None else None
    return Path(given or os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())


def where(args, header: dict) -> tuple[list[int], str]:
    """--at (and --facing), --on an earlier build's frame, else the grid's own origin. No player is asked:
    the server is stopped."""
    if getattr(args, "look", False) or getattr(args, "distance", None) is not None:
        raise SystemExit("Offline there is no player to look or measure from: give --at X Y Z --facing F, "
                         "--on <build>, or a grid with its own origin.")
    if args.at:
        return list(args.at), args.facing or header.get("facing", "south")
    if args.on:
        entry = ledger.find(args.on)
        if not entry or not entry.get("origin"):
            raise SystemExit(f"No build called '{args.on}' with a known origin. Try: bridge list")
        return list(entry["origin"]), entry["facing"]
    if header.get("origin"):
        return list(header["origin"]), args.facing or header.get("facing", "south")
    raise SystemExit("Where does it go? Give --at X Y Z --facing F, or --on <name> from `bridge list`.")


def place(writer: anvil.Writer, world_cells: dict, *, name: str, say: str | None = None, by: str | None = None,
          origin=None, facing: str | None = None, record: bool = True, extra_seconds: float = 0) -> dict:
    """Write world cells through `writer` (not yet saved), enter the build in
    the list with its undo snapshot, credit `by`; return the figures."""
    began = time.time()
    before = writer.write(world_cells, keep_before=record)
    wrote = time.time() - began
    entry = None
    if record and world_cells:
        xs, ys, zs = zip(*world_cells)
        site = ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))
        limit = number("BRIDGE_UNDO_MAX_CELLS", ledger.SNAPSHOT_LIMIT, 0)  # above it, no undo (as put)
        snap = before if before is not None and len(before) <= limit else None
        joined = ledger.recent(say or name)
        entry = ledger.record(site, snap, name=say or name, say=say, into=joined and joined["id"],
                              origin=origin and list(origin), facing=facing)
        if by:
            from .placing import credit
            credit(entry["id"], by, {})
    return {"entry": entry and entry["id"], "cells": len(world_cells), "seconds": wrote + extra_seconds,
            "snapshot_seconds": time.time() - began - wrote}


def log_put(name: str, world_cells: dict, seconds: float, say: str | None = None, entry=None, **more) -> None:
    kinds = Counter(b.removeprefix("minecraft:").split("[")[0] for b in world_cells.values())
    stats.log_event("blocks", label=name, transport="region", commands=0, calls=0, errors=0, error_examples=[],
                    seconds=round(seconds, 3), pace=0, cells=dict(kinds), cell_count=len(world_cells),
                    say=say, request=say, entry=entry, **more)


@contextlib.contextmanager
def writing():
    """One writer of region files at a time. A writer reads the chunks it changes and writes
    whole region files back, so two builders writing tiles in the same region file at once
    would lose one's blocks. Each write takes seconds; the builders' planning still runs
    side by side."""
    LOCK.parent.mkdir(exist_ok=True)
    with open(LOCK, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def put_files(args) -> list[dict]:
    """`put --offline` and `offline-put`: every grid or .nbt given (a folder: every grid in it, in name
    order), each at its own spot, written in one pass over the region files."""
    from .cube import load, save_build
    rdir = region_dir(args)
    try:
        anvil.guard(rdir, server_stopped=args.server_stopped)
    except anvil.ServerRunning as e:
        raise SystemExit(str(e)) from e
    files: list[Path] = []
    for f in args.files:
        p = Path(f)
        files += sorted(p.glob("*.grid.json")) + sorted(p.glob("*.nbt")) if p.is_dir() else [p]
    if not files:
        raise SystemExit("No grids to put.")
    lock = writing()
    lock.__enter__()
    writer = anvil.Writer(rdir)
    done = []
    first_spot = None
    began = time.time()
    for i, path in enumerate(files):
        try:
            header, size, cells = load(path)
        except (OSError, ValueError, KeyError) as e:
            raise SystemExit(f"{path}: {e}") from e
        if i and first_spot and getattr(args, "together", False):  # a build's passes: all at the first spot
            at, facing = first_spot
        else:
            at, facing = where(args, header)
        first_spot = first_spot or (at, facing)
        forward = dict(FACINGS)[facing]
        name = (args.name if len(files) == 1 else None) or header.get("name") or path.stem
        world_cells = {local_to_world(at, forward, r, u, f): b for (r, u, f), b in cells.items()}
        try:
            fig = place(writer, world_cells, name=name, say=args.say or (name if len(files) > 1 else None),
                        by=args.by, origin=at, facing=facing)
        except anvil.AnvilError as e:
            raise SystemExit(f"{path}: {e} (nothing was written)") from e
        fig.update(name=name, file=path, at=at, facing=facing, size=size, world_cells=world_cells, local=cells)
        done.append(fig)
    t = time.time()
    try:
        chunks = writer.save()
    finally:
        lock.__exit__(None, None, None)
    save_seconds = time.time() - t
    total_cells = sum(d["cells"] for d in done) or 1
    for d in done:  # each put carries its share of the one save
        seconds = d["seconds"] + save_seconds * d["cells"] / total_cells
        t = time.time()
        if d["file"].suffix != ".nbt" and not getattr(args, "no_nbt", False):
            save_build(d["name"], d["local"], d["at"], d["facing"], args.say or (d["name"] if len(done) > 1 else None),
                       args.by, getattr(args, "skills", None) or (), getattr(args, "sources", None) or ())
        log_put(d["name"], d["world_cells"], seconds, say=args.say or (d["name"] if len(done) > 1 else None),
                entry=d["entry"], file=shown(d["file"]), at=list(d["at"]), facing=d["facing"], chunks_written=chunks, created_chunks=writer.created,
                promoted_chunks=writer.promoted, edge_chunks=writer.edges(),
                snapshot_seconds=round(d["snapshot_seconds"], 3), nbt_seconds=round(time.time() - t, 3))
        print(f"Wrote {d['name']} ({'x'.join(map(str, d['size']))}, {d['cells']} cells) at "
              f"{d['at'][0]} {d['at'][1]} {d['at'][2]} facing {d['facing']} into the region files"
              + (f", build #{d['entry']}" if d["entry"] else ""))
    took = time.time() - began
    print(f"{len(done)} grid{'s' if len(done) > 1 else ''}, {total_cells} cells, {chunks} chunks "
          f"({writer.created} new) in {took:.1f}s: {total_cells / max(took, 1e-6):,.0f} cells/s. "
          "The server relights and rebuilds heightmaps as it loads them.")
    if writer.promoted or writer.edges():
        print(f"{writer.promoted} chunks were only partly generated and are now finished as written; "
              f"{writer.edges()} border land not yet generated, whose ores and trees can spill into them when "
              "the server makes it: run `bridge compare` on those tiles after the server has loaded them.")
    print(f"Of that, {save_seconds:.1f}s writing the files; the rest reads the grids, keeps the undo "
          "snapshots and saves each build's .nbt (--no-nbt skips that).")
    for d in done:
        d.pop("world_cells"), d.pop("local")
    return done


def undo(args) -> None:
    """`undo --offline`: put back what a build replaced, written into the region files."""
    rdir = region_dir(args)
    try:
        anvil.guard(rdir, server_stopped=args.server_stopped)
    except anvil.ServerRunning as e:
        raise SystemExit(str(e)) from e
    entry = ledger.find(args.name)
    if not entry:
        raise SystemExit("Nothing to undo. Try: bridge list")
    if not entry.get("undo"):
        raise SystemExit(f"{entry['name']} was too big to keep an undo for. Restore a backup from backups/ instead.")
    cells: dict = {}
    for path in reversed(entry["undo"]):  # the last step first, so the earliest snapshot wins
        cells.update(ledger.load_cells(ledger.undo_path(path)))
    began = time.time()
    with writing():
        writer = anvil.Writer(rdir)
        writer.write(cells, keep_before=False, rules=False)  # exactly what was there, not held to the rules
        writer.save()
    log_put(f"Undo {entry['name']}", cells, time.time() - began)
    stats.log_event("undo", name=entry["name"], entry=entry["id"], ok=True, errors=0, transport="region")
    ledger.remove(entry["id"])
    print(f"Undid {entry['name']} (#{entry['id']}): put back {len(cells)} cells in the region files")
