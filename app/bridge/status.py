"""Show what a request is doing in the world: a beacon and boss bars.

A boss bar names the request, and each agent at work gets a bar of its own. A
beacon on an iron base floats a few blocks over the middle of the build, in
empty cells only, and follows it as it grows; its glass is yellow while
working, green when done, red on failure. When the request ends, one line in
chat and a sound say so, and everything else is removed. Beacons and boss bars
are vanilla, so they show on Bedrock through Geyser.

`bridge status start` opens a request, later commands join it through
out/status.json, and `bridge status done` closes it. Commands are never
counted on screen.
"""

import contextlib
import fcntl
import json
import os
import re
import secrets
import time
from pathlib import Path

from .settings import number

BAR = "craft:build"
STATE = Path("out/status.json")
SHOW_DONE = 4  # BRIDGE_SHOW_DONE: seconds the finished state stays up
PREFIX = "Claude: "  # every request bar starts with who is doing it
COORDS = re.compile(r"-?\d+")
LIFT = 0  # BRIDGE_BEACON_LIFT: blocks of air under the beacon's base; 0 sits it on the surface, in view
MAX_Y = 319
LOCK = Path("out/status.lock")
SOUNDS = {False: ("block.note_block.chime", 1.5), True: ("block.note_block.bass", 0.6)}


@contextlib.contextmanager
def locked(path: Path = LOCK):
    """One bridge command at a time reads, changes and saves the shared
    request, so agents working side by side don't lose each other's bars."""
    path.parent.mkdir(exist_ok=True)
    with open(path, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def in_background() -> bool:
    """Fork. Returns False in the caller and True in a child cut loose from
    the terminal, which must end with os._exit."""
    if os.fork():
        return False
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


def standing_markers(state: Path = STATE, linger: Path = LINGER) -> set:
    """Cells that hold a beacon of ours right now. They were air before it
    (the beacon only takes air), which is what an undo snapshot must record."""
    cells = {tuple(c) for v in _lingering(linger).values() for c in v["cells"]}
    try:
        cells |= {(x, y, z) for x, y, z, _ in json.loads(state.read_text())["placed"]}
    except (OSError, ValueError, KeyError):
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
    """The claude bar at tick `n`: it keeps moving so nobody thinks it hung.
    While only thinking, a new verb every few ticks; otherwise what Claude is
    doing. Either way the dots grow and start over."""
    words = VERBS[n // 3 % len(VERBS)] if doing == THINKING else f"claude: {doing}"
    return words + "." * (n % 3 + 1)


def eta_text(doing: str, eta, now: float) -> tuple[str, int]:
    """What an agent's bar says and how full it is, given its estimate
    [started, expected end]: "about 4 min left", then "taking longer"."""
    began, due = eta
    left = due - now
    if left > 90:
        words = f"about {round(left / 60)} min left"
    elif left > 0:
        words = "under a minute left" if left < 45 else "about a minute left"
    else:
        words = "taking longer than expected"
    done = (now - began) / max(1.0, due - began)
    return f"{doing} ({words})", max(2, min(100, int(done * 100)))


def run_ticker(rcon, state: Path = STATE, limit: float = 3600) -> None:
    """Keep the bars alive until the request closes (or `limit` seconds): the
    claude bar keeps moving, bars with an estimate count down, and anyone who
    joined since the bars were made gets to see them too."""
    n, end = 0, time.time() + limit
    while time.time() < end:
        try:
            saved = json.loads(state.read_text())
            agents, etas = saved["agents"], saved.get("etas", {})
        except (OSError, ValueError, KeyError):
            return  # the request is closed
        for name, doing in agents.items():
            bar = f"craft:agent_{name}"
            if name in etas:
                text, value = eta_text(doing, etas[name], time.time())
                text = f"{name}: {text}" + "." * (n % 3 + 1)
            elif name == "claude":
                text, value = tick_text(doing, n), (n % 8 + 1) * 100 // 8
            else:
                text, value = f"{name}: {doing}" + "." * (n % 3 + 1), 100
            rcon.command(f"bossbar set {bar} name {_name(text)}")
            rcon.command(f"bossbar set {bar} value {value}")
            if n % 4 == 0:
                rcon.command(f"bossbar set {bar} players @a")
        if n % 4 == 0:  # a bar only shows to those online when it was last given players
            rcon.command(f"bossbar set {BAR} players @a")
        n += 1
        time.sleep(TICK)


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
    return json.dumps({"text": clean(text)})


class Status:
    """A request's beacon and bars. Use as a context manager for one command,
    or start()/finish() by hand (see `bridge status`)."""

    detach = False  # the CLI sets this: finish() returns at once, a child tidies up

    def __init__(self, rcon, request: str, origin, own: bool = True):
        self.rcon, self.request = rcon, clean(request)
        self.id = secrets.token_hex(2)  # on the bar, in the server log and in the bridge's logs
        self.origin, self.own = tuple(origin), own  # origin: centre of the iron base
        self.agents: dict[str, str] = {}
        self.owners: dict[str, str] = {}  # agent -> the request it is working on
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

    @property
    def helpers(self) -> set[str]:
        """The agents at work other than Claude itself."""
        return set(self.agents) - {"claude"}

    # -- blocks -----------------------------------------------------------
    def _marker(self) -> dict[tuple[int, int, int], str]:
        x, y, z = self.origin
        cells = {(x + dx, y, z + dz): "iron_block" for dx in (-1, 0, 1) for dz in (-1, 0, 1)}
        cells[x, y + 1, z] = "beacon"
        cells[x, y + 2, z] = "yellow_stained_glass"
        return cells

    def _place_marker(self) -> None:
        for (x, y, z), block in self._marker().items():
            # Only empty cells: the beacon must never replace part of the world.
            if self.rcon.command(f"execute if block {x} {y} {z} air").startswith("Test passed"):
                self.rcon.command(f"setblock {x} {y} {z} {block}")
                self.placed[x, y, z] = block

    def _remove_marker(self) -> None:
        for (x, y, z), block in self.placed.items():
            # Only what we put there: a later build may have used the cell since.
            self.rcon.command(f"fill {x} {y} {z} {x} {y} {z} air replace {block}")
        self.placed.clear()

    def move(self, origin) -> None:
        """Take the beacon to the build's site."""
        self._remove_marker()
        self.origin, self.located = tuple(origin), True
        self._place_marker()

    def cover(self, site, key: str | None = None, ground=None) -> None:
        """Keep the beacon over the build now growing: as its later steps build
        wider or taller, it moves to stay centred above them. `key` names the
        build, so builds running at once each keep their own box. `ground`
        (x, z) -> y gives the highest block in a column; the beacon is taken
        down first so it does not count itself."""
        self.site = union(self.site, site)
        key = key or self.request
        box = self.sites[key] = union(self.sites.get(key), site)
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

    def _set_value(self, bar: str, value: int) -> None:
        self.rcon.command(f"bossbar set {bar} value {value}")

    # -- lifecycle --------------------------------------------------------
    def start(self, place_marker: bool = True) -> None:
        # Chat stays clean (no "[Rcon: ...]" lines), but the server keeps logging admin
        # commands to its own log: feedback goes to chat, log_admin_commands to the log.
        self.rcon.command("gamerule send_command_feedback false")
        self.rcon.command("gamerule log_admin_commands true")
        self._add_bar(BAR, self.title(), "yellow", "progress")
        self._set_value(BAR, 0)
        if place_marker:  # else wait until the build's site is known
            self._place_marker()

    def title(self) -> str:
        """The main bar's text: the request and its id. No counts of blocks or commands."""
        return f"{PREFIX}{self.request} #{self.id}"

    def rename(self, request: str) -> None:
        """Say the request in other words (the heard prompt, then the plan)."""
        self.request = clean(request)
        self.rcon.command(f"bossbar set {BAR} name {_name(self.title())}")

    def dismiss(self) -> None:
        """Take everything down without a word: nothing was built."""
        self.done_bar = BAR
        self._clear()

    def begin(self, total: int) -> None:
        """Called once a command knows how many steps it has."""
        self.total, self.step = total, max(1, total // 50)  # about 50 bar moves

    def progress(self, done: int) -> None:
        if done % self.step == 0 or done == self.total:
            self._set_value(BAR, done * 100 // max(1, self.total))

    def agent(self, name: str, doing: str, minutes: float | None = None) -> None:
        """Give an agent its own bar, or change what it says. With `minutes`
        (a guess at how long this step takes) the bar counts down."""
        name = agent_id(name)
        bar = f"craft:agent_{name}"
        text = f"{name}: {doing}"
        if name in self.agents:
            self.rcon.command(f"bossbar set {bar} name {_name(text)}")
        else:
            color = AGENT_COLORS[len(self.agents) % len(AGENT_COLORS)]
            self._add_bar(bar, text, color, "progress")
            self._set_value(bar, 100)
        self.agents[name] = doing
        if name == "claude":
            self.owners[name] = self.request  # Claude always speaks for the newest
        else:
            self.owners.setdefault(name, self.request)
        if minutes:
            self.etas[name] = [time.time(), time.time() + minutes * 60]
        else:
            self.etas.pop(name, None)

    def agent_done(self, name: str) -> None:
        name = agent_id(name)
        self.rcon.command(f"bossbar remove craft:agent_{name}")
        self.agents.pop(name, None)
        self.etas.pop(name, None)
        self.owners.pop(name, None)
        self.settle()

    def settle(self, closing: bool = False) -> None:
        """The bar names a request; once nobody works on it (or it was just
        closed with `closing`), name the newest one still under way."""
        working = [self.owners.get(a, self.request) for a in self.helpers]
        if closing:
            working = [w for w in working if w != self.request]
        if working and (closing or self.request not in working):
            self.rename(working[-1])

    def take_over(self, request: str) -> None:
        """A new request while agents of earlier ones still work: the bar names
        the newest; each earlier agent keeps its own bar and its own request."""
        for name in self.agents:
            self.owners.setdefault(name, self.request)
        self.rename(request)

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
        self.done_bar = f"craft:done_{os.getpid()}"
        self.rcon.command(f"bossbar remove {BAR}")
        self._add_bar(self.done_bar, f"{PREFIX}{self.request} #{self.id} - {outcome}",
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
        mine = str(os.getpid())
        if self.detach:
            # The result stays up for a few seconds, but the command that built
            # it should not: a child process waits and takes it down.
            saved = _lingering()
            saved[mine] = {"cells": [list(c) for c in self.placed],
                           "until": time.time() + shown_for(failed) + 2}
            LINGER.parent.mkdir(exist_ok=True)
            LINGER.write_text(json.dumps(saved))
            if not in_background():
                return
        try:
            time.sleep(shown_for(failed))
            self._clear()
            if failed:
                clear_alerts(self.rcon)
            if self.detach:
                saved = _lingering()
                saved.pop(mine, None)
                LINGER.write_text(json.dumps(saved))
        finally:
            if self.detach:
                os._exit(0)

    def _clear(self) -> None:
        self._remove_marker()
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
    def save(self, path: Path = STATE) -> None:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({
            "id": self.id, "request": self.request, "origin": self.origin, "located": self.located,
            "site": self.site, "entries": self.entries,
            "sites": self.sites,
            "placed": [[*cell, block] for cell, block in self.placed.items()],
            "agents": self.agents, "etas": self.etas, "owners": self.owners,
            "failed": self.failed}))

    @staticmethod
    def forget(path: Path = STATE) -> None:
        path.unlink(missing_ok=True)

    @classmethod
    def attach(cls, rcon, path: Path = STATE):
        """The request opened by `bridge status start`, or None if there is none
        (a leftover file whose bar is gone from the server is ignored)."""
        try:
            data = json.loads(path.read_text())
        except (OSError, ValueError):
            return None
        if rcon.command(f"bossbar get {BAR} value").startswith("No bossbar"):
            cls.forget(path)
            return None
        status = cls(rcon, data["request"], data["origin"], own=False)
        status.id = data.get("id", status.id)
        status.agents, status.failed = data["agents"], data["failed"]
        status.etas = data.get("etas", {})
        status.owners = data.get("owners", {})
        status.located, status.entries = data["located"], data.get("entries", {})
        status.sites = {k: tuple(tuple(c) for c in v) for k, v in data.get("sites", {}).items()}
        if data.get("site"):
            status.site = tuple(tuple(corner) for corner in data["site"])
        status.placed = {(x, y, z): block for x, y, z, block in data["placed"]}
        return status
