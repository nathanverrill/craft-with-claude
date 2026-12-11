"""Show what a request is doing in the world: a beacon and boss bars.

Each request has a boss bar, "Claude: " and the player's own words (24 characters at
most), filling as the estimate runs down; the newest is on top. Under it, each agent at
work on it has a bar of its own saying what it does in three words at most. A
beacon on an iron base floats a few blocks over the middle of the build, in
empty cells only, and follows it as it grows; its glass is yellow while
working, green when done, red on failure. When the request ends, one line in
chat and a sound say so, and everything else is removed. Beacons and boss bars
are vanilla, so they show on Bedrock through Geyser.

`bridge status start` opens a request, later commands join it through
out/status/<run>.json, and `bridge status done` closes it. Commands are never
counted on screen.

Each Claude Code run (this session, or a `claude -p` started by the phone page)
has a status of its own: its own bars, beacon and file, so one run's turn
ending closes only its own. A run is the nearest `claude` process above the
command, or CRAFT_RUN_ID when set. A sidebar lists every open request with its
progress, and the person who asked sees each step on their action bar.

On screen there is little: the request's bar, one short bar per agent, and at the
end a line over the hotbar for the asker. Nothing large in the middle of the
screen and no sidebar (the bars already say it all).
"""

import contextlib
import fcntl
import json
import os
import re
import secrets
import subprocess
import time
from functools import cache
from pathlib import Path

from .settings import number

BAR = "craft:build"  # the shared run's main bar; another run's is craft:<run>_build
RUNS = Path("out/status")  # one file per Claude Code run with a request open
SHARED = "shared"  # the run when no `claude` process is found (a plain shell, tests)
SHOW_DONE = 4  # BRIDGE_SHOW_DONE: seconds the finished state stays up
PREFIX = "Claude: "  # every request bar starts with who is doing it
COORDS = re.compile(r"-?\d+")
LIFT = 0  # BRIDGE_BEACON_LIFT: blocks of air under the beacon's base; 0 sits it on the surface, in view
MAX_Y = 319
LOCK = Path("out/status.lock")
SOUNDS = {False: ("block.note_block.chime", 1.5), True: ("block.note_block.bass", 0.6)}
SIDEBAR = "cwc"  # the scoreboard objective that once listed open requests (taken down if seen)
PLAYER = re.compile(r"\.?[A-Za-z0-9_]{1,32}")  # a name safe to put in a command
MAX_STEPS = 12  # steps a request keeps (for the phone page)
BAR_CHARS = 24  # BRIDGE_BAR_CHARS: characters of the request on its bar
HOTBAR_CHARS = 90  # the finish line over the asker's hotbar
AGENT_MARK = "» "  # an agent's bar starts with this, under its request's bar
AGENT_STYLE = "notched_10"  # and looks lighter than a request's plain bar
STEP_WORDS = 3  # words in an agent's step on its bar
REQUEST_KEPT = 300  # characters of a request kept (logs, credits); the bar shows what fits
PARTICLE_GAP = 1.0  # seconds between particle commands while blocks go in


def processes(ps=subprocess.run) -> dict[int, tuple[int, str]]:
    """pid -> (parent pid, command name) of every process, from one `ps`."""
    try:
        out = ps(["ps", "-A", "-o", "pid=,ppid=,comm="], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    table = {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit():
            table[int(parts[0])] = (int(parts[1]), parts[2].strip())
    return table


def claude_above(pid: int, table: dict) -> int | None:
    """The nearest process at or above `pid` whose command is `claude`."""
    seen = set()
    while pid > 1 and pid in table and pid not in seen:
        seen.add(pid)
        parent, comm = table[pid]
        if Path(comm).name == "claude":
            return pid
        pid = parent
    return None


@cache
def owner() -> int | None:
    """The Claude Code process this command runs under (hooks and Bash commands
    both descend from it), or None."""
    return claude_above(os.getppid(), processes())


def run_key() -> str:
    """Which run this command belongs to: CRAFT_RUN_ID if set, else its `claude`
    process, else the one shared run. Only [a-z0-9_] so it fits in a bar's id."""
    given = re.sub(r"[^a-z0-9_]+", "_", os.environ.get("CRAFT_RUN_ID", "").lower()).strip("_")[:32]
    if given:
        return given
    pid = owner()
    return f"pid{pid}" if pid else SHARED


def state_path(key: str | None = None) -> Path:
    return RUNS / f"{key or run_key()}.json"


def alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except (PermissionError, ValueError, TypeError, OverflowError):
        return True
    return True


def open_runs(runs: Path | None = None) -> dict[str, dict]:
    """Every run's saved status, by run key."""
    runs, out = runs or RUNS, {}
    for path in sorted(runs.glob("*.json")) if runs.is_dir() else []:
        try:
            out[path.stem] = json.loads(path.read_text())
        except (OSError, ValueError):
            pass
    return out


def prune(rcon, runs: Path | None = None) -> list[str]:
    """Take down the status of every run whose `claude` process has gone (its
    bars, beacon and sidebar line would otherwise stay up for good). Call it
    holding the lock. Returns the keys taken down."""
    runs, gone = runs or RUNS, []
    for key, data in open_runs(runs).items():
        if data.get("pid") and not alive(data["pid"]):
            path = runs / f"{key}.json"
            path.unlink(missing_ok=True)
            try:
                Status.load(rcon, data, key).dismiss()
            except (KeyError, TypeError, ValueError):
                pass
            gone.append(key)
    return gone


def particles_on() -> bool:
    return os.environ.get("BRIDGE_PARTICLES", "on").strip().lower() not in ("0", "off", "false", "no")


def particle_over(site, name: str, count: int, speed: float = 0.0, spread: int = 8) -> str:
    """One `particle` command spread over a box (at most `spread` blocks out from its middle)."""
    (x1, y1, z1), (x2, y2, z2) = site
    dx, dy, dz = (min(spread, (b - a + 1) / 4) for a, b in ((x1, x2), (y1, y2), (z1, z2)))
    return (f"particle minecraft:{name} {(x1 + x2 + 1) / 2} {(y1 + y2 + 1) / 2} {(z1 + z2 + 1) / 2} "
            f"{dx} {dy} {dz} {speed} {count} normal")


HELD: list = []  # lock files this process holds open; a forked child lets go of them


@contextlib.contextmanager
def locked(path: Path = LOCK):
    """One bridge command at a time reads, changes and saves the shared
    request, so agents working side by side don't lose each other's bars."""
    path.parent.mkdir(exist_ok=True)
    with open(path, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        HELD.append(fh)
        try:
            yield
        finally:
            HELD.remove(fh)


def in_background() -> bool:
    """Fork. Returns False in the caller and True in a child cut loose from
    the terminal, which must end with os._exit."""
    if os.fork():
        return False
    # A child shares its parent's open lock: left open, a long-lived child (the
    # ticker) would hold every other bridge command off until it ended.
    for fh in HELD:
        fh.close()
    HELD.clear()
    os.setsid()
    null = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)
    return True


LINGER = Path("out/markers.json")  # beacons still standing after their command returned


def _lingering(path: Path = LINGER) -> dict:
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in saved.items() if v["until"] > time.time()}


# Outcome bars as older bridges named them on screen ("... #2b6e - done"), still found
# so one left up by them comes down too.
DONE_BAR = re.compile(r"\[" + re.escape(PREFIX) + r".*? #([0-9a-f]{4}) - (?:done|failed)\]")
SHOWN = Path("out/done_bars.json")  # every outcome bar put up and not yet known to be down


def done_bar(request_id: str) -> str:
    """The id of a request's outcome bar. It carries the request's id (kept in the logs,
    not on screen), so a bar whose remover never ran can still be found and taken down."""
    return f"craft:done_{request_id}"


def _shown(path: Path) -> list[str]:
    try:
        return [str(i) for i in json.loads(path.read_text())]
    except (OSError, ValueError, TypeError):
        return []


def note_shown(request_id: str, path: Path | None = None) -> None:
    """Record an outcome bar as put up, so a sweep can find it if its remover never runs."""
    path = path or SHOWN
    ids = _shown(path)
    if request_id not in ids:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps((ids + [request_id])[-200:]))


def clear_stale_done(rcon, linger: Path = LINGER, shown: Path | None = None) -> list[str]:
    """Take down every outcome bar no longer meant to be showing (its command was
    killed, or the machine slept, before it could). Returns the ids removed."""
    shown = shown or SHOWN
    showing = {str(v.get("bar")) for v in _lingering(linger).values()}
    recorded = _shown(shown)
    seen = recorded + [i for i in DONE_BAR.findall(rcon.command("bossbar list")) if i not in recorded]
    stale = [i for i in seen if i not in showing]
    for request_id in stale:
        rcon.command(f"bossbar remove {done_bar(request_id)}")
    if recorded:
        shown.write_text(json.dumps([i for i in recorded if i in showing]))
    return stale


def standing_markers(runs: Path | None = None, linger: Path = LINGER) -> set:
    """Cells that hold a beacon of ours right now, any run's. They were air before it
    (the beacon only takes air), which is what an undo snapshot must record."""
    cells = {tuple(c) for v in _lingering(linger).values() for c in v["cells"]}
    for data in open_runs(runs).values():
        try:
            cells |= {(x, y, z) for x, y, z, _ in data["placed"]}
            for other in data.get("beacons", {}).values():
                cells |= {(x, y, z) for x, y, z, _ in other["placed"]}
        except (KeyError, TypeError, ValueError):
            pass
    return cells


THINKING = "thinking"  # what the claude bar says until Claude says otherwise
TICK = 1.5  # seconds between moves of the claude bar
VERBS = ["Gallivanting", "Pondering", "Noodling", "Percolating", "Conjuring", "Tinkering",
         "Scheming", "Moseying", "Whittling", "Daydreaming", "Brewing", "Doodling",
         "Rummaging", "Finagling", "Mulling", "Puttering", "Concocting", "Wrangling",
         "Simmering", "Cogitating", "Sketching", "Hatching", "Marinating", "Spelunking",
         "Phoebeing"]


def tick_text(doing: str, n: int) -> str:
    """Claude's step on the request's bar at tick `n`: it keeps moving so nobody
    thinks it hung. While only thinking, a new verb every few ticks; otherwise what
    Claude is doing. Either way the dots grow and start over."""
    words = VERBS[n // 3 % len(VERBS)] if doing == THINKING else doing
    return words + "." * (n % 3 + 1)


def main_title(request: str) -> str:
    """A request's bar: "Claude: " and the player's words, at most BRIDGE_BAR_CHARS (24)
    of them. Claude's own steps are not shown (its builders' bars say what is going on),
    and the request's id is kept in the logs."""
    return PREFIX + fit(request, number("BRIDGE_BAR_CHARS", BAR_CHARS, 10))


def agent_text(name: str, step: str) -> str:
    """An agent's bar, under its request's: "» rage: laying the floor"."""
    return f"{AGENT_MARK}{name}: {step}"


def bar_order(main: str, request: str, bars: dict, owners: dict, agents, tag: str) -> list[str]:
    """Top to bottom: the newest request's bar and its agents' bars, then each earlier
    request's bar with its agents', newest first."""
    def under(req):
        return [f"craft:{tag}agent_{a}" for a in agents if a != "claude" and owners.get(a, request) == req]
    order = [main] + under(request)
    for req in reversed(list(bars)):
        order += [bars[req]] + under(req)
    known = {owners.get(a, request) for a in agents} - {request} - set(bars)
    for req in known:  # an agent whose request has no bar of its own: under the newest
        order += under(req)
    return order


def overall(etas: dict, now: float) -> int | None:
    """How full the request's bar is: Claude's estimate when it gave one, else the
    furthest-along builder's, else None (left as it is)."""
    if "claude" in etas:
        return eta_text("", etas["claude"], now)[1]
    if etas:
        return max(eta_text("", eta, now)[1] for eta in etas.values())
    return None


def eta_text(doing: str, eta, now: float) -> tuple[str, int]:
    """What an agent's bar says and how full it is, given its estimate
    [started, expected end]: "(4 min)", "(1 min)", then "(late)"."""
    began, due = eta
    left = due - now
    if left > 90:
        words = f"{round(left / 60)} min"
    elif left > 0:
        words = "1 min"
    else:
        words = "late"
    done = (now - began) / max(1.0, due - began)
    return f"{doing} ({words})", max(2, min(100, int(done * 100)))


def bar_tag(key: str) -> str:
    """What a run puts in its bars' ids: nothing for the shared run, so a
    single run keeps the ids it always had."""
    return "" if key == SHARED else f"{key}_"


def run_ticker(rcon, runs: Path | None = None, limit: float = 3600) -> None:
    """Keep every run's bars alive until no request is open (or `limit` seconds):
    each claude bar keeps moving, bars with an estimate count down, anyone who
    joined since the bars were made gets to see them too, and the sidebar's
    scores follow the estimates. Runs whose `claude` process has gone are taken down."""
    n, end = 0, time.time() + limit
    while time.time() < end:
        if n % 20 == 0:
            with locked():
                prune(rcon, runs)
        saved_runs = open_runs(runs)
        if not saved_runs:
            return  # every request is closed
        for key, saved in saved_runs.items():
            try:
                _tick(rcon, key, saved, n)
            except (KeyError, TypeError, ValueError):
                continue
        n += 1
        time.sleep(TICK)


IDLE_EVERY = 3  # ticks between the beacon's shimmer (about 4.5 s)


def idle_shimmer(placed) -> str:
    """A slow shimmer rising from the beacon while a request is open, so the site
    shows work is going on even while agents are still designing: one particle
    command, over the top of the beacon's cells."""
    x = sum(c[0] for c in placed) / len(placed) + 0.5
    z = sum(c[2] for c in placed) / len(placed) + 0.5
    y = max(c[1] for c in placed) + 1.5
    return f"particle minecraft:end_rod {x:.1f} {y:.1f} {z:.1f} 0.6 0.8 0.6 0.02 5 normal"


def _tick(rcon, key: str, saved: dict, n: int) -> None:
    """One tick of one run's bars."""
    agents, etas, tag = saved["agents"], saved.get("etas", {}), bar_tag(key)
    now = time.time()
    owners, bars, request = saved.get("owners", {}), saved.get("bars", {}), saved.get("request", "")
    mine = {a: e for a, e in etas.items() if a == "claude" or owners.get(a, request) == request}
    value = overall(mine, now)
    if value is not None:
        rcon.command(f"bossbar set craft:{tag}build value {value}")
    for req, bar in bars.items():  # each earlier request fills with its own builders' estimates
        value = overall({a: e for a, e in etas.items() if a != "claude" and owners.get(a) == req}, now)
        if value is not None:
            rcon.command(f"bossbar set {bar} value {value}")
    for name, doing in agents.items():
        if name == "claude":
            continue
        bar = f"craft:{tag}agent_{name}"
        if name in etas:
            text, value = eta_text(doing, etas[name], now)
            text = agent_text(name, text) + "." * (n % 3 + 1)
        else:
            text, value = agent_text(name, doing) + "." * (n % 3 + 1), 100
        rcon.command(f"bossbar set {bar} name {_name(text)}")
        rcon.command(f"bossbar set {bar} value {value}")
    for beacon in saved.get("beacons", {}).values():
        if n % IDLE_EVERY == 0 and beacon.get("placed") and particles_on():
            rcon.command(idle_shimmer(beacon["placed"]))
    if n % IDLE_EVERY == 0 and saved.get("placed") and particles_on():
        rcon.command(idle_shimmer(saved["placed"]))
    if n % 4 == 0:  # a bar only shows to those online when it was last given players, in order
        for bar in saved.get("order") or [f"craft:{tag}build"]:
            rcon.command(f"bossbar set {bar} players @a")


def agent_id(name: str) -> str:
    """An agent's name as its bar can hold it: "synn0-deep" or "Synn0 Deep" is synn0_deep."""
    return re.sub(r"[^a-z0-9_]+", "_", name.lower()).strip("_")[:32] or "agent"
AGENT_COLORS = ["blue", "purple", "pink", "white", "green"]


FAIL_TAG = "craft_fail"
SHOW_FAILED = 15  # BRIDGE_SHOW_FAILED: seconds a failure stays up, so it is noticed


def lift() -> int:
    return number("BRIDGE_BEACON_LIFT", LIFT, 0)


def shown_for(failed: bool) -> float:
    """Seconds the end of a request stays up."""
    return (number("BRIDGE_SHOW_FAILED", SHOW_FAILED, 0) if failed
            else number("BRIDGE_SHOW_DONE", SHOW_DONE, 0))


def _floating(text: dict) -> str:
    return ("armor_stand ~ ~ ~ {Invisible:1b,Marker:1b,NoGravity:1b,Invulnerable:1b,"
            f"CustomNameVisible:1b,Tags:[\"{FAIL_TAG}\"],CustomName:{json.dumps(text)}}}")


def alert(rcon, note: str = "", where=None) -> None:
    """A failure in the world: a red "!" floating over the red beacon, with the reason just
    under it (name tags, which Java and Bedrock both show). With no beacon, it floats a few
    blocks in front of each player instead."""
    note = clean(note or "it did not work", 90)
    lines = [({"text": "!", "color": "red", "bold": True}, 0.45), ({"text": note, "color": "red"}, 0.0)]
    for text, up in lines:
        if where:
            x, y, z = where
            rcon.command(f"execute positioned {x + 0.5} {y + up} {z + 0.5} run summon " + _floating(text))
        else:
            rcon.command(f"execute as @a at @s positioned ^ ^{1.2 + up} ^4 run summon " + _floating(text))


def clear_alerts(rcon) -> None:
    rcon.command(f"kill @e[type=armor_stand,tag={FAIL_TAG}]")


def clean(text: str, limit: int = 70) -> str:
    """One short line, safe to put in a boss bar."""
    return " ".join(text.split())[:limit]


def brief(step: str, words: int = STEP_WORDS) -> str:
    """A step as an agent's bar shows it: its first few words."""
    return " ".join(step.split()[:words])


def fit(text: str, room: int) -> str:
    """As much of `text` as `room` characters hold, cut at a word with "..." if cut."""
    text = " ".join(text.split())
    if len(text) <= room:
        return text
    cut = text[:max(1, room - 3)]
    return (cut.rsplit(" ", 1)[0] if " " in cut else cut) + "..."


def site_of(cmds: list[str]):
    """Lowest and highest corner (x, y, z) of every fill/setblock in `cmds`."""
    points = []
    for cmd in cmds:
        parts = cmd.split()
        if parts and parts[0] in ("fill", "setblock"):
            n = 6 if parts[0] == "fill" else 3
            nums = [int(v) for v in parts[1:1 + n] if COORDS.fullmatch(v)]
            if len(nums) == n:
                points += [nums[:3], nums[-3:]]
    if not points:
        return None
    return tuple(map(min, *points)), tuple(map(max, *points))


def marker_over(site, top: int | None = None) -> tuple[int, int, int]:
    """Where the beacon base is centred: over the middle of the build,
    resting on `top`, the highest block in that column (the ground, or the
    build where it stands taller), so it is in view where the work is, never
    inside a tall build or down in a cave. Without `top`, on top of the
    build's box. BRIDGE_BEACON_LIFT raises it off the surface."""
    (x1, y1, z1), (x2, y2, z2) = site
    y = (top if top is not None else y2) + 1 + lift()
    return (x1 + x2) // 2, min(y, MAX_Y - 2), (z1 + z2) // 2


def union(a, b):
    """The box that holds both sites (either may be None)."""
    if not a or not b:
        return a or b
    return tuple(map(min, a[0], b[0])), tuple(map(max, a[1], b[1]))


def _name(text: str) -> str:
    return json.dumps({"text": clean(text, 2 * BAR_CHARS)})


def hide_sidebar(rcon, line: str, key: str, runs: Path | None = None) -> None:
    """Take a request's line off the sidebar, and the sidebar itself once no
    other run has a request open. Requests are no longer listed there; this tidies
    away one left by an older bridge."""
    rcon.command(f"scoreboard players reset {line} {SIDEBAR}")
    if not any(k != key and data.get("line") for k, data in open_runs(runs).items()):
        rcon.command(f"scoreboard objectives remove {SIDEBAR}")


class Status:
    """A request's beacon and bars. Use as a context manager for one command,
    or start()/finish() by hand (see `bridge status`)."""

    detach = False  # the CLI sets this: finish() returns at once, a child tidies up

    def __init__(self, rcon, request: str, origin, own: bool = True, key: str | None = None):
        self.rcon, self.request = rcon, clean(request, REQUEST_KEPT)
        self.key = key or run_key()  # which Claude Code run this status belongs to
        self.player = ""  # who asked: their action bar shows each step, and they get the finish
        self.id = secrets.token_hex(2)  # on the bar, in the server log and in the bridge's logs
        self.origin, self.own = tuple(origin), own  # origin: centre of the iron base
        self.agents: dict[str, str] = {}
        self.owners: dict[str, str] = {}  # agent -> the request it is working on
        self.runs: dict[str, str] = {}  # a subagent's id (from the hooks) -> its bar's name
        self.etas: dict[str, list[float]] = {}  # agent -> [started, expected end]
        self.total, self.step, self.failed = 0, 1, False
        self.located = False  # True once the beacon stands at the build's site
        self.site = None  # the box holding everything this request has built so far
        # Several builds can run at once under one open status: each is recorded and
        # marked on its own, keyed by what was asked for it (`--say`).
        self.entries: dict[str, int] = {}  # what was asked -> its ledger entry
        self.sites: dict[str, tuple] = {}  # what was asked -> the box built for it
        self.note = ""  # on failure: why, for the line in chat
        self.placed: dict[tuple[int, int, int], str] = {}  # cells we took, and their block
        # Each earlier request still being built keeps its own beacon at its own build:
        # request -> {"origin": [x, y, z], "placed": [[x, y, z, block], ...]}. The fields
        # above are the beacon of the request the bar names now.
        self.beacons: dict[str, dict] = {}
        self.bars: dict[str, str] = {}  # each earlier request still being built -> its own bar
        self.steps: list[str] = []  # what it has done so far, newest last
        self.line = ""  # its holder on the sidebar, once shown
        self.batch = None  # the box the blocks going in now fill, for particles
        self.asked = ""  # the prompt as it was heard, before any translation (for the credit book)
        self.plan = ""  # Claude's words for it (`status start`), in English; the bar keeps the heard ones
        self.crew: list[str] = []  # every helper agent that worked on it (for the credit book)
        self.blocks = 0  # blocks it has placed, at most
        self.began = time.time()
        self.puffed, self.puffs = 0.0, 0  # when particles were last sent, and how many times

    @property
    def bar(self) -> str:
        return f"craft:{bar_tag(self.key)}build"

    def agent_bar(self, name: str) -> str:
        return f"craft:{bar_tag(self.key)}agent_{name}"

    @property
    def helpers(self) -> set[str]:
        """The agents at work other than Claude itself."""
        return set(self.agents) - {"claude"}

    # -- blocks -----------------------------------------------------------
    def _marker(self, origin=None) -> dict[tuple[int, int, int], str]:
        x, y, z = origin or self.origin
        cells = {(x + dx, y, z + dz): "iron_block" for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
        cells[x, y + 1, z] = "beacon"
        cells[x, y + 2, z] = "yellow_stained_glass"
        return cells

    def _place_marker(self) -> None:
        self.placed.update(self._put_marker(self.origin))

    def _put_marker(self, origin) -> dict:
        placed = {}
        for (cx, cy, cz), block in self._marker(origin).items():
            # Only empty cells: the beacon must never replace part of the world.
            if self.rcon.command(f"execute if block {cx} {cy} {cz} air").startswith("Test passed"):
                self.rcon.command(f"setblock {cx} {cy} {cz} {block}")
                placed[cx, cy, cz] = block
        return placed

    def _take_marker(self, placed: dict) -> None:
        for (x, y, z), block in placed.items():
            # Only what we put there: a later build may have used the cell since.
            self.rcon.command(f"fill {x} {y} {z} {x} {y} {z} air replace {block}")

    def _remove_marker(self) -> None:
        self._take_marker(self.placed)
        self.placed.clear()

    # -- one beacon per request ---------------------------------------------
    def _switch(self, request: str) -> None:
        """The bar moves on to `request`: the current request's beacon stays standing
        at its build (kept in `beacons`), and `request`'s own beacon, if it has one,
        becomes the current one."""
        if request == self.request:
            return
        # The bar that named the current request goes on naming the new one, so the
        # current request gets a bar of its own (and `request` gives its own up).
        if any(self.owners.get(a) == self.request for a in self.helpers):
            bar = f"craft:{bar_tag(self.key)}req_{secrets.token_hex(3)}"
            self._add_bar(bar, main_title(self.request), "yellow", "progress")
            self.bars[self.request] = bar
        if request in self.bars:
            self.rcon.command(f"bossbar remove {self.bars.pop(request)}")
        if self.placed:
            self.beacons[self.request] = {"origin": list(self.origin),
                                          "placed": [[*c, b] for c, b in self.placed.items()]}
        self.placed = {}
        mine = self.beacons.pop(request, None)
        if mine:
            self.origin, self.located = tuple(mine["origin"]), True
            self.placed = {(x, y, z): b for x, y, z, b in mine["placed"]}
        else:
            self.located = False

    def _cover_other(self, request: str, box, top) -> None:
        """Keep an earlier request's beacon over its own build as that build grows."""
        old = self.beacons.get(request)
        over = marker_over(box, top)
        if old and tuple(old["origin"]) == over and old["placed"]:
            return
        if old:
            self._take_marker({(x, y, z): b for x, y, z, b in old["placed"]})
        self.beacons[request] = {"origin": list(over),
                                 "placed": [[*c, b] for c, b in self._put_marker(over).items()]}

    def retire(self, request: str, failed: bool = False) -> None:
        """An earlier request's last builder has finished: its beacon turns green (red
        on failure) for a few seconds and comes down, with its bar, while the others carry on."""
        old = self.beacons.pop(request, None) or {"origin": [0, 0, 0], "placed": []}
        bar = self.bars.pop(request, None)
        if not old["placed"] and not bar:
            return
        if bar:
            outcome = "failed" if failed else "done"
            self.rcon.command(f"bossbar set {bar} name {_name(main_title(request) + ' - ' + outcome)}")
            self.rcon.command(f"bossbar set {bar} color {'red' if failed else 'green'}")
            self.rcon.command(f"bossbar set {bar} value {0 if failed else 100}")
        placed = {(x, y, z): b for x, y, z, b in old["placed"]}
        x, y, z = old["origin"]
        if (x, y + 2, z) in placed:
            glass = "red_stained_glass" if failed else "green_stained_glass"
            self.rcon.command(f"setblock {x} {y + 2} {z} {glass}")
            placed[x, y + 2, z] = glass
        tag = f"{os.getpid()}_{secrets.token_hex(2)}"
        saved = _lingering()
        saved[tag] = {"cells": [list(c) for c in placed], "until": time.time() + shown_for(failed) + 2,
                      "bars": [bar] if bar else []}
        LINGER.parent.mkdir(exist_ok=True)
        LINGER.write_text(json.dumps(saved))
        if not in_background():
            return
        try:
            time.sleep(shown_for(failed))
            self._take_marker(placed)
            if bar:
                self.rcon.command(f"bossbar remove {bar}")
            saved = _lingering()
            saved.pop(tag, None)
            LINGER.write_text(json.dumps(saved))
        finally:
            os._exit(0)

    def move(self, origin) -> None:
        """Take the beacon to the build's site."""
        self._remove_marker()
        self.origin, self.located = tuple(origin), True
        self._place_marker()

    def cover(self, site, key: str | None = None, ground=None, request: str | None = None) -> None:
        """Keep the beacon over the build now growing: as its later steps build
        wider or taller, it moves to stay centred above them. `key` names the
        build, so builds running at once each keep their own box. `ground`
        (x, z) -> y gives the highest block in a column; the beacon is taken
        down first so it does not count itself. `request` is the request the build
        belongs to (its builder's): an earlier one moves its own beacon, not this one."""
        key = key or self.request
        box = self.sites[key] = union(self.sites.get(key), site)
        if request and request != self.request:
            top = None
            if ground is not None:
                old = self.beacons.pop(request, None)  # down first, so it does not count itself
                if old:
                    self._take_marker({(x, y, z): b for x, y, z, b in old["placed"]})
                (x1, _, z1), (x2, _, z2) = box
                try:
                    top = ground((x1 + x2) // 2, (z1 + z2) // 2)
                except Exception:  # noqa: BLE001  (no answer: fall back to the box)
                    top = None
            self._cover_other(request, box, top)
            return
        self.site = union(self.site, site)
        if ground is None:
            over = marker_over(box)
            if over != self.origin or not self.placed:
                self.move(over)
            return
        self._remove_marker()
        (x1, _, z1), (x2, _, z2) = box
        try:
            top = ground((x1 + x2) // 2, (z1 + z2) // 2)
        except Exception:  # noqa: BLE001  (no answer: fall back to the box)
            top = None
        self.move(marker_over(box, top))

    def _beam(self, glass: str) -> None:
        x, y, z = self.origin
        if (x, y + 2, z) in self.placed:
            self.rcon.command(f"setblock {x} {y + 2} {z} {glass}")
            self.placed[x, y + 2, z] = glass

    # -- bars -------------------------------------------------------------
    def _add_bar(self, bar: str, text: str, color: str, style: str) -> None:
        self.rcon.command(f"bossbar remove {bar}")  # a leftover from an aborted run
        for cmd in (f"bossbar add {bar} {_name(text)}", f"bossbar set {bar} color {color}",
                    f"bossbar set {bar} style {style}", f"bossbar set {bar} max 100",
                    f"bossbar set {bar} players @a"):
            self.rcon.command(cmd)

    def order(self) -> list[str]:
        return bar_order(self.bar, self.request, self.bars, self.owners, self.agents, bar_tag(self.key))

    def relayout(self) -> None:
        """Put the bars in order on screen: a player sees bars in the order they were
        given them, so each is taken from everyone and given back, top to bottom."""
        order = self.order()
        for bar in order:
            self.rcon.command(f"bossbar set {bar} players")
        for bar in order:
            self.rcon.command(f"bossbar set {bar} players @a")

    def _set_value(self, bar: str, value: int) -> None:
        self.rcon.command(f"bossbar set {bar} value {value}")

    # -- lifecycle --------------------------------------------------------
    def start(self, place_marker: bool = True) -> None:
        # Chat stays clean (no "[Rcon: ...]" lines), but the server keeps logging admin
        # commands to its own log: feedback goes to chat, log_admin_commands to the log.
        self.rcon.command("gamerule send_command_feedback false")
        self.rcon.command("gamerule log_admin_commands true")
        self._add_bar(self.bar, self.title(), "yellow", "progress")
        self._set_value(self.bar, 0)
        if place_marker:  # else wait until the build's site is known
            self._place_marker()

    def title(self) -> str:
        """The main bar's text: the request. No counts of blocks or commands."""
        return main_title(self.request)

    def rename(self, request: str) -> None:
        """Say the request in other words (the heard prompt, then the plan)."""
        self.request = clean(request, REQUEST_KEPT)
        self.rcon.command(f"bossbar set {self.bar} name {_name(self.title())}")

    def dismiss(self) -> None:
        """Take everything down without a word: nothing was built."""
        self.done_bar = self.bar
        self.hide_line()
        self._clear()

    def begin(self, total: int) -> None:
        """Called once a command knows how many steps it has."""
        self.total, self.step = total, max(1, total // 50)  # about 50 bar moves

    def progress(self, done: int) -> None:
        # With an estimate, the ticker fills the bar by it; else it shows blocks placed.
        if not self.etas and (done % self.step == 0 or done == self.total):
            self._set_value(self.bar, done * 100 // max(1, self.total))
        self.sparkle()

    def sparkle(self, now: float | None = None) -> None:
        """While blocks go in, a few particles over them, then a soft column at the
        beacon, in turn: one command a second at most. BRIDGE_PARTICLES=off stops them."""
        now = time.time() if now is None else now
        if not particles_on() or now - self.puffed < PARTICLE_GAP:
            return
        self.puffed = now
        self.puffs += 1
        if self.batch and self.puffs % 2:
            self.rcon.command(particle_over(self.batch, "happy_villager", 12))
        elif self.placed:
            x, y, z = self.origin
            self.rcon.command(f"particle minecraft:end_rod {x + 0.5} {y + 4} {z + 0.5} 0.1 1.5 0.1 0.01 6 normal")

    def hide_line(self) -> None:
        if self.line:
            hide_sidebar(self.rcon, self.line, self.key)
            self.line = ""

    def tell(self, step: str) -> None:
        """A step of the request: kept, and added to the phone page's card when the run
        came from it (CRAFT_REPLY_ID). The agents' bars already show it in the game."""
        step = clean(step, 120)
        if not step or (self.steps and self.steps[-1] == step):
            return
        self.steps = (self.steps + [step])[-MAX_STEPS:]
        reply = os.environ.get("CRAFT_REPLY_ID", "").strip()
        if reply.isdigit():
            try:
                from .web import add_step
                add_step(int(reply), step)
            except OSError:
                pass

    def asker(self) -> str:
        """Who to show the request's own signals to: the asker, else everyone."""
        return self.player if PLAYER.fullmatch(self.player or "") else "@a"

    def agent(self, name: str, doing: str, minutes: float | None = None) -> None:
        """Give an agent its own bar, or change what it says. With `minutes`
        (a guess at how long this step takes) the bar counts down."""
        name = agent_id(name)
        bar = self.agent_bar(name)
        said, doing = doing, brief(doing)  # the phone card keeps the whole step
        text = agent_text(name, doing)
        new = name != "claude" and name not in self.agents
        if name == "claude":
            pass  # no bar of its own: its step goes on the request's bar, below
        elif not new:
            self.rcon.command(f"bossbar set {bar} name {_name(text)}")
        else:
            color = AGENT_COLORS[len(self.helpers) % len(AGENT_COLORS)]
            self._add_bar(bar, text, color, AGENT_STYLE)
            self._set_value(bar, 100)
        self.agents[name] = doing
        if name == "claude":
            self.owners[name] = self.request  # Claude always speaks for the newest
        else:
            self.owners.setdefault(name, self.request)
            if name not in self.crew:
                self.crew.append(name)
        if minutes:
            self.etas[name] = [time.time(), time.time() + minutes * 60]
        else:
            self.etas.pop(name, None)
        if new:
            self.relayout()  # under its own request's bar
        if doing != THINKING:
            self.tell(said if name == "claude" else f"{name}: {said}")

    def agent_done(self, name: str) -> None:
        name = agent_id(name)
        self.rcon.command(f"bossbar remove {self.agent_bar(name)}")
        self.agents.pop(name, None)
        self.etas.pop(name, None)
        was = self.owners.pop(name, None)
        if was and was != self.request and was not in (self.owners.get(a) for a in self.helpers):
            self.retire(was)  # an earlier request's last builder: its beacon goes green, then down
        self.settle()

    def settle(self, closing: bool = False) -> None:
        """The bar names a request; once nobody works on it (or it was just
        closed with `closing`), name the newest one still under way."""
        working = [self.owners.get(a, self.request) for a in self.helpers]
        if closing:
            working = [w for w in working if w != self.request]
        if working and (closing or self.request not in working):
            over = self.request
            self._switch(working[-1])
            self.rename(working[-1])
            self.relayout()
            if closing:
                self.retire(over, self.failed)

    def take_over(self, request: str) -> None:
        """A new request while agents of earlier ones still work: the bar names
        the newest; each earlier agent keeps its own bar and its own request."""
        for name in self.agents:
            self.owners.setdefault(name, self.request)
        self._switch(clean(request, REQUEST_KEPT))
        self.rename(request)
        self.relayout()

    def finish(self, failed: bool = False, note: str = "") -> None:
        """Show the outcome: the beam and a bar turn green or red, one line goes
        to chat with a sound, and a few seconds later all but the chat line is gone.
        `note` replaces the chat line (the answer in a sentence, or why it failed)."""
        failed = failed or self.failed
        note = clean(note or self.note, 200)
        from . import cadence
        cadence.hold(cadence.arrival())  # the outcome lands on the request's beat
        self._beam("red_stained_glass" if failed else "green_stained_glass")
        outcome = "failed" if failed else "done"
        text = f"{PREFIX}{self.request} - {outcome}"  # chat; the bar adds the id
        # The outcome gets a bar of its own, so a request that starts while it
        # is still showing can have the main bar to itself.
        self.done_bar = done_bar(self.id)
        self.rcon.command(f"bossbar remove {self.bar}")
        self.hide_line()
        note_shown(self.id)
        self._add_bar(self.done_bar, f"{main_title(self.request)} - {outcome}",
                      "red" if failed else "green", "progress")
        self._set_value(self.done_bar, 0 if failed else 100)
        line = f"{text}: {note}" if failed and note else PREFIX + note if note else text
        if failed:
            line = "! " + line
            x, y, z = self.origin
            alert(self.rcon, note, (x, y + 3, z))  # just above the red glass of the beam
        self.rcon.command("tellraw @a " + json.dumps(
            {"text": line, "color": "red" if failed else "green"}))
        sound, pitch = SOUNDS[failed]
        self.rcon.command(f"execute as @a at @s run playsound minecraft:{sound} master @s "
                          f"~ ~ ~ 1 {pitch}")
        self.signal(failed, note)
        mine = str(os.getpid())
        # While the result shows it is recorded, with its bar, so a sweep leaves it be.
        # When detached, the command that built it returns at once: a child process
        # waits and takes it down.
        saved = _lingering()
        saved[mine] = {"cells": [list(c) for c in self.placed], "bar": self.id,
                       "until": time.time() + shown_for(failed) + 2}
        LINGER.parent.mkdir(exist_ok=True)
        LINGER.write_text(json.dumps(saved))
        if self.detach and not in_background():
            return
        try:
            time.sleep(shown_for(failed))
            self._clear()
            if failed:
                clear_alerts(self.rcon)
            saved = _lingering()
            saved.pop(mine, None)
            LINGER.write_text(json.dumps(saved))
        finally:
            if self.detach:
                os._exit(0)

    def signal(self, failed: bool, note: str) -> None:
        """The finish for the person who asked: a line over their hotbar, a sound
        just for them when it worked, and particles at the build: a burst when done,
        a puff of smoke when it failed."""
        said = ("Failed: " if failed else "Done: ") + (note or self.request)
        self.tell(said)
        who = self.asker()
        self.rcon.command(f"title {who} actionbar " + json.dumps(
            {"text": fit(said, HOTBAR_CHARS), "color": "red" if failed else "green"}))
        if not failed:
            self.rcon.command(f"execute as {who} at @s run playsound minecraft:entity.player.levelup "
                              "master @s ~ ~ ~ 0.8 1.2")
        where = self.site or ((self.origin, self.origin) if self.located else None)
        if particles_on() and where:
            self.rcon.command(particle_over(where, "large_smoke", 20, 0.02) if failed
                              else particle_over(where, "totem_of_undying", 60, 0.5))

    def _clear(self) -> None:
        self._remove_marker()
        for other in self.beacons.values():
            self._take_marker({(x, y, z): b for x, y, z, b in other["placed"]})
        self.beacons.clear()
        for bar in self.bars.values():
            self.rcon.command(f"bossbar remove {bar}")
        self.bars.clear()
        for name in list(self.agents):
            self.agent_done(name)
        self.rcon.command(f"bossbar remove {self.done_bar}")

    def __enter__(self):
        if self.own:
            self.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.own:
            self.finish(exc_type is not None)
        return False

    # -- sharing one request across commands -------------------------------
    def save(self, path: Path | None = None) -> None:
        """Keep this run's request for its next command."""
        path = path or state_path(self.key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({
            "pid": owner(), "player": self.player, "steps": self.steps, "line": self.line,
            "asked": self.asked, "plan": self.plan, "crew": self.crew, "blocks": self.blocks, "began": self.began,
            "id": self.id, "request": self.request, "origin": self.origin, "located": self.located,
            "site": self.site, "entries": self.entries,
            "sites": self.sites,
            "placed": [[*cell, block] for cell, block in self.placed.items()],
            "beacons": self.beacons, "bars": self.bars, "order": self.order(),
            "agents": self.agents, "etas": self.etas, "owners": self.owners,
            "runs": self.runs, "failed": self.failed}))

    @staticmethod
    def forget(path: Path | None = None) -> None:
        (path or state_path()).unlink(missing_ok=True)

    @classmethod
    def attach(cls, rcon, path: Path | None = None):
        """This run's request opened by `bridge status start`, or None if there is
        none (a leftover file whose bar is gone from the server is ignored). Runs
        that have ended are taken down first."""
        if path is None:
            prune(rcon)
            path = state_path()
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        status = cls.load(rcon, data, path.stem if path.parent == RUNS else run_key())
        if rcon.command(f"bossbar get {status.bar} value").startswith("No bossbar"):
            cls.forget(path)
            return None
        return status

    @classmethod
    def load(cls, rcon, data: dict, key: str):
        """A status as saved by save()."""
        status = cls(rcon, data["request"], data["origin"], own=False, key=key)
        status.id = data.get("id", status.id)
        status.player, status.steps, status.line = data.get("player", ""), data.get("steps", []), data.get("line", "")
        status.asked, status.crew = data.get("asked", ""), data.get("crew", [])
        status.plan = data.get("plan", "")
        status.blocks, status.began = data.get("blocks", 0), data.get("began", status.began)
        status.agents, status.failed = data["agents"], data["failed"]
        status.etas = data.get("etas", {})
        status.owners = data.get("owners", {})
        status.runs = data.get("runs", {})
        status.located, status.entries = data["located"], data.get("entries", {})
        status.sites = {k: tuple(tuple(c) for c in v) for k, v in data.get("sites", {}).items()}
        if data.get("site"):
            status.site = tuple(tuple(corner) for corner in data["site"])
        status.placed = {(x, y, z): block for x, y, z, block in data["placed"]}
        status.beacons = data.get("beacons", {})
        status.bars = data.get("bars", {})
        return status
