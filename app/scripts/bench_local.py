"""Time the same game requests on a local model and on Claude, and log what happened.

    python3 app/scripts/bench_local.py local "Give me a diamond sword." "make it day"
    python3 app/scripts/bench_local.py claude "Give me a diamond sword."

Each prompt runs as one non-interactive Claude Code turn (`claude -p`), on the local model
through app/scripts/claude-local.sh or on the normal Anthropic setup. For each it records the
wall time, time to first token, model turns, tokens, the reply, and what reached the game
(the bridge events logged while it ran: commands, placed cells, the fast path), one line per
run in app/logs/local-model.jsonl and as a `local_model_run` event. It places real blocks for
real requests, so run it with someone online and look.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))
os.chdir(ROOT / "app")  # the bridge's log paths are relative to app/
from bridge import stats  # noqa: E402

OUT = stats.LOGS / "local-model.jsonl"
RUNNERS = {
    "local": [str(ROOT / "app/scripts/claude-local.sh")],
    "claude": ["claude"],
}


def events_since(offset: int) -> list[dict]:
    with stats.EVENTS.open() as fh:
        fh.seek(offset)
        return [json.loads(line) for line in fh if line.strip()]


def game_effects(events: list[dict]) -> dict:
    """What reached the game while the prompt ran."""
    cmds = [e.get("command") for e in events if e.get("kind") == "cmd"]
    cells = sum(sum((e.get("cells") or {}).values()) for e in events
                if isinstance(e.get("cells"), dict))
    fast = [{"done": e.get("done"), "seconds": e.get("seconds")} for e in events
            if e.get("kind") == "fast" and e.get("done")]
    return {"commands": cmds, "cells": cells, "fast_path": fast,
            "kinds": sorted({e.get("kind") for e in events})}


def run(runner: str, prompt: str, max_turns: int, limit: float = 600) -> dict:
    offset = stats.EVENTS.stat().st_size if stats.EVENTS.exists() else 0
    started = time.time()  # wall clock, to compare with the event log's timestamps
    start = time.monotonic()
    try:
        proc = subprocess.run(
            RUNNERS[runner] + ["-p", prompt, "--output-format", "json", "--max-turns", str(max_turns)],
            cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=limit)
    except subprocess.TimeoutExpired as e:  # given up: counts as a failure, with what it said so far
        proc = subprocess.CompletedProcess(e.cmd, -1, (e.stdout or b"").decode() if isinstance(e.stdout, bytes)
                                           else (e.stdout or ""), f"gave up after {limit:.0f} s")
    wall = time.monotonic() - start
    raw = proc.stdout
    try:
        res = json.loads(raw[raw.index("{"):])
    except ValueError:
        res = {"is_error": True, "result": (raw or proc.stderr)[-500:]}
    models = list((res.get("modelUsage") or {}).keys())
    usage = res.get("usage") or {}
    row = {
        "ts": stats.now_iso(), "started": started, "runner": runner, "models": models, "prompt": prompt,
        "wall_s": round(wall, 1), "ttft_s": round((res.get("ttft_ms") or 0) / 1000, 1),
        "model_turns": res.get("num_turns"), "error": res.get("is_error"),
        "input_tokens": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0),
        "output_tokens": usage.get("output_tokens"), "reply": res.get("result"),
        "subagents": res.get("subagent_stats"),
        "game": game_effects(events_since(offset) if stats.EVENTS.exists() else []),
    }
    with OUT.open("a") as fh:
        fh.write(json.dumps(row) + "\n")
    stats.log_event("local_model_run", **{k: row[k] for k in
                    ("runner", "models", "prompt", "wall_s", "ttft_s", "model_turns", "error")})
    return row


def main() -> None:
    if len(sys.argv) < 3 or sys.argv[1] not in RUNNERS:
        sys.exit(__doc__)
    for prompt in sys.argv[2:]:
        row = run(sys.argv[1], prompt, max_turns=6)
        print(json.dumps(row, indent=1))


if __name__ == "__main__":
    main()
