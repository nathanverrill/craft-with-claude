"""The smaller commands, each a thin layer over the modules that do the work.
"""

import inspect
import json
import os
import shutil
import sys
import time
from pathlib import Path

from . import ledger, stats, worlds
from .builds import BUILDS
from .common import (
    BUILDS_DIR,
    DIRTY,
    OK_REPLIES,
    PLAYER_NAME,
    connect,
    flush,
    flush_if_changed,
    mark_changed,
    set_env,
    shown,
)
from .geometry import FACINGS, Box, carries_text, cell_commands, facing_from_yaw, footprint, origin_in_front
from .placing import box_lines, place_boxes, run_with_status, send
from .rcon import Rcon, RconError
from .region import World
from .spec import parse_params, parse_spec, read_commands, spec_boxes
from .structure import export_box
from .survey import front_view, png, summary, survey, top_view
from .where import YAWS, look_target, player_pose, player_view, resolve_player

def cmd_build(rcon: Rcon, args) -> None:
    if args.name not in BUILDS:
        raise SystemExit(f"Unknown build '{args.name}'. Available: {', '.join(BUILDS)}")
    try:
        boxes = BUILDS[args.name](**parse_params(args.params))
    except TypeError as e:
        raise SystemExit(f"Bad parameters for {args.name}: {e}") from e
    spec = box_lines(boxes)
    if args.preview:
        boxes = footprint(boxes)
        spec = box_lines(boxes)
    what = "Previewed footprint of" if args.preview else "Built"
    place_boxes(rcon, args, args.name, boxes, spec, what)


def cmd_survey(rcon: Rcon, args) -> None:
    """Write out/<name>.json plus top and front views of the area ahead."""
    if args.at:  # an exact spot, e.g. the --at that `status start` printed
        player = f"{args.at[0]} {args.at[1]} {args.at[2]}"
        facing = args.facing or "south"
        forward = dict(FACINGS)[facing]
        origin = tuple(args.at)
    else:
        player = resolve_player(rcon, args.player)
        pos, yaw = player_pose(rcon, player)
        facing, forward = facing_from_yaw(yaw)
        origin = origin_in_front(pos, forward, args.distance)
    flush_if_changed(rcon, args.flush)  # the survey reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    site = survey(world, origin, forward, args.width, args.depth)
    site.update(player=player, facing=facing, distance=args.distance)
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / f"{args.name}.json").write_text(json.dumps(site, separators=(",", ":")))
    (out / f"{args.name}.top.png").write_bytes(png(top_view(world, site)))
    (out / f"{args.name}.front.png").write_bytes(png(front_view(world, site)))
    stats.log_event("survey", name=args.name, width=args.width, depth=args.depth,
                    distance=args.distance, origin=origin, facing=facing, summary=summary(site))
    print(f"Surveyed {args.width}x{args.depth} starting {args.distance} blocks {facing} of "
          f"{player}, origin {origin[0]} {origin[1]} {origin[2]}: {summary(site)}")
    print("Wrote " + ", ".join(shown(out / f"{args.name}{ext}")
                               for ext in (".json", ".top.png", ".front.png")))


def cmd_export(rcon: Rcon, args) -> None:
    """Save a box of the world to builds/<name>.nbt."""
    flush_if_changed(rcon, args.flush)  # export reads the save on disk
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    lo = tuple(map(min, args.corner1, args.corner2))
    hi = tuple(map(max, args.corner1, args.corner2))
    BUILDS_DIR.mkdir(exist_ok=True)
    path = BUILDS_DIR / f"{args.name}.nbt"
    path.write_bytes(export_box(world, lo, hi))
    stats.log_event("export", name=args.name, lo=lo, hi=hi, bytes=path.stat().st_size)
    print(f"Saved {lo} to {hi} as {shown(path)}")


def cmd_place(rcon: Rcon, args) -> None:
    """Place builds/<name>.nbt with its low corner at the given position.

    /place template only reads structures from a datapack, so one is made for
    the moment of placing and removed straight after. Nothing is left in the
    world: the result is ordinary blocks.
    """
    source = BUILDS_DIR / f"{args.name}.nbt"
    if not source.exists():
        raise SystemExit(f"No saved build at {shown(source)}")
    pack = Path(os.environ.get("PACK_DIR") or worlds.pack_dir())
    structures = pack / "data" / "minecraft" / "structure"
    structures.mkdir(parents=True, exist_ok=True)
    (pack / "pack.mcmeta").write_text(
        '{"pack":{"pack_format":99,"description":"temporary build placement"}}')
    (structures / source.name).write_bytes(source.read_bytes())
    x, y, z = args.position
    from . import reserved
    if reserved.mask() is not None:  # the circuit reservation: the build's whole box is checked first
        import gzip
        from .region import parse_nbt
        raw = source.read_bytes()
        sx, sy, sz = parse_nbt(gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw)["size"]
        reserved.check_boxes([((x, y, z), (x + sx - 1, y + sy - 1, z + sz - 1))], what=f"placing {args.name}")
    mark_changed()
    try:
        rcon.command("reload")
        for _ in range(20):  # the reload finishes in the background: try until the template is there
            reply = rcon.command(f"place template minecraft:{args.name} {x} {y} {z}")
            if "not found" not in reply.lower() and "unknown" not in reply.lower():
                break
            time.sleep(0.5)
        stats.log_event("place", name=args.name, at=(x, y, z), reply=reply)
        stats.log_blocks([f"place template minecraft:{args.name} {x} {y} {z}"], args.name, "rcon",
                         {0: reply} if "not found" in reply.lower() or "unknown" in reply.lower() else {})
        print(reply)
    finally:
        shutil.rmtree(pack)
        rcon.command("reload")


def cmd_spec(rcon: Rcon, args) -> None:
    """Build a box spec in front of the player, or wherever the arguments say."""
    name, text, boxes = spec_boxes(args.file)
    place_boxes(rcon, args, name, boxes, text)


def cmd_again(rcon: Rcon, args) -> None:
    """Build something from the ledger once more, somewhere else."""
    entry = ledger.find(args.name)
    if not entry or not entry.get("spec"):
        raise SystemExit("Nothing to repeat: only builds made with `build` or `spec` can be. "
                         "Try: bridge list")
    _, boxes = parse_spec(entry["spec"], entry["name"])
    place_boxes(rcon, args, entry["name"], boxes, entry["spec"])


def column_runs(block, x: int, z: int, top: int, bottom: int) -> list[str]:
    """A column of the world top down, as runs: "101-102 stone_bricks"."""
    runs: list[list] = []
    for y in range(top, bottom - 1, -1):
        name = block(x, y, z).removeprefix("minecraft:").partition("[")[0]
        if runs and runs[-1][2] == name:
            runs[-1][1] = y
        else:
            runs.append([y, y, name])
    return [f"{hi}-{lo} {n}" if hi != lo else f"{hi} {n}" for hi, lo, n in runs]


def cmd_column(rcon: Rcon, args) -> None:
    """What stands in a column of the world, from the saved world: no chunk
    needs loading and no block is tested one by one over RCON."""
    flush(rcon)
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    for x, z in zip(args.xz[0::2], args.xz[1::2], strict=True):
        print(f"{x} {z}: " + "; ".join(column_runs(world.block, x, z, args.top, args.bottom)))


GO_BACK = 4  # blocks outside a build's box where `go` stands the player


def front_of(entry) -> tuple[int, int, int] | None:
    """Where to stand to see a build: GO_BACK blocks outside its box on its front
    (the side its builder faced it from), level with its origin, in line with it.
    None if it has no known front."""
    if not entry.get("origin") or not entry.get("facing"):
        return None
    fx, fz = dict(FACINGS)[entry["facing"]]
    x, y, z = entry["origin"]
    (x1, _, z1), (x2, _, z2) = entry["lo"], entry["hi"]
    if fx:  # facing east (+x) stands west of the box, and the other way round
        x = x1 - GO_BACK if fx > 0 else x2 + GO_BACK
    if fz:
        z = z1 - GO_BACK if fz > 0 else z2 + GO_BACK
    return x, y, z


def standing_room(rcon: Rcon, x: int, y: int, z: int, up: int = 64) -> int:
    """The lowest height from y up where a player fits (two cells clear), so a
    spot in a hill or under water's surface is not where they land."""
    for h in range(y, y + up):
        if all(rcon.command(f"execute if block {x} {h + d} {z} #minecraft:replaceable")
               .startswith("Test passed") and
               not rcon.command(f"execute if block {x} {h + d} {z} minecraft:water").startswith("Test passed")
               for d in (0, 1)):
            return h
    return y


def cmd_go(rcon: Rcon, args) -> None:
    """Teleport the player to a build from the ledger: a few blocks outside its
    box on its front, facing it, with room to stand (or on top of it, if it has
    no known front)."""
    entry = ledger.find(args.name)
    if not entry:
        raise SystemExit("No such build. Try: bridge list")
    player = resolve_player(rcon, args.player)
    if not PLAYER_NAME.fullmatch(player):
        raise RconError(f"'{player}' is not a valid player name")
    print(rcon.command(f"tp {player} {go_spot(rcon, entry)}"))


def go_spot(rcon: Rcon, entry) -> str:
    """The tp destination for a build: outside its front with room to stand, facing it
    (or on top of it, if it has no known front)."""
    front = front_of(entry)
    if front:
        x, y, z = front
        return f"{x + 0.5} {standing_room(rcon, x, y, z)} {z + 0.5} {YAWS[entry['facing']]} 0"
    (x1, _, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    return f"{(x1 + x2) // 2 + 0.5} {y2 + 1} {(z1 + z2) // 2 + 0.5}"


def cmd_atlas(rcon: Rcon, args) -> None:
    """The sky atlas: the world as a relief map in a hall up high, with a portal to every build."""
    if getattr(args, "f1", False):  # the F1 atlas: a subway map of the circuits
        from . import f1_atlas
        print(f1_atlas.run(rcon))
        return
    from . import atlas
    skip = {int(v.lstrip("#")) for v in (args.skip or "").split(",") if v.strip().lstrip("#").isdigit()}
    print(atlas.run(rcon, skip))


def cmd_compass(rcon: Rcon, args) -> None:
    """Give a player the atlas compass (right-click: to the sky atlas), or with build names,
    a compass for each of those builds (right-click: to the build)."""
    from . import compass
    player = resolve_player(rcon, args.player)
    if not PLAYER_NAME.fullmatch(player):
        raise RconError(f"'{player}' is not a valid player name")
    if getattr(args, "f1", False):  # the F1 atlas compass
        from . import f1_atlas
        pad = f1_atlas.landing()
        if not pad:
            raise SystemExit("There is no F1 atlas yet. Make it with: bridge atlas --f1")
        compass.setup(rcon)
        print(rcon.command(f"give {player} {compass.f1_atlas_item(pad)} 1"))
        return
    if not args.names:  # the one compass: to the atlas
        from . import atlas
        pad = atlas.landing()
        if not pad:
            raise SystemExit("There is no atlas yet. Make it with: bridge atlas")
        compass.setup(rcon)
        print(rcon.command(f"give {player} {compass.atlas_item(pad)} 1"))
        return
    skip = {int(v.lstrip("#")) for v in (args.skip or "").split(",") if v.strip().lstrip("#").isdigit()}
    every = compass.structures(ledger.entries(), skip)
    if args.names:
        wanted = [ledger.find(n) for n in args.names]
        ids = {e["id"] for e in wanted if e}
        every = [s for s in every if s["id"] in ids or s.get("go") in ids] or [e for e in wanted if e]
    compass.setup(rcon)
    n = compass.give(rcon, player, every)
    print(f"Gave {player} {n} compass{'es' if n != 1 else ''}: " + ", ".join(compass.label(s) for s in every))


def cmd_credits(rcon: Rcon, args) -> None:
    """(Re)place the credit lectern of a build in the build list, by its number."""
    from . import credits, live
    from .placing import take_snapshot
    if not args.name.lstrip("#").isdigit():
        raise SystemExit('Name the build by its number from `bridge list`: credits "#4"')
    entry = ledger.find(args.name)
    if not entry or str(entry["id"]) != args.name.lstrip("#"):
        raise SystemExit(f"No build {args.name}. Try: bridge list")
    about = (entry.get("credits") or {}).get("about") or {"asked": entry.get("say") or entry["name"]}
    if args.crew:
        about["crew"] = [a.strip() for a in args.crew.split(",") if a.strip()]
    try:
        player = resolve_player(rcon, args.player)
        pos = player_view(rcon, player)[0]
        about.setdefault("player", player)
    except RconError:
        pos = None

    def was(x, y, z):
        return (take_snapshot(rcon, [f"setblock {x} {y} {z} air"]) or {}).get((x, y, z))
    at = (*args.at, args.facing) if args.at else None
    where = credits.place(rcon, entry, about, pos, live.ground(), was=was, at=at,
                          block=credits.saved_world(rcon))
    stats.log_event("credits", entry=entry["id"], at=where)
    if not where:
        raise SystemExit(f"No room beside {entry['name']} (#{entry['id']}) for its lectern.")
    print("Credit lectern for {} (#{}) at {} {} {}, facing {}".format(entry["name"], entry["id"], *where))


def cmd_undo(rcon: Rcon, args) -> None:
    """Put back what a build replaced (the newest build, or the one named)."""
    entry = ledger.find(args.name)
    if not entry:
        raise SystemExit("Nothing to undo. Try: bridge list")
    if not entry.get("undo"):
        raise SystemExit(f"{entry['name']} was too big to keep an undo for. "
                         "Restore a backup from backups/ instead.")
    cmds = []
    for path in reversed(entry["undo"]):  # the last step first
        cmds += cell_commands(ledger.load_cells(ledger.undo_path(path)))
    try:
        pos, _ = player_pose(rcon, resolve_player(rcon, args.player))
    except RconError:
        sent, problems = send(rcon, cmds, 0, label=f"Undo {entry['name']}")
    else:
        sent, problems = run_with_status(rcon, f"Undo {entry['name']}", cmds, 0, pos)
    stats.log_event("undo", name=entry["name"], entry=entry["id"], ok=not problems,
                    errors=len(problems))
    if problems:  # keep the entry and its snapshot so the undo can be run again
        print(f"Undo of {entry['name']} (#{entry['id']}) did not finish: "
              f"{len(problems)} distinct errors, e.g.: {min(problems)}. "
              "It is still in the list; run the undo again once that is fixed "
              "(\"not loaded\" means no player is near it).")
        sys.exit(1)
    ledger.remove(entry["id"])
    print(f"Undid {entry['name']} (#{entry['id']}): put back {sent} boxes of blocks")


def cmd_run(args) -> None:
    cmds = read_commands(args.file)
    if args.dry_run:
        print(f"{len(cmds)} commands checked, nothing sent")
        return
    with connect() as rcon:
        try:
            pos, _ = player_pose(rcon, resolve_player(rcon, args.player))
        except RconError:
            sent, problems = send(rcon, cmds, args.pace,  # nobody to show the beacon to
                                  label=Path(args.file).stem, file=shown(args.file))
        else:
            sent, problems = run_with_status(rcon, Path(args.file).stem, cmds, args.pace,
                                             pos, args.say, record={}, by=getattr(args, "by", None))
    print(f"Ran {sent} commands from {args.file}")
    if problems:
        print(f"{len(problems)} distinct errors, e.g.: {min(problems)}")
        sys.exit(1)


def cmd_saved(args) -> None:
    """The saved build a request names, as one put command; with no words, every saved build."""
    from . import saved
    found = saved.groups(saved.scan(BUILDS_DIR))
    if not args.request:
        for g in found:
            print(f"{g['name']}: {len(g['files'])} file{'s' if len(g['files']) > 1 else ''}")
        return
    g = saved.find(" ".join(args.request), found)
    if not g:
        raise SystemExit("No saved build matches that. `python3 -m bridge saved` lists them all.")
    paths = " ".join(f"app/builds/{n}.nbt" for n in g["files"])
    parts = f" ({len(g['files'])} passes, in the order they were made)" if len(g["files"]) > 1 else ""
    print(f"{g['name']}{parts}. Put it where the player looks with:\n"
          f"python3 -m bridge put {paths} --look --say \"{g['name']}\"")


def cmd_world(args) -> None:
    """Show, switch or archive world versions (see worlds.py)."""
    if args.step == "list":
        print(worlds.describe())
    elif args.step == "save":
        def flush():
            with connect() as rcon:
                rcon.command("save-all flush")
                DIRTY.unlink(missing_ok=True)
        try:
            out = worlds.save(args.as_name and worlds.world_name(args.as_name), flush)
        except RconError as e:
            sys.exit(f"Error: {e} (the server must be running to save the world first)")
        stats.log_event("world", step="save", name=worlds.level(), file=shown(out),
                        bytes=out.stat().st_size)
        stats.snapshot_worlds()
        print(f"Archived {worlds.level()} and its build list as {shown(out)}")
    else:
        if not args.name:
            raise SystemExit(f"Which world? e.g. bridge world {args.step} v3")
        before = worlds.level()
        print(worlds.switch(worlds.world_name(args.name), set_env, new=args.step == "new",
                            flat=getattr(args, "flat", False)))
        stats.log_event("world", step=args.step, name=worlds.level(), previous=before)
        stats.snapshot_worlds()


def mural_boxes(blocks, up: int = 1, back: str | None = None) -> list[Box]:
    """A picture standing upright at forward 0, facing the player: its left
    edge to the player's left, its bottom row `up` above the ground, runs of
    one block merged into one box, and an optional backing at forward 1."""
    h, w = len(blocks), len(blocks[0])
    left = -(w // 2)
    boxes = []
    for y, row in enumerate(blocks):
        u = up + h - 1 - y
        x = 0
        while x < w:
            j = x
            while j + 1 < w and row[j + 1] == row[x]:
                j += 1
            boxes.append(Box(left + x, u, 0, left + j, u, 0, row[x]))
            x = j + 1
    if back:
        boxes.insert(0, Box(left, up, 1, left + w - 1, up + h - 1, 1, back))
    return boxes


def cmd_mural(rcon: Rcon, args) -> None:
    """Reproduce a picture in blocks, one block a pixel, standing in front of
    the player (or wherever the placement arguments say)."""
    from . import image
    rows = image.load(args.image, args.width, args.height)
    blocks = image.to_blocks(rows, dither=not args.no_dither)
    name = args.name or Path(args.image).stem.replace("-", " ").replace("_", " ")
    out = Path("out") / f"{ledger.slug(name)}.mural.png"
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(image.preview_png(blocks))
    print(f"Matched {len(blocks[0])}x{len(blocks)} pixels to blocks; preview in {shown(out)}")
    if args.preview_only:
        return
    boxes = mural_boxes(blocks, args.up, args.back)
    place_boxes(rcon, args, name, boxes, box_lines(boxes))


def cmd_report(args) -> None:
    """Collect the latest session statistics, then write logs/report-<date>.md."""
    stats.collect()
    since = (time.mktime(time.strptime(args.since, "%Y-%m-%d")) if args.since
             else time.time() - args.days * 86400 if args.days is not None
             else 0 if args.credits else time.time() - 7 * 86400)
    if args.credits:
        from . import credit_report
        if args.circuit and args.circuit not in credit_report.f1_credits().CIRCUITS:
            raise SystemExit(f"No circuit {args.circuit!r}: use a slug from generators/f1_credits.py")
        text = credit_report.report([t for t in stats.read(stats.TURNS) if t["start"] >= since], args.circuit)
        out = Path(args.md) if args.md else stats.LOGS / f"credits-{time.strftime('%Y%m%d-%H%M')}.md"
        out.write_text(text)
        print(f"Wrote {shown(out)}")
        return
    text, data = stats.report(since)
    out = stats.LOGS / f"report-{time.strftime('%Y%m%d-%H%M')}.md"
    out.write_text(text)
    print(f"Wrote {shown(out)}")
    if args.json:
        out.with_suffix(".json").write_text(json.dumps(data, indent=1, default=str))
        print(f"Wrote {shown(out.with_suffix('.json'))}")


def cmd_builds(args) -> None:
    for name, fn in BUILDS.items():
        print(f"{name}{inspect.signature(fn)} - {fn.__doc__}")


def cmd_list(args) -> None:
    for entry in ledger.entries():
        print(ledger.describe(entry))


def cmd_log(args) -> None:
    stats.log_event(args.kind, **dict(f.partition("=")[::2] for f in args.fields))


def cmd_logs(args) -> None:
    from . import serverlog
    finished, added = serverlog.copy()
    print(f"Server log copied to {shown(serverlog.DEST)} (addresses removed): "
          f"{finished} finished log{'s' if finished != 1 else ''}, {added:,} new bytes of latest.log")


def cmd_stats(args) -> None:
    if args.step == "conditions":  # session hooks: what the session runs under, for research
        try:
            hook = json.load(sys.stdin) if not sys.stdin.isatty() else {}
        except ValueError:
            hook = {}
        try:
            stats.record_conditions(args.event, hook)
        except OSError:
            pass
        return
    if args.step == "derive":
        from . import research_derive
        print(json.dumps(research_derive.derive()))
        return
    if args.step == "collect":
        cmd_logs(args)  # first: each turn's end, before the container's copy of the log rotates away
        print(f"{stats.collect()} turns stored in {shown(stats.TURNS)}")
    else:
        for snap in stats.snapshot_worlds():
            print(json.dumps(snap))


def cmd_chain(args) -> None:  # the fast path's chains, run in the background
    from . import fast
    with connect() as rcon:
        done = fast.run_chain(rcon, args.player, args.name, args.spot)
    stats.log_event("fast", chain=args.name, done=done)


def cmd_cmd(rcon: Rcon, args) -> None:
    mark_changed()  # it may be a command that changes blocks
    command = args.command.removeprefix("/")
    if problem := carries_text(command):
        raise SystemExit(f"Refused: {problem}")
    if "@me" in command:  # the player who is asking
        command = command.replace("@me", resolve_player(rcon, None))
    from . import reserved
    reserved.check_raw(command)  # the circuit reservation: a block change is checked before it runs
    reply = rcon.command(command)
    stats.log_event("cmd", command=command[:500], reply=reply[:300])
    if command.split(maxsplit=1)[0] in ("fill", "setblock", "clone", "place"):  # blocks by hand
        stats.log_blocks([command], "cmd", "rcon", {} if reply.startswith(OK_REPLIES) else {0: reply})
    print(reply)


def cmd_pose(rcon: Rcon, args) -> None:
    player = resolve_player(rcon, args.player)
    (x, y, z), yaw, pitch = player_view(rcon, player)
    print(f"{player} at {x:.1f} {y:.1f} {z:.1f} facing {facing_from_yaw(yaw)[0]}")
    target = look_target(rcon, (x, y, z), yaw, pitch)
    if target:
        print("looking at {} {} {} (--look builds from {} {} {})"
              .format(*target[0], *target[1]))
