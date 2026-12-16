"""Name the build under each player's crosshair, over their hotbar.

`bridge names` runs until stopped (run it in the background). A name shows only once a
player has held their crosshair on the same build for BRIDGE_NAMES_DWELL seconds (15),
so it appears only when they want it, and goes the moment they look away. It also takes a player
to a build when they right-click its compass (bridge/compass.py). A few times a second it
reads each online player's position and facing, follows their line of sight through
the boxes in the build list (arithmetic only: no block is tested), and shows the
name of the first build it enters, like "Walk-through heart (#75)". Where boxes
overlap (a build and its later passes), the one with the most room wins, so a
structure is named as a whole rather than by its latest pass.

What each player was last shown is kept in out/looked.json, so "go there" (a fast
phrase) can take them to it.

It runs only while the bridge runs on this computer: a world shipped elsewhere
(Apex) carries no names.
"""

import json
import math
import re
import time

from pathlib import Path

from . import ledger
from .settings import number
from .where import EYE, look_reach, online_players, player_view

EVERY = 0.5  # BRIDGE_NAMES_EVERY: seconds between looks
DWELL = 15.0  # BRIDGE_NAMES_DWELL: seconds a player keeps looking at a build before its name shows
NEAR = 3.0  # blocks: boxes entered this close behind the first one count as the same spot
MIN_CELLS = 64  # boxes smaller than this (a fix, a marker) are never named
LABEL = 40  # characters of a name
SEEN = Path("out/looked.json")  # player -> the build last named for them, and when
FRESH = 30  # seconds a named build stays what "go there" means


def direction(yaw: float, pitch: float) -> tuple[float, float, float]:
    yr, pr = math.radians(yaw), math.radians(pitch)
    return -math.sin(yr) * math.cos(pr), -math.sin(pr), math.cos(yr) * math.cos(pr)


def enters(eye, step, lo, hi) -> float | None:
    """How far along the ray (eye + t * step) it first enters the box lo..hi (whole
    blocks, both corners included), or None if it misses. 0 if the eye is inside."""
    near, far = 0.0, math.inf
    for e, d, a, b in zip(eye, step, lo, hi):
        a, b = a, b + 1  # a block's cell spans a..a+1
        if abs(d) < 1e-9:
            if not a <= e <= b:
                return None
            continue
        t1, t2 = (a - e) / d, (b - e) / d
        near, far = max(near, min(t1, t2)), min(far, max(t1, t2))
        if near > far:
            return None
    return near


def cells(entry) -> int:
    return math.prod(b - a + 1 for a, b in zip(entry["lo"], entry["hi"]))


def label(entry) -> str:
    """A build's name for the hotbar: what it was called, up to any ": <pass>", with its number."""
    name = entry.get("say") or entry.get("name") or "build"
    name = re.sub(r"\s*\((sketch|fix)\)\s*$", "", name.split(":")[0]).strip()
    name = name[:1].upper() + name[1:]
    if len(name) > LABEL:
        name = name[:LABEL - 3].rsplit(" ", 1)[0] + "..."
    return f"{name} (#{entry['id']})"


def named(entry) -> bool:
    name = (entry.get("say") or entry.get("name") or "").lower()
    return cells(entry) >= MIN_CELLS and "(sketch)" not in name


def looked_at(eye, step, items, reach: float):
    """The build the ray reaches first within `reach`, or None."""
    hits = []
    for entry in items:
        if not named(entry):
            continue
        t = enters(eye, step, entry["lo"], entry["hi"])
        if t is not None and t <= reach:
            hits.append((t, entry))
    if not hits:
        return None
    first = min(t for t, _ in hits)
    return max((e for t, e in hits if t <= first + NEAR), key=cells)


def finishing() -> bool:
    """A request's finish is showing over the hotbar: leave the line to it."""
    from .status import _lingering
    return bool(_lingering())


def show(rcon, player: str, text: str) -> None:
    rcon.command(f"title {player} actionbar " + json.dumps({"text": text, "color": "gold"}))


def _seen(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def remember(player: str, entry, now: float | None = None, path: Path | None = None) -> None:
    path = path or SEEN
    seen = _seen(path)
    seen[player] = {"id": entry["id"], "label": label(entry), "time": now or time.time()}
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(seen))


def last_named(player: str, now: float | None = None, path: Path | None = None) -> dict | None:
    """The build last named over `player`'s hotbar, if that was within FRESH seconds."""
    got = _seen(path or SEEN).get(player)
    if got and (now or time.time()) - got.get("time", 0) <= FRESH:
        return got
    return None


def go_by_compass(rcon, player: str, items) -> None:
    """A player right-clicked a build's compass: take them there."""
    from . import compass
    from .commands import go_spot
    build = compass.used(rcon, player)
    if build == compass.ATLAS:  # the atlas compass: to the hall's landing pad, facing the map
        from . import atlas
        pad = atlas.landing()
        if pad:
            rcon.command(f"tp {player} {pad[0] + 0.5} {pad[1]} {pad[2] + 0.5} 180 20")
            show(rcon, player, "Atlas: step into a pad's portal to go to that build")
        return
    if build == compass.F1_ATLAS:  # the F1 atlas compass: to its landing pad, facing the map
        from . import f1_atlas
        pad = f1_atlas.landing()
        if pad:
            rcon.command(f"tp {player} {pad[0] + 0.5} {pad[1]} {pad[2] + 0.5} 180 20")
            show(rcon, player, "F1 atlas: step into a station to go to that circuit's pole position")
        return
    entry = next((e for e in items if e["id"] == build), None) if build else None
    if entry:
        rcon.command(f"tp {player} {go_spot(rcon, entry)}")
        show(rcon, player, label(entry))


class Dwell:
    """Per player: what they look at, since when, and whether its name is showing."""

    def __init__(self, wait: float):
        self.wait = wait
        self.on: dict[str, tuple[int, float]] = {}  # player -> (build, since)
        self.showing: set[str] = set()

    def look(self, player: str, build: int | None, now: float) -> str:
        """"show" (keep the name up), "hide" (take it down now) or "" (nothing to do)."""
        was = self.on.get(player)
        if build is None or not was or was[0] != build:
            self.on[player] = (build, now) if build is not None else None
            if player in self.showing:
                self.showing.discard(player)
                return "hide"
            return ""
        if now - was[1] >= self.wait:
            self.showing.add(player)
            return "show"
        return ""


def run(rcon, limit: float | None = None) -> None:
    """Name what each player looks at, until stopped (or `limit` seconds)."""
    every = number("BRIDGE_NAMES_EVERY", EVERY, 0.1)
    from . import compass
    compass.setup(rcon)
    travel = True
    end = time.time() + limit if limit is not None else math.inf
    items, read = [], 0.0
    dwell = Dwell(number("BRIDGE_NAMES_DWELL", DWELL, 0.0))
    while time.time() < end:
        if time.time() - read > 10:  # the build list changes as builds go in
            items, read = ledger.entries(), time.time()
        for player in online_players(rcon) if travel else []:
            go_by_compass(rcon, player, items)
        if not finishing():
            for player in online_players(rcon):
                try:
                    pos, yaw, pitch = player_view(rcon, player)
                except Exception:  # noqa: BLE001  (left, or a name we cannot use)
                    continue
                eye = (pos[0], pos[1] + EYE, pos[2])
                entry = looked_at(eye, direction(yaw, pitch), items, look_reach())
                if entry:
                    remember(player, entry)  # what "go there" means, named or not
                act = dwell.look(player, entry["id"] if entry else None, time.time())
                if act == "show":
                    show(rcon, player, label(entry))
                elif act == "hide":
                    rcon.command(f"title {player} actionbar " + json.dumps({"text": ""}))
        time.sleep(every)
