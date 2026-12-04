"""Show results on whole seconds.

Nothing can be shown sooner than it is ready, but it can be held back. A result
is shown at the next whole second after the prompt arrived: ready after 0.3 s,
it shows at 1 s; after 4.6 s, at 5 s. Faster than a second felt jumpy; whole
seconds feel quick and steady. Past TOP (10 s) nothing is held: by then a
second either way is not noticed.

`BRIDGE_CADENCE` sets the step (default 1 second), or a ladder as
comma-separated seconds ("0.5,1,2"), or 0 to turn it off. The arrival
time is written by the prompt hook (`bridge heard`) the moment a prompt comes
in, so later steps of the same request can share the same clock.
"""

from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

ARRIVAL = Path("out/arrival.json")  # when the newest prompt arrived
MAX_HOLD = 8.0  # never hold longer than this (the prompt hook has 10 s)


DEFAULT = 1.0
TOP = 10.0  # results ready later than this are shown as soon as they are ready


def step():
    """The step from BRIDGE_CADENCE: one even step (default 1 s), a ladder of rungs, or 0."""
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


def hold(t0: float | None, step: float | None = None, now=time.time, sleep=time.sleep) -> float:
    """Wait until the next tick after now. Returns the seconds waited."""
    step = globals()["step"]() if step is None else step
    if t0 is None or (isinstance(step, (int, float)) and step <= 0):
        return 0.0
    current = now()
    wait = min(MAX_HOLD, shown_at(t0, current, step) - current)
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
