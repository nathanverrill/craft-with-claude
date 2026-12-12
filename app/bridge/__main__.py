"""Craft with Claude bridge CLI. Claude Code runs it from the repo root (its
settings put app/ on PYTHONPATH); from a terminal, run it inside app/.
Wherever it is started, it works inside app/: server/, builds/, out/ and .env
are there. A spec or command file is found from where you ran the command.

    python3 -m bridge cmd "tp @me 100 80 -40"              # any server command; @me is who asks
    python3 -m bridge pose [player]                        # position, facing, block looked at
    python3 -m bridge go castle                            # teleport to a build from the list

    python3 -m bridge builds                               # the parametric builds
    python3 -m bridge build eiffel --distance 20 height=120 [--preview]
    python3 -m bridge spec - --look <<< "cyl 0 0 0 4 12 stone hollow"  # boxes and shapes, see parse_spec
    python3 -m bridge spec car.json --at X Y Z --facing north
    python3 -m bridge run out/build.txt [--dry-run] [--pace 60]        # a generated command file

    python3 -m bridge list                                 # what has been built, newest last
    python3 -m bridge undo [name]                          # put back what a build replaced
    python3 -m bridge credits "#4"                         # place a build's credit lectern (again)
    python3 -m bridge again [name] --look                  # build it once more somewhere else

    python3 -m bridge status start "<what was asked>" --look --doing "designing it" --eta 2
    python3 -m bridge status agent scar "shaping the land" # a bar for what one agent is doing
    python3 -m bridge status done "<the answer in a sentence>"

    python3 -m bridge survey --distance 10 --width 48 --depth 48 [--name site]
    python3 -m bridge cube --at X Y Z --facing south --size 20 12 20 --name hut   # what a cube holds now
    python3 -m bridge put builds/hut/hut.grid.json --at X Y Z --facing south      # place a grid (or .nbt)
    python3 -m bridge compare builds/hut/hut.grid.json --at X Y Z --facing south  # check it cell by cell
    python3 -m bridge export name X1 Y1 Z1 X2 Y2 Z2        # save a box to builds/name.nbt
    python3 -m bridge place name X Y Z                     # place builds/name.nbt there

    python3 -m bridge lego builds/hut/hut.grid.json [--scale cube]   # a real LEGO model and parts list
    python3 -m bridge glb --build "#4"                             # a 3D model (.glb) of a build
    python3 -m bridge import scan.glb --size 80                    # a 3D model made into builds/scan.nbt
    python3 -m bridge mural art/water-lilies.jpg --width 128 --distance 20   # an artwork, block for pixel

    python3 -m bridge world                                # which world is active, and the others
    python3 -m bridge world new v3                         # switch to a fresh world-v3
    python3 -m bridge world load v2                        # switch back to world-v2
    python3 -m bridge world save [--as world-v2]           # archive the active world to backups/

    python3 -m bridge report --days 7                      # requests, time, tokens and builds from logs/
    python3 -m bridge logs                                 # copy the server's log to logs/minecraft/
"""

import sys

if sys.version_info < (3, 11):  # as declared in app/pyproject.toml
    sys.exit("Craft with Claude needs Python 3.11 or newer; this is " + sys.version.split()[0] + ".")

import argparse
import os
import re
from pathlib import Path

from .commands import (
    cmd_again,
    cmd_build,
    cmd_builds,
    cmd_chain,
    cmd_cmd,
    cmd_column,
    cmd_export,
    cmd_atlas,
    cmd_compass,
    cmd_go,
    cmd_list,
    cmd_log,
    cmd_logs,
    cmd_mural,
    cmd_place,
    cmd_pose,
    cmd_report,
    cmd_run,
    cmd_saved,
    cmd_spec,
    cmd_stats,
    cmd_survey,
    cmd_credits,
    cmd_undo,
    cmd_world,
)
from .common import APP, connect, load_env
from .cube import cmd_compare, cmd_cube, cmd_put
from .glb import cmd_glb
from .glb_import import cmd_import
from .lego import cmd_lego
from .geometry import FACINGS
from .rcon import RconError
from .request import cmd_heard, cmd_status
from .startup import cmd_play, cmd_setup_action, cmd_web
from .status import Status


def name_arg(value: str) -> str:
    """A build name that is safe in a file name and a server command."""
    if not re.fullmatch(r"[a-z0-9_]{1,40}", value):
        raise argparse.ArgumentTypeError("use lowercase letters, digits and _ only")
    return value


# Commands that need no server connection, run before the settings are loaded
# (setup, play) or without a lock on the world (the rest).
OFFLINE = {"builds": cmd_builds, "setup": cmd_setup_action}


def cmd_geo(args) -> None:
    from .geo import cmd_geo as run
    run(args)


NO_RCON = {"geo": cmd_geo, "web": cmd_web, "list": cmd_list, "world": cmd_world, "saved": cmd_saved, "lego": cmd_lego,
           "glb": cmd_glb, "import": cmd_import, "log": cmd_log, "logs": cmd_logs, "stats": cmd_stats, "report": cmd_report,
           "chain": cmd_chain, "heard": lambda args: cmd_heard()}


# Commands that talk to the server over one RCON connection.
def cmd_names(rcon, args) -> None:
    from . import names
    names.run(rcon)


WITH_RCON = {"cmd": cmd_cmd, "names": cmd_names, "compass": cmd_compass, "atlas": cmd_atlas, "pose": cmd_pose, "go": cmd_go, "column": cmd_column, "survey": cmd_survey,
             "status": cmd_status, "spec": cmd_spec, "again": cmd_again, "undo": cmd_undo,
             "credits": cmd_credits,
             "export": cmd_export, "place": cmd_place, "mural": cmd_mural,
             "put": cmd_put, "cube": cmd_cube, "compare": cmd_compare, "build": cmd_build}


def dispatch(args) -> None:
    action = args.action
    if action in OFFLINE:
        return OFFLINE[action](args)
    if action == "play":
        sys.exit(cmd_play(args))
    load_env()
    if action in NO_RCON:
        return NO_RCON[action](args)
    Status.detach = True  # don't hold the command while the result is shown
    try:
        if action == "run":
            return cmd_run(args)
        with connect() as rcon:
            WITH_RCON[action](rcon, args)
    except RconError as e:
        sys.exit(f"Error: {e}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="bridge", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("cmd", help="run any server command")
    p.add_argument("command")
    p = sub.add_parser("geo", help="real places from open map data (OpenStreetMap, terrain tiles); "
                                   "fetches only with --online, given once the person says yes")
    p.add_argument("what", choices=["find", "osm", "terrain", "pictures", "sources"],
                   help="find: a place name to a point and box; osm: what stands in a box; terrain: ground heights; "
                        "pictures: aerial or map tiles; sources: the picture sources and their terms")
    p.add_argument("place", nargs="*", help="find: the place's name")
    p.add_argument("--bbox", nargs=4, metavar=("SOUTH", "WEST", "NORTH", "EAST"))
    p.add_argument("--at", nargs=2, metavar=("LAT", "LON"), help="instead of --bbox: a box centred here")
    p.add_argument("--size", type=float, default=500, help="with --at: the box's width in metres")
    p.add_argument("--scale", type=float, default=1.0, help="terrain: metres between samples (a block)")
    p.add_argument("--name", help="file name in app/out/geo/")
    p.add_argument("--source", default="esri", help="pictures: a source from `geo sources`")
    p.add_argument("--zoom", type=int, default=18, help="pictures: tile zoom (18 is about 0.4 to 0.6 m a pixel)")
    p.add_argument("--path", help="pictures: a JSON list of [lat, lon] points; only tiles near it are fetched")
    p.add_argument("--buffer", type=float, default=60, help="pictures: metres either side of --path")
    p.add_argument("--frame", help="pictures: a frame JSON (lat0, lon0, scale, x0, z0, y0, base) to give tiles world boxes")
    p.add_argument("--online", action="store_true",
                   help="allow contacting the service (only with the person's go)")
    p = sub.add_parser("atlas", help="a hall high in the sky: the world as a relief map, a portal to every build "
                                     "and one back from each")
    p.add_argument("--skip", help="build numbers to leave out, comma-separated (cleared builds)")
    p = sub.add_parser("compass", help="give a player the atlas compass: it points at the sky atlas, right-click goes there")
    p.add_argument("names", nargs="*", help="instead, a compass for each of these builds (by name or #number)")
    p.add_argument("--skip", help="build numbers to leave out, comma-separated (cleared builds)")
    p.add_argument("--player")
    sub.add_parser("names", help="name the build under each player's crosshair, over the hotbar "
                                 "(runs until stopped: start it in the background)")
    p = sub.add_parser("pose", help="show a player's position and facing")
    p.add_argument("player", nargs="?")
    sub.add_parser("builds", help="list available builds and their parameters")

    def where(p, distance: int = 5) -> None:
        """The arguments that say where a build goes (see `placement`)."""
        p.add_argument("--distance", type=int, default=distance, help="blocks ahead of the player")
        p.add_argument("--look", action="store_true",
                       help="build where the player is looking (the empty cell in front of "
                            "the block under the crosshair) instead of --distance ahead")
        p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                       help="build at this exact spot (the build's 0 0 0)")
        p.add_argument("--facing", choices=[name for name, _ in FACINGS],
                       help="which way the build's forward points (default: where you face)")
        p.add_argument("--on", metavar="NAME",
                       help="build in the frame of an earlier build (same 0 0 0 and facing), "
                            "to add to it: see `bridge list`")
        p.add_argument("--player")
        p.add_argument("--say", help="what was asked, shown on the status bar")
        p.add_argument("--by", metavar="AGENT", help="the agent placing it, named in the build's credit book")
        p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                       help="build up layer by layer over this many seconds (for recording)")

    p = sub.add_parser("build", help="build a structure in front of a player")
    p.add_argument("name")
    p.add_argument("params", nargs="*", help="key=value overrides")
    p.add_argument("--preview", action="store_true", help="only outline the footprint")
    where(p)
    sub.add_parser("list", help="what has been built, newest last")
    p = sub.add_parser("undo", help="put back what a build replaced (default: the newest)")
    p.add_argument("name", nargs="?", help="a name or #id from `bridge list`")
    p.add_argument("--player")
    p = sub.add_parser("credits", help="place a build's credit lectern, replacing its earlier one")
    p.add_argument("name", help="the build's #number from `bridge list`")
    p.add_argument("--player", help="whose side of the build it goes on")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="put it here instead (a gate, a forecourt), with --facing")
    p.add_argument("--facing", choices=["north", "south", "east", "west"], default="south",
                   help="with --at: the side the reader stands on (default south)")
    p.add_argument("--crew", help="the agents who built it, comma separated, if the book should name them")
    p = sub.add_parser("column", help="what stands in columns of the world, top down (from the saved world)")
    p.add_argument("xz", nargs="+", type=int, metavar="X Z", help="one or more columns: X Z [X Z ...]")
    p.add_argument("--top", type=int, default=120, help="highest y (default 120)")
    p.add_argument("--bottom", type=int, default=50, help="lowest y (default 50)")
    p = sub.add_parser("go", help="teleport to a build from `bridge list`")
    p.add_argument("name", nargs="?", help="a name or #id (default: the newest)")
    p.add_argument("--player")
    p = sub.add_parser("again", help="build something from `bridge list` once more")
    p.add_argument("name", nargs="?", help="a name or #id (default: the newest)")
    where(p)
    p = sub.add_parser("survey", help="read the terrain in front of a player into out/")
    p.add_argument("--distance", type=int, default=10, help="blocks ahead of the player")
    p.add_argument("--width", type=int, default=48)
    p.add_argument("--depth", type=int, default=48)
    p.add_argument("--player")
    p.add_argument("--name", default="site", help="file name stem in out/")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="survey from this exact spot instead of in front of the player")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS], help="with --at (default south)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("status", help="show what a request is doing (beacon and boss bars)")
    p.add_argument("step", choices=["start", "agent", "at", "done", "fail", "end", "hired", "left", "stopped"],
                   help='start "<request>" | agent <name> "<doing>" (no text removes it) '
                        '| at X Y Z (move the beacon) | done ["<the answer, for chat>"] '
                        '| fail ["<why>"]')
    p.add_argument("text", nargs="*")
    p.add_argument("--player")
    p.add_argument("--force", action="store_true",
                   help="done/fail: close even though agents are still listed")
    p.add_argument("--doing", help="start: what Claude itself is doing, on a bar of its own")
    p.add_argument("--eta", type=float, metavar="MINUTES",
                   help="start/agent: a guess at how long this step takes; the bar counts down")
    p.add_argument("--distance", type=int, help="start: put the beacon this far ahead")
    p.add_argument("--look", action="store_true", help="start: ... where the player looks")
    p.add_argument("--on", metavar="NAME", help="start: ... at an earlier build")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"), help="start: ... here")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS])
    sub.add_parser("heard", help="(prompt hook) show the request in the game at once")
    p = sub.add_parser("chain", help="(fast path) run a chain of steps with a chime after each")
    p.add_argument("name")
    p.add_argument("spot", nargs=3, type=int)
    p.add_argument("player")
    sub.add_parser("play", help="start everything that isn't running and say how to join (\"let's rock\")")
    p = sub.add_parser("web", help="a page on the home Wi-Fi for speaking requests from a phone")
    p.add_argument("--port", type=int, default=8765)
    p = sub.add_parser("setup", help="first run: make .env with a generated RCON password")
    p.add_argument("--live", action="store_true",
                   help="also install the live-connection client (mcpq) into app/.deps")
    p.add_argument("--language", metavar="LANGUAGE",
                   help="only requests in this language are done, for learning it (spanish, french...), or off")
    p = sub.add_parser("spec", help="build a box spec (lines or JSON) in front of a player")
    p.add_argument("file", help="a spec file, or - to read it from stdin")
    where(p)
    p = sub.add_parser("export", help="save a box of the world to builds/<name>.nbt")
    p.add_argument("name", type=name_arg)
    p.add_argument("corner1", nargs=3, type=int, metavar=("X1", "Y1", "Z1"))
    p.add_argument("corner2", nargs=3, type=int, metavar=("X2", "Y2", "Z2"))
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("place", help="place builds/<name>.nbt with its low corner at X Y Z")
    p.add_argument("name", type=name_arg)
    p.add_argument("position", nargs=3, type=int, metavar=("X", "Y", "Z"))
    p = sub.add_parser("world", help="world versions: list, new <name>, load <name>, save")
    p.add_argument("step", nargs="?", default="list", choices=["list", "new", "load", "save"])
    p.add_argument("name", nargs="?", help="new/load: v3 or world-v3")
    p.add_argument("--as", dest="as_name", metavar="NAME",
                   help="save: the archive's name (default: the active world's)")
    p = sub.add_parser("mural", help="reproduce a picture in blocks, one block a pixel")
    p.add_argument("image", help="a picture file (jpg, png, ...)")
    p.add_argument("--width", type=int, default=96, help="blocks wide (default 96)")
    p.add_argument("--height", type=int, help="blocks high (default: keep the picture's shape)")
    p.add_argument("--up", type=int, default=1, help="bottom row this far above the ground")
    p.add_argument("--back", help="a backing block behind the picture, e.g. smooth_quartz")
    p.add_argument("--no-dither", action="store_true", help="flat colour areas, fewer commands")
    p.add_argument("--name", help="the build's name (default: the file's name)")
    p.add_argument("--preview-only", action="store_true", help="write the preview, build nothing")
    where(p, distance=20)
    p = sub.add_parser("cube", help="write what a cube holds now as a grid, to edit and put back")
    p.add_argument("--at", nargs=3, type=int, required=True, metavar=("X", "Y", "Z"),
                   help="the cube's near edge, middle, bottom")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS], default="south")
    p.add_argument("--size", nargs=3, type=int, required=True, metavar=("W", "H", "D"))
    p.add_argument("--name", default="site", help="file name: app/out/<name>.grid.json")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing")
    p = sub.add_parser("put", help="place a cube of blocks: a builder's .grid.json or a .nbt")
    p.add_argument("files", nargs="+", metavar="file",
                   help="app/builds/<name>/<name>.grid.json, or a structure .nbt; several (a build's passes) "
                        "all go at the first one's spot, in order")
    p.add_argument("--name", help="the build's name (default: the file's)")
    where(p, distance=None)  # default: the grid's own origin; --look, --at, --distance or --on to move it
    p = sub.add_parser("compare", help="check a grid or .nbt against the world, cell by cell")
    p.add_argument("file", help="the .grid.json or .nbt that was put")
    p.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                   help="where it was put (default: the grid's own origin, or the build list's entry for a saved .nbt)")
    p.add_argument("--facing", choices=[name for name, _ in FACINGS])
    p.add_argument("--on", metavar="NAME", help="in the frame of this build from `bridge list`")
    p.add_argument("--name", help="the build's name (default: the file's)")
    p.add_argument("--show", type=int, default=12, help="kinds of difference listed (default 12)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing (edits made in the game)")
    p = sub.add_parser("lego", help="a LEGO model: check a .brick file, write its LDraw model, parts lists and pictures")
    p.add_argument("file", nargs="?", help="a .brick file (a model in parts); or a Minecraft grid or .nbt to convert")
    p.add_argument("--build", metavar="#N", help="a build from `bridge list`, read from the world")
    p.add_argument("--box", nargs=6, type=int, metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
                   help="a box of the world")
    p.add_argument("--scale", choices=["brick", "cube"], default="brick",
                   help="converting: a block is a 1x1 brick (a fifth taller), or cube: 2x2 studs, true to shape")
    p.add_argument("--hollow", action="store_true",
                   help="leave out cells hidden on every side: fewer parts, but roofs may lose their support")
    p.add_argument("--no-base", action="store_true", help="no layer of plates under the bottom to hold it together")
    p.add_argument("--name", help="the model's name (default: the file's or the build's)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing (edits made in the game)")
    p = sub.add_parser("glb", help="save a build as a 3D model (.glb) for Blender, viewers and game engines")
    p.add_argument("file", nargs="?", help="a grid or .nbt file")
    p.add_argument("--build", metavar="#N", help="a build from `bridge list`, read from the world")
    p.add_argument("--box", nargs=6, type=int, metavar=("X1", "Y1", "Z1", "X2", "Y2", "Z2"),
                   help="a box of the world")
    p.add_argument("--name", help="the model's name (default: the file's or the build's)")
    p.add_argument("--flush", action="store_true",
                   help="save the world first even if the bridge changed nothing (edits made in the game)")
    p = sub.add_parser("import", help="turn a 3D model (.glb or .gltf, such as a phone scan) into builds/<name>.nbt")
    p.add_argument("file", help="a .glb, or a .gltf with its files")
    size = p.add_mutually_exclusive_group()
    size.add_argument("--size", type=int, default=64, help="blocks along the longest side (default 64)")
    size.add_argument("--scale", type=float, help="blocks a metre instead (1: a scan at its real size)")
    fill = p.add_mutually_exclusive_group()
    fill.add_argument("--solid", action="store_true", help="fill what the shell encloses")
    fill.add_argument("--relief", action="store_true",
                   help="an open scan (a wall, a room) as a solid panel: each row filled from its front to the back")
    p.add_argument("--turn", default="auto", help="degrees to turn it about the vertical; auto squares it with the blocks")
    p.add_argument("--name", help="the build's name (default: the file's)")
    p = sub.add_parser("saved", help="find a saved build by what was asked for, as one put command")
    p.add_argument("request", nargs="*", help='e.g. "Bob the Drag Queen"; none lists every saved build')
    p = sub.add_parser("stats", help="collect Claude Code's session statistics into logs/")
    p.add_argument("step", choices=["collect", "worlds"])
    p = sub.add_parser("report", help="write a report from logs/ (requests, time, tokens, builds)")
    p.add_argument("--days", type=float, default=7, help="how far back (default 7)")
    p.add_argument("--since", help="from this date (YYYY-MM-DD) instead of --days")
    p.add_argument("--json", action="store_true", help="also write the data as JSON")
    sub.add_parser("logs", help="copy the server's log into app/logs/minecraft/, addresses removed")
    p = sub.add_parser("log", help="(scripts) add an event to logs/events.jsonl")
    p.add_argument("kind")
    p.add_argument("fields", nargs="*", help="key=value")
    p = sub.add_parser("run", help="run a generated file of fill/setblock commands")
    p.add_argument("file")
    p.add_argument("--dry-run", action="store_true", help="check the file, send nothing")
    p.add_argument("--player", help="who the status beacon appears next to")
    p.add_argument("--say", help="what was asked, shown on the status bar")
    p.add_argument("--pace", type=float, default=0, metavar="SECONDS",
                   help="build up layer by layer over this many seconds (for recording)")
    args = parser.parse_args()
    if getattr(args, "image", None):
        args.image = str(Path(args.image).resolve())
    if getattr(args, "file", "-") not in ("-", None):
        args.file = str(Path(args.file).resolve())  # before leaving START
    if getattr(args, "files", None):
        args.files = [str(Path(f).resolve()) for f in args.files]
    os.chdir(APP)

    dispatch(args)


if __name__ == "__main__":
    main()
