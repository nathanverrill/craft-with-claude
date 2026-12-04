"""Game commands that also do something outside the game.

Every server command the bridge sends is checked against app/actions.json, a
list of rules: a pattern for the command and the name of an action. When a
command matches and the server did not refuse it, the action runs in the
background. The rules can only name actions defined here, never run a command
of their own, so editing the file cannot make the computer do anything else.

    [{"when": "^time set (night|midnight)", "do": "dark_mode_on"},
     {"when": "summon (minecraft:)?sheep", "do": "say", "text": "sheep"}]

The actions are for macOS. With no rules file, nothing happens.
"""

from __future__ import annotations

import json
import math
import random
import re
import struct
import subprocess
import sys
import time
import wave
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
RULES = APP / "actions.json"
LAST = APP / "out" / "actions-last.json"  # when each action last ran, shared by every bridge process
SOUNDS = APP / "out" / "sounds"
COOLDOWN = 3.0  # seconds: twelve sheep summoned at once say "sheep" once
REFUSED = re.compile(r"unknown|incorrect|invalid|error|can't|cannot|no entity|not found|expected", re.I)


def _osascript(script: str) -> list[str]:
    return ["osascript", "-e", script]


def _dark_mode(on: bool) -> list[str]:
    return _osascript('tell application "System Events" to tell appearance preferences '
                      f'to set dark mode to {"true" if on else "false"}')


def _noise(path: Path, seconds: float, rumble: bool) -> Path:
    """A rain hiss, or a thunder rumble that fades: made once, kept in out/sounds."""
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    rate, level, frames = 22050, 0.0, bytearray()
    rng = random.Random(7)
    for i in range(int(rate * seconds)):
        t = i / rate
        if rumble:  # brown noise, loud at first, dying away
            level = max(-1.0, min(1.0, level * 0.995 + rng.uniform(-1, 1) * 0.05))
            sample = level * math.exp(-t * 1.2) * 3
        else:  # white noise that swells in and out
            sample = rng.uniform(-1, 1) * 0.35 * min(1.0, t * 2, (seconds - t) * 2)
        frames += struct.pack("<h", int(max(-1.0, min(1.0, sample)) * 32000))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    return path


def _plain_words(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", str(text)))[:80]


def command_for(action: str, rule: dict) -> list[str] | None:
    """The program an action runs, or None for an action not defined here."""
    if action == "dark_mode_on":
        return _dark_mode(True)
    if action == "dark_mode_off":
        return _dark_mode(False)
    if action == "rain":
        return ["afplay", str(_noise(SOUNDS / "rain.wav", 4, rumble=False))]
    if action == "thunder":
        return ["afplay", str(_noise(SOUNDS / "thunder.wav", 3, rumble=True))]
    if action == "say":
        words = _plain_words(rule.get("text", ""))
        return ["say", words] if words else None
    return None


def load_rules(path: Path = RULES) -> list[dict]:
    try:
        rules = json.loads(path.read_text())
    except (OSError, ValueError):
        return []
    return [r for r in rules if isinstance(r, dict) and r.get("when") and r.get("do")]


def _ready(action: str, now: float, last: Path) -> bool:
    try:
        times = json.loads(last.read_text())
    except (OSError, ValueError):
        times = {}
    if now - times.get(action, 0) < COOLDOWN:
        return False
    times[action] = now
    try:
        last.parent.mkdir(parents=True, exist_ok=True)
        last.write_text(json.dumps(times))
    except OSError:
        pass
    return True


def after(cmd: str, reply: str, rules: list[dict] | None = None, run=None,
          now=time.time, last: Path = LAST) -> list[str]:
    """Run the actions whose rules match a command the server accepted.
    Returns the names of the actions started."""
    live = rules is None  # rules given = a test: run nothing for real, log nothing
    if live:
        if sys.platform != "darwin":
            return []
        rules = load_rules()
    if not rules or REFUSED.search(reply or ""):
        return []
    run = run or (lambda argv: subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                                start_new_session=True))
    started = []
    for rule in rules:
        try:
            matched = re.search(rule["when"], cmd)
        except re.error:
            continue
        if not matched:
            continue
        argv = command_for(rule["do"], rule)
        if argv and _ready(rule["do"], now(), last):
            run(argv)
            started.append(rule["do"])
    if started and live:
        from . import stats
        stats.log_event("outside", command=cmd[:200], actions=started)
    return started
