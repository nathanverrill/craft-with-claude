"""Show results on whole seconds.

A result ready 0.3 s after the prompt arrived is held until 1 s, one ready at
4.6 s until 5 s: whole seconds feel steadier than results at random moments.
Past TOP nothing is held.

`BRIDGE_CADENCE` sets the step in seconds (default 1), a ladder of rungs
("0.5,1,2"), or 0 to turn it off. The prompt hook (`bridge heard`) writes the
arrival time, so every step of one request shares the same clock.
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

ARRIVAL = Path("out/arrival.json")
MAX_HOLD = 8.0  # seconds; the prompt hook has 10
DEFAULT = 1.0
TOP = 10.0


def step():
    """One even step, a tuple of rungs, or 0.0 (off)."""
    raw = os.environ.get("BRIDGE_CADENCE", "")
    if not raw.strip():
        return DEFAULT
    try:
        rungs = tuple(sorted(float(v) for v in raw.split(",") if v.strip()))
    except ValueError:
        return DEFAULT
    if len(rungs) == 1:
        return max(0.0, rungs[0])
    return tuple(r for r in rungs if r > 0) or 0.0


def shown_at(t0: float, ready: float, step) -> float:
    """The first rung at or after `ready`. `step` is a ladder of rungs (seconds
    after t0, repeating in steps of the last past its end) or one even step.
    Anything ready more than TOP seconds after t0 is shown when ready."""
    if ready - t0 > TOP:
        return ready
    if isinstance(step, (int, float)):
        if step <= 0:
            return ready
        beats = max(1, math.ceil((ready - t0) / step - 1e-9))
        return t0 + beats * step
    elapsed = ready - t0
    for rung in step:
        if elapsed <= rung + 1e-9:
            return t0 + rung
    last = step[-1]
    return t0 + max(1, math.ceil(elapsed / last - 1e-9)) * last


def hold(t0: float | None, beat=None, now=time.time, sleep=time.sleep) -> float:
    """Wait until the next tick after now. Returns the seconds waited."""
    beat = step() if beat is None else beat
    if t0 is None or (isinstance(beat, (int, float)) and beat <= 0):
        return 0.0
    current = now()
    wait = min(MAX_HOLD, shown_at(t0, current, beat) - current)
    if wait > 0:
        sleep(wait)
        return wait
    return 0.0


def mark_arrival(t: float | None = None, path: Path = ARRIVAL) -> float:
    t = time.time() if t is None else t
    try:
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps({"t": t}))
    except OSError:
        pass
    return t


def arrival(path: Path = ARRIVAL, within: float = 3600) -> float | None:
    """When the newest prompt arrived, or None if unknown or over an hour ago."""
    try:
        t = float(json.loads(path.read_text())["t"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return t if time.time() - t < within else None
