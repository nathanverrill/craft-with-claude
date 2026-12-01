"""Show what a request is doing in the world: a beacon and boss bars.

When a request arrives, a beacon on an iron base appears near the player and
a boss bar names what was asked ("Put a giant red thing on the house"). While
agents work, each gets its own bar saying what it is doing. The beam is
stained glass: yellow while working, green when done, red on failure. All of
it is removed afterwards, so the world keeps only the build.

The beacon stands at the build's own site, just outside it on the player's
side, and only takes cells that are empty, so it never overwrites anything.
One command shows its own status. For a request with several steps or agents,
`bridge status start` opens it, later commands join it (their progress moves
the main bar), and `bridge status done` closes it. The state lives in
out/status.json. Beacons and boss bars are vanilla and show on Bedrock
through Geyser. Commands are never counted on screen: that is noise. Starting a status also
turns off command feedback in chat (two game rules), so the bars are all anyone sees.
"""

import json
import re
import time
from pathlib import Path

BAR = "craft:build"
STATE = Path("out/status.json")
SHOW_DONE = 4  # seconds the finished state stays up
PREFIX = "Claude: "  # every request bar starts with who is doing it
COORDS = re.compile(r"-?\d+")
QUIET_RULES = ("send_command_feedback", "log_admin_commands")
GAP = 3  # blocks between the build and its beacon
AGENT = re.compile(r"[a-z0-9_]{1,20}")
AGENT_COLORS = ["blue", "purple", "pink", "white", "green"]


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


def marker_near(site, player) -> tuple[int, int, int]:
    """Where the beacon base is centred: GAP blocks outside the build, on the
    side the player is on, at the build's lowest level."""
    (x1, y1, z1), (x2, _, z2) = site
    cx, cz = (x1 + x2) // 2, (z1 + z2) // 2
    dx, dz = player[0] - cx, player[2] - cz
    if abs(dx) >= abs(dz):
        return (x2 + GAP if dx >= 0 else x1 - GAP), y1, cz
    return cx, y1, (z2 + GAP if dz >= 0 else z1 - GAP)


def _name(text: str) -> str:
    return json.dumps({"text": clean(text)})


class Status:
    """A request's beacon and bars. Use as a context manager for one command,
    or start()/finish() by hand (see `bridge status`)."""

    def __init__(self, rcon, request: str, origin, own: bool = True):
        self.rcon, self.request = rcon, clean(request)
        self.origin, self.own = tuple(origin), own  # origin: centre of the iron base
        self.agents: dict[str, str] = {}
        self.total, self.step, self.failed = 0, 1, False
        self.located = False  # True once the beacon stands at the build's site
        self.placed: dict[tuple[int, int, int], str] = {}  # cells we took, and their block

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
        for x, y, z in self.placed:
            self.rcon.command(f"setblock {x} {y} {z} air")
        self.placed.clear()

    def move(self, origin) -> None:
        """Take the beacon to the build's site."""
        self._remove_marker()
        self.origin, self.located = tuple(origin), True
        self._place_marker()

    def _beam(self, glass: str) -> None:
        x, y, z = self.origin
        if (x, y + 2, z) in self.placed:
            self.rcon.command(f"setblock {x} {y + 2} {z} {glass}")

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
        # Keep chat clean: only the boss bars should show, not "[Rcon: ...]" lines.
        for rule in QUIET_RULES:
            self.rcon.command(f"gamerule {rule} false")
        self._add_bar(BAR, PREFIX + self.request, "yellow", "progress")
        self._set_value(BAR, 0)
        if place_marker:  # else wait until the build's site is known
            self._place_marker()

    def begin(self, total: int) -> None:
        """Called once a command knows how many steps it has."""
        self.total, self.step = total, max(1, total // 50)  # about 50 bar moves

    def progress(self, done: int) -> None:
        if done % self.step == 0 or done == self.total:
            self._set_value(BAR, done * 100 // max(1, self.total))

    def agent(self, name: str, doing: str) -> None:
        """Give an agent its own bar, or change what it says."""
        if not AGENT.fullmatch(name):
            raise ValueError("agent names are lowercase letters, digits and _")
        bar = f"craft:agent_{name}"
        text = f"{name}: {doing}"
        if name in self.agents:
            self.rcon.command(f"bossbar set {bar} name {_name(text)}")
        else:
            color = AGENT_COLORS[len(self.agents) % len(AGENT_COLORS)]
            self._add_bar(bar, text, color, "progress")
            self._set_value(bar, 100)
        self.agents[name] = doing

    def agent_done(self, name: str) -> None:
        self.rcon.command(f"bossbar remove craft:agent_{name}")
        self.agents.pop(name, None)

    def finish(self, failed: bool = False) -> None:
        failed = failed or self.failed
        self._beam("red_stained_glass" if failed else "green_stained_glass")
        outcome = "failed" if failed else "done"
        self.rcon.command(f"bossbar set {BAR} name {_name(f'{PREFIX}{self.request} - {outcome}')}")
        self.rcon.command(f"bossbar set {BAR} color {'red' if failed else 'green'}")
        self._set_value(BAR, 0 if failed else 100)
        time.sleep(SHOW_DONE)
        self._remove_marker()
        for name in list(self.agents):
            self.agent_done(name)
        self.rcon.command(f"bossbar remove {BAR}")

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
            "request": self.request, "origin": self.origin, "located": self.located,
            "placed": [[*cell, block] for cell, block in self.placed.items()],
            "agents": self.agents, "failed": self.failed}))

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
        status.agents, status.failed = data["agents"], data["failed"]
        status.located = data["located"]
        status.placed = {(x, y, z): block for x, y, z, block in data["placed"]}
        return status
