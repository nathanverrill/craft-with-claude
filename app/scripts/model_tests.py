"""Run game requests through Claude Code and record what reached the game.

    python3 app/scripts/model_tests.py local --plan gate --server llamacpp --model gpt-oss-20b --repeat 3
    python3 app/scripts/model_tests.py claude --prompt "Give me a diamond sword."

Each request is one `claude -p` turn: on a local model through app/scripts/claude-local.sh, or on
Claude. Before each one the player is moved to a fresh spot, looking at the ground a few blocks
ahead. A request passes only if the game's own log shows it worked. One line per request goes to
app/logs/model-tests.jsonl, with timings, tokens, the reply and memory, swap, CPU and server TPS.
A failed request shows a red "!" in the game.

Plans:
    gate        one request that needs one tool call: does the model work in the harness at all?
    tiers       a slash command, a phrase, a saved build by name, a plain shape, a styled build
    agent       a styled build, then a check by the world-check agent
    agent-only  only the hand-off to the world-check agent
    builds      every saved build, asked for by name
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "app/scripts"))
os.chdir(ROOT / "app")  # the bridge's log paths are relative to app/
from bridge import cube, stats  # noqa: E402
from monitor import Monitor  # noqa: E402

OUT = stats.LOGS / "model-tests.jsonl"
RUNNERS = {"local": [str(ROOT / "app/scripts/claude-local.sh")], "claude": ["claude"]}

HEARTH = ["hearth_house_pass1", "hearth_house_pass2", "hearth_house_pass3", "hearth_house_pass4"]

# (what the player says, how to tell it worked): a list of saved files that must all be placed,
# "cmd:<pattern>" for a command the server confirmed, "fast" for the fast path,
# "blocks" for any new blocks, "agent" for an agent that ran.
PLANS = {
    "gate": [("Give me a golden apple.", "cmd:give .*golden_apple")],
    "tiers": [
        ("slash give me a diamond sword", "cmd:give .*diamond_sword"),
        ("sheep", "fast"),
        ("Put the hearth house there.", HEARTH),
        ("Make a little stone platform right there.", "blocks"),
        ("Build a little Frank Lloyd Wright style pavilion right there.", "blocks"),
    ],
    "agent": [("Build a little Frank Lloyd Wright style pavilion right there.", "blocks")],
    "agent-only": [("Use the world-check agent to check the flw_pavilion build in app/builds/flw_pavilion/.",
                    "agent")],
    "builds": [
        ("Put the Banksy wall there.", ["banksy_wall"]),
        ("Put Bob the Drag Queen there.", ["bob_the_drag_queen_pass1", "bob_the_drag_queen_pass2",
                                           "bob_the_drag_queen_pass3", "bob_the_drag_queen_pass4",
                                           "bob_the_drag_queen_fix"]),
        ("Put the hearth house there.", HEARTH),
        ("Put the pot of gold there.", ["pot_of_gold"]),
        ("Put the giant RuPaul statue there.", ["rupaul_statue_x3"]),
        ("Put Fallingwater there.", ["fallingwater"]),
        ("Put the Rwanda F1 circuit there.", ["rwanda_f1_circuit"]),
    ],
}
NOT_A_CHANGE = ("spreadplayers", "execute as", "tellraw", "list", "tps", "data get")


def bridge(*args: str) -> str:
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()


def events_since(offset: int) -> list[dict]:
    with stats.EVENTS.open() as fh:
        fh.seek(offset)
        return [json.loads(line) for line in fh if line.strip()]


def ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def run_claude(runner: str, prompt: str, limit: float) -> dict:
    """One Claude Code turn. Returns its result, or an error after `limit` seconds."""
    try:
        proc = subprocess.run(RUNNERS[runner] + ["-p", prompt, "--output-format", "json", "--max-turns", "40"],
                              cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=limit)
        out = proc.stdout
        return json.loads(out[out.index("{"):])
    except subprocess.TimeoutExpired:
        return {"is_error": True, "result": f"gave up after {limit:.0f} s"}
    except ValueError:
        return {"is_error": True, "result": "no result from Claude Code"}


def stand_at(player: str, x: int, z: int) -> None:
    """Put the player on the ground at x z (or near it, if that is water), looking a few blocks ahead."""
    for dx, dz in ((0, 0), (40, 0), (-40, 0), (0, 40), (0, -40)):
        if bridge("cmd", f"spreadplayers {x + dx} {z + dz} 0 1 false {player}").startswith("Spread"):
            break
    time.sleep(8)  # let the chunks load
    bridge("cmd", f"execute as {player} at @s run tp @s ~ ~ ~ 0 22")
    time.sleep(1)


def warm_up() -> float:
    """Unload other Ollama models, then send one throwaway request so timed requests find the model loaded."""
    for line in subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout.splitlines()[1:]:
        if line.split():
            subprocess.run(["ollama", "stop", line.split()[0]], capture_output=True)
    began = time.time()
    run_claude("local", "Reply with the single word OK.", 300)
    return round(time.time() - began, 1)


def judge(check, events: list[dict], result: dict) -> tuple[bool, int]:
    """(whether it worked, blocks expected) from the game's log."""
    placed = sum(sum((e.get("cells") or {}).values()) for e in events if e.get("kind") == "blocks")
    if isinstance(check, list):
        labels = {e.get("label") for e in events if e.get("kind") == "blocks"}
        expected = sum(len(cube.read_nbt((ROOT / f"app/builds/{n}.nbt").read_bytes())[1]) for n in check)
        return all(n in labels for n in check) and placed >= expected, expected
    if check == "blocks":
        return placed > 0, 0
    if check == "fast":
        return any(e.get("kind") == "fast" and e.get("done") for e in events), 0
    if check == "agent":
        agents = result.get("subagent_stats") or {}
        return bool(agents.get("spawned") and agents.get("completed")), 0
    pattern = check.removeprefix("cmd:")
    return any(e.get("kind") == "cmd" and re.search(pattern, e.get("command") or "")
               and not re.search("No player|No entity", e.get("reply") or "") for e in events), 0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("runner", choices=RUNNERS)
    ap.add_argument("--plan", choices=PLANS, default="gate")
    ap.add_argument("--prompt", help="one request instead of a plan (passes if any blocks or command reach the game)")
    ap.add_argument("--server", choices=["ollama", "llamacpp", "lmstudio"], default="llamacpp")
    ap.add_argument("--model", default="gpt-oss-20b", help="the local model's name at its server")
    ap.add_argument("--small", help="a small model for Claude Code's haiku calls")
    ap.add_argument("--player", default="spicy_farkel")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--limit", type=float, default=300, help="seconds before a request is given up")
    ap.add_argument("--x", type=int, default=4000)
    ap.add_argument("--z", type=int, default=4000)
    ap.add_argument("--spacing", type=int, default=120)
    args = ap.parse_args()

    os.environ.update(MC_PLAYER=args.player, LOCAL_SERVER=args.server, LOCAL_MODEL=args.model)
    os.environ.setdefault("LOCAL_CTX", "32768")
    if args.small:
        os.environ["LOCAL_SMALL_MODEL"] = args.small
    if args.plan in ("agent", "agent-only"):
        os.environ.setdefault("LOCAL_TOOLS", "Bash,Read,Edit,Write,Agent")
    plan = [(args.prompt, "blocks")] if args.prompt else PLANS[args.plan]
    model = args.model if args.runner == "local" else "claude"
    warm = warm_up() if args.runner == "local" else None
    bridge("cmd", f'tellraw @a {{"text":"Test ({model}): you will be moved before each request.","color":"gold"}}')

    for k, (attempt, (prompt, check)) in enumerate(
            (a, step) for a in range(1, args.repeat + 1) for step in plan):
        if args.player not in bridge("cmd", "list"):
            sys.exit(f"{args.player} is not online.")
        x = args.x + k * args.spacing
        stand_at(args.player, x, args.z)
        offset = stats.EVENTS.stat().st_size
        started = time.time()
        with Monitor() as mon:
            result = run_claude(args.runner, prompt, args.limit)
        took = time.time() - started
        events = events_since(offset)
        passed, expected = judge(check, events, result)
        blocks = [ts(e["ts"]) - e.get("seconds", 0) for e in events if e.get("kind") == "blocks"]
        changes = [ts(e["ts"]) for e in events if (e.get("kind") == "cmd" and not
                   str(e.get("command", "")).startswith(NOT_A_CHANGE)) or (e.get("kind") == "fast" and e.get("done"))]
        usage = result.get("usage") or {}
        row = {
            "ts": stats.now_iso(), "plan": args.plan if not args.prompt else "prompt", "try": attempt,
            "prompt": prompt, "runner": args.runner, "server": args.server if args.runner == "local" else "anthropic",
            "model": model, "small_model": args.small, "warmup_s": warm, "spot": [x, args.z], "passed": passed,
            "blocks_expected": expected,
            "blocks_placed": sum(sum((e.get("cells") or {}).values()) for e in events if e.get("kind") == "blocks"),
            "first_change_s": round(min(blocks + changes) - started, 1) if blocks + changes else None,
            "turn_s": round(took, 1), "model_turns": result.get("num_turns"),
            "input_tokens": (usage.get("input_tokens") or 0) + (usage.get("cache_read_input_tokens") or 0),
            "output_tokens": usage.get("output_tokens"), "agents": result.get("subagent_stats"),
            "reply": result.get("result"), "system": mon.summary(),
        }
        if not passed:
            why = (row["reply"] or "nothing reached the game").splitlines()[0][:90]
            bridge("status", "fail", f"{prompt[:40]}: {why}")
        with OUT.open("a") as fh:
            fh.write(json.dumps(row) + "\n")
        print(json.dumps({k: row[k] for k in ("model", "try", "prompt", "passed", "first_change_s", "turn_s",
                                              "blocks_placed")}), flush=True)


if __name__ == "__main__":
    main()
