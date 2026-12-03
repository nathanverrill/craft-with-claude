"""Ask for every saved build in plain words, one at a time, each on its own empty spot.

    python3 app/scripts/tour_saved_builds.py local [--plan builds|quick] [--model qwen3:8b]
        [--player spicy_farkel] [--x 4000 --z 4000 --spacing 170] [--only N ...]

With --model, every other Ollama model is unloaded first and one throwaway request warms the
model up (loads it and reads Claude Code's prompt once), so the timed requests measure a warm
model, one model in memory at a time.

Before each request the player ("me") is moved to a fresh spot, standing on the ground and
looking down at it a few blocks ahead, the way someone walks somewhere and says "put X there".
Then the request runs as one Claude Code turn (app/scripts/bench_local.py) and this records:
whether the right files went in, the blocks placed against the blocks in those files, the time
to the first block, the time the bridge took to place them, and the whole turn. One line per
request in app/logs/saved-builds-tour.jsonl. Everything placed is in `bridge list` for undo.
"""
import argparse
import os
import re
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "app/scripts"))
import bench_local  # noqa: E402  (also puts the bridge on the path and moves into app/)
from monitor import Monitor  # noqa: E402
from bridge import cube, stats  # noqa: E402

OUT = stats.LOGS / "saved-builds-tour.jsonl"

# (what a person says, the saved files that make up that build)
PLAN = [
    ("Put the Banksy wall there.", ["banksy_wall"]),
    ("Put the girl with the balloon there.", ["girl_with_balloon_detailed", "girl_with_balloon"]),
    ("Drop the Bear Run waterfall there.", ["bear_run_rock_and_banks", "bear_run_water", "bear_run_ledge_falls",
                                            "bear_run_texture_and_weathering", "bear_run_planting"]),
    ("Put Bob the Drag Queen there.", ["bob_the_drag_queen_pass1", "bob_the_drag_queen_pass2",
                                       "bob_the_drag_queen_pass3", "bob_the_drag_queen_pass4",
                                       "bob_the_drag_queen_fix"]),
    ("Put the countdown set right there.", ["countdown_set_p1_floor", "countdown_set_p2_boards",
                                            "countdown_set_p3_people", "countdown_set_p4_lights"]),
    ("Put the dinner wrap house there.", ["dinner_wrap_house"]),
    ("Put Fallingwater there.", ["fallingwater"]),
    ("Put the small Fallingwater house there.", ["fallingwater_house_pass_1", "fallingwater_house_pass_2",
                                                 "fallingwater_house_pass_3", "fallingwater_house_pass_4",
                                                 "fallingwater_panes"]),
    ("Put George Russell in drag there.", ["george_russell_in_drag_copy"]),
    ("Put the gold keeper's cottage there.", ["gold_keeper_s_cottage_p1_base_frame", "gold_keeper_s_cottage_p2_roof",
                                              "gold_keeper_s_cottage_p3_details", "gold_keeper_s_cottage_p4_garden",
                                              "gold_keeper_s_cottage_p5_interior", "gold_keeper_s_cottage_door_fix"]),
    ("Put the hearth house there.", ["hearth_house_pass1", "hearth_house_pass2", "hearth_house_pass3",
                                     "hearth_house_pass4"]),
    ("Put the ice track there.", ["ice_track"]),
    ("Put the mesa over there.", ["mesa_p1_body", "mesa_p2_strata", "mesa_p3_talus_path_hoodoos",
                                  "mesa_p4_planting"]),
    ("Put the pot of gold there.", ["pot_of_gold"]),
    ("Put the rainbow there.", ["rainbow_arch", "rainbow_soft_edges_and_clouds"]),
    ("Put the RuPaul statue there.", ["rupaul_statue_plinth_and_massing", "rupaul_statue_gown_and_hair",
                                      "rupaul_statue_face_by_raven", "rupaul_statue_detail_and_highlights"]),
    ("Put the giant RuPaul statue there.", ["rupaul_statue_x3"]),
    ("Put Valtteri Bottas in drag there.", ["valtteri_bottas_in_drag_pass1", "valtteri_bottas_in_drag_pass2",
                                            "valtteri_bottas_in_drag_pass3", "valtteri_bottas_in_drag_pass4"]),
    ("Put the Bottas god statue there.", ["bottas_god_p1_0", "bottas_god_p1_1", "bottas_god_p1_2",
                                          "bottas_god_p2_0", "bottas_god_p2_1", "bottas_god_p2_2",
                                          "bottas_god_p3_0", "bottas_god_p3_1", "bottas_god_p3_2",
                                          "bottas_god_p4_0", "bottas_god_p4_1", "bottas_god_p5_0",
                                          "bottas_god_p6_1", "bottas_god_p6_2"]),
    ("Put the Rwanda F1 circuit there.", ["rwanda_f1_circuit"]),
]

# Stage 1: can the model work in Claude Code's harness at all? One request that needs one tool call.
GATE = [("Give me a golden apple.", "cmd:give .*golden_apple")]

# The tiers a player uses, fastest first. The first three are done by the fast path with no
# model at all (a local session blocks the prompt once it is done); the fourth needs the model.
TIERS = [
    ("slash give me a diamond sword", "cmd:give .*diamond_sword"),
    ("sheep", "fast"),
    ("Put the hearth house there.", ["hearth_house_pass1", "hearth_house_pass2", "hearth_house_pass3",
                                     "hearth_house_pass4"]),
    ("Make a little stone platform right there.", "blocks"),
    ("Build a little Frank Lloyd Wright style pavilion right there.", "grid"),
]

# The agent tier: a design from a real person's packed skills, built, then checked by the
# world-check agent (model: haiku, so it runs on whatever haiku is mapped to).
AGENT = [("Build a little Frank Lloyd Wright style pavilion right there.", "grid")]

# Quick tests for comparing models, one of each kind of request a player makes:
# a plain game command, a saved build by name, a build saved in passes, and a new plain shape.
QUICK = [
    ("Give me a diamond sword.", "cmd:give .*diamond_sword"),
    ("Put the pot of gold there.", ["pot_of_gold"]),
    ("Put the hearth house there.", ["hearth_house_pass1", "hearth_house_pass2", "hearth_house_pass3",
                                     "hearth_house_pass4"]),
    ("Make a little stone platform right there.", "blocks"),
]


def bridge(*args: str) -> str:
    return subprocess.run([sys.executable, "-m", "bridge", *args], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip()


def cells_in(names: list[str]) -> dict[str, int]:
    return {n: len(cube.read_nbt((ROOT / f"app/builds/{n}.nbt").read_bytes())[1]) for n in names}


def stand_at(player: str, x: int, z: int) -> str:
    """Move the player onto the ground at x z, facing south, looking a few blocks ahead."""
    for dx, dz in ((0, 0), (40, 0), (-40, 0), (0, 40), (0, -40), (80, 80), (-80, -80)):
        reply = bridge("cmd", f"spreadplayers {x + dx} {z + dz} 0 1 false {player}")
        if reply.startswith("Spread"):  # not over water or in a wall
            break
    time.sleep(8)  # let the chunks load before looking at them
    bridge("cmd", f"execute as {player} at @s run tp @s ~ ~ ~ 0 22")
    time.sleep(1)
    return bridge("pose", player)


def ts(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def only_this_model(model: str) -> float:
    """Unload every other model, then warm this one up. Returns the warm-up's seconds."""
    for line in subprocess.run(["ollama", "ps"], capture_output=True, text=True).stdout.splitlines()[1:]:
        if line.split():
            subprocess.run(["ollama", "stop", line.split()[0]], capture_output=True)
    began = time.time()
    subprocess.run([str(ROOT / "app/scripts/claude-local.sh"), "-p", "Reply with the single word OK.",
                    "--max-turns", "1"], cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    return round(time.time() - began, 1)


def judge(check, events: list[dict], labels: list[str], placed: int) -> tuple[bool, int]:
    """Did the request do what it asked? Returns (passed, blocks expected)."""
    if isinstance(check, list):
        expected = cells_in(check)
        if check[0].startswith("girl_with"):  # two versions of one picture: either will do
            return any(n in labels for n in check), max(expected.values())
        total = sum(expected.values())
        return all(n in labels for n in check) and placed >= total, total
    if check == "blocks":
        return placed > 0, 0
    if check == "grid":  # a designed build: the model wrote a grid and put it
        return placed > 0, 0
    if check == "fast":
        return any(e.get("kind") == "fast" and e.get("done") for e in events), 0
    pattern = check.split(":", 1)[1]  # the command, and the server saying it worked
    return any(re.search(pattern, e.get("command") or "") and "No player" not in (e.get("reply") or "")
               and "No entity" not in (e.get("reply") or "") for e in events if e.get("kind") == "cmd"), 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runner", choices=bench_local.RUNNERS)
    ap.add_argument("--plan", choices=["builds", "quick", "gate", "tiers", "agent"], default="builds")
    ap.add_argument("--limit", type=float, default=300, help="seconds before a request is given up")
    ap.add_argument("--model", help="the local model: an Ollama tag, or the name the llamacpp/lmstudio server uses")
    ap.add_argument("--server", choices=["ollama", "llamacpp", "lmstudio"], default="ollama",
                    help="what serves the local model (the server must already have it loaded unless ollama)")
    ap.add_argument("--small", help="a second, small model for Claude Code's background (haiku) calls")
    ap.add_argument("--player", default="spicy_farkel", help="who is moved, and who 'me' is")
    ap.add_argument("--x", type=int, default=4000)
    ap.add_argument("--z", type=int, default=4000)
    ap.add_argument("--spacing", type=int, default=170)
    ap.add_argument("--only", type=int, nargs="*", help="plan numbers to run (from 1)")
    ap.add_argument("--repeat", type=int, default=1, help="run the plan this many times")
    args = ap.parse_args()
    os.environ["MC_PLAYER"] = args.player  # the bridge, the hooks and the model's commands all use it
    if args.model:
        os.environ["LOCAL_MODEL"] = args.model
    os.environ["LOCAL_SERVER"] = args.server
    if args.small:
        os.environ["LOCAL_SMALL_MODEL"] = args.small
    os.environ.setdefault("LOCAL_CTX", "32768")  # the same window for every model
    plan = {"quick": QUICK, "gate": GATE, "tiers": TIERS, "agent": AGENT}.get(args.plan, PLAN)
    if args.plan == "agent":
        os.environ.setdefault("LOCAL_TOOLS", "Bash,Read,Edit,Write,Agent")  # it hands the check to an agent
    model = os.environ.get("LOCAL_MODEL", "qwen3:8b") if args.runner == "local" else "claude"
    warm = only_this_model(model) if args.runner == "local" else None
    bridge("cmd", f'tellraw @a {{"text":"Test ({model}): you will be moved to a new spot before each request.",'
                  f'"color":"gold"}}')
    runs = [(r, i, p, c) for r in range(args.repeat) for i, (p, c) in enumerate(plan, 1)]
    for k, (rep, i, prompt, check) in enumerate(runs):
        if args.only and i not in args.only:
            continue
        x = args.x + k * args.spacing
        if args.player not in bridge("cmd", "list"):
            sys.exit(f"{args.player} is not online: stopping, since nothing measured now would be fair.")
        pose = stand_at(args.player, x, args.z)
        offset = stats.EVENTS.stat().st_size
        began = time.time()
        with Monitor() as mon:
            row = bench_local.run(args.runner, prompt, max_turns=40, limit=args.limit)
        events = bench_local.events_since(offset)
        puts = [e for e in events if e.get("kind") == "blocks"]
        placed = sum(sum((e.get("cells") or {}).values()) for e in puts)
        labels = [e.get("label") for e in puts]
        first = min((ts(e["ts"]) - e.get("seconds", 0) for e in puts), default=None)
        game = [ts(e["ts"]) for e in events if (e.get("kind") == "cmd" and not e.get("command", "").startswith(
            ("spreadplayers", "execute as", "tellraw", "list", "tps", "data get"))
            and "No player" not in (e.get("reply") or "")) or (e.get("kind") == "fast" and e.get("done"))]
        passed, expected = judge(check, events, labels, placed)
        result = {
            "plan": args.plan, "n": i, "try": rep + 1, "prompt": prompt, "runner": args.runner, "model": model,
            "server": args.server if args.runner == "local" else "anthropic", "small_model": args.small,
            "models": row["models"], "warmup_s": warm, "player": args.player, "spot": [x, args.z],
            "pose": pose.splitlines()[0] if pose else None,
            "check": check, "files_put": labels, "passed": passed,
            "blocks_expected": expected, "blocks_placed": placed,
            "first_block_s": round(first - row["started"], 1) if first else None,
            "first_command_s": round(min(g for g in game if g >= row["started"]) - row["started"], 1)
            if any(g >= row["started"] for g in game) else None,
            "placing_s": round(sum(e.get("seconds", 0) for e in puts), 1),
            "turn_s": row["wall_s"], "ttft_s": row["ttft_s"], "model_turns": row["model_turns"],
            "error": row["error"], "input_tokens": row["input_tokens"], "output_tokens": row["output_tokens"],
            "reply": row["reply"], "system": mon.summary(), "subagents": row.get("subagents"),
        }
        if not passed:  # show it in the game: a red "!" with what went wrong
            why = (row["reply"] or "nothing reached the game").splitlines()[0][:90]
            bridge("status", "fail", f"{prompt[:40]}: {why}")
        with OUT.open("a") as fh:
            fh.write(json.dumps(result) + "\n")
        stats.log_event("saved_build_tour", **{k: result[k] for k in
                        ("plan", "n", "prompt", "model", "passed", "blocks_expected", "blocks_placed",
                         "first_block_s", "placing_s", "turn_s")})
        print(json.dumps({k: result[k] for k in ("server", "model", "n", "prompt", "passed", "files_put", "blocks_expected",
                                                 "blocks_placed", "first_block_s", "first_command_s", "turn_s",
                                                 "system")}),
              flush=True)


if __name__ == "__main__":
    main()
