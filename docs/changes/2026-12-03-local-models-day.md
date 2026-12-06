# Claude Code on local models: 3 December 2026

> Removed in v2: the local-model session tooling this note describes (`claude-local.sh`, `LOCAL.md`, `model_tests.py`, `local-models.sh` and the rest) is no longer in the project. This is a record of what was measured.

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Branch `llama`. Everything here was measured on one Apple M1 Pro with 32 GB, with no tuning, while it also ran Chrome (4 windows, 23 tabs), about 25 Docker containers, the Minecraft server (5.5 GB) and Claude Code itself.

| Log | Holds |
|---|---|
| `app/logs/saved-builds-tour.jsonl` | every staged test, with system samples |
| `app/logs/local-model.jsonl` | every local run |
| `app/logs/events.jsonl` | what reached the game |

The first runs are in [2026-12-03-local-models.md](2026-12-03-local-models.md). Anthropic doesn't support Claude Code on non-Claude models.

## Summary

Claude Code works as the harness on a local model. Its hooks, tools, permissions, bridge and logs are the same; only an address and a model name change.

Fixed voice phrases, slash commands and saved builds by name now run with no model at all, in about a second. For free-form requests, one model within the memory budget worked: OpenAI gpt-oss 20B, served by llama.cpp with a shared prompt cache, with the change in the game 7 to 8 s after a warm request. Designed builds and agents haven't worked locally yet. The recommendation is a hybrid: local by default, Claude where design matters.

## Decisions

| Decision | Why |
|---|---|
| Claude Code stays the harness; only the model changes | One setup for every model makes comparisons quick and keeps Claude one switch away. |
| Test models in the harness, not by published claims | "Supports tools" labels didn't predict which models could act. A one-minute test does. |
| Only models from labs outside China, and not built on a Chinese base | Required by the user. Alibaba Qwen results are kept as background only. |
| Check Ollama's live library, not memory | New models appear monthly; the ones found this way were newer and better candidates. |
| At most about 15 GB loaded (weights, KV cache and buffers), not by file size | The Mac runs much else. NVIDIA Nemotron 3.5 Lightning (25 GB) was dropped. |
| Name every model with its lab first | So a reader of the stats knows who made each model. |
| Two stages: does it work at all, then compare quantizations | Avoids testing variants of models that can't use tools. |
| One model loaded at a time, a warm-up request first, the same 32k window, three tries | Fair, repeatable comparisons. |
| Pass or fail from the game's own log, not from what the model said | Models claimed success when nothing happened; one was "giving" items to an offline player. |
| 5-minute limit per try | Keeps tests quick, and a slower answer isn't usable in play. |
| Monitor the system during every test | Memory, swap, CPU and the game's TPS matter as much as speed on a shared 32 GB machine. |
| Take everything that doesn't need judgement off the model's path | The biggest and most reliable speed-up, on any model. |
| In local sessions, block prompts the fast path has done, and tell the model with its next prompt | No model time on solved requests, and the model still knows about them. Undo is unaffected. |
| Use the latest llama.cpp and LM Studio | Required by the user; both were current. |
| 2 parallel slots and a shared cache | Parallel slots are what the servers offer; a shared cache keeps the prompt reusable. |
| Map Claude Code's "haiku" to a small model instead of changing agent files | Agents with `model: haiku` follow automatically. |
| Show failures in the world: a red "!" with the reason, by the red beacon | The tests showed failures were often silent. |
| Delete models no longer in use | Disk was 98% full; everything can be downloaded again. |

## How a request is handled

Each request takes the cheapest step that can answer it:

| Step | Examples | Handled by | Time |
|---|---|---|---|
| 1. Slash commands | "slash give me a diamond sword", "slash time set day" | the prompt hook (`fast.py`): the command as said, "me" = the player, spoken items turned into ids | about 1 s, no model |
| 2. Everyday phrases | "sheep", "make them giant", "set them on fire", "blow them up" | the prompt hook | 0.04 s in game |
| 3. Saved builds by name | "Put the hearth house there", "another RuPaul over there" | the prompt hook, then `bridge saved` (every pass, in the order made, only on a whole-name match), then `bridge put` | about 0.6 s, no model |
| 4. The model | anything to interpret, a new shape, a design | Claude Code on the local model, reading `app/LOCAL.md` and, for a design, `bridge brief` | 7 to 15 s warm on gpt-oss for commands |

A local request, step by step:

1. The player speaks or types. Claude Code's prompt hook runs `bridge heard`.
2. If the fast path can do it (steps 1 to 3), it does. In a local session the hook then blocks the prompt, so no model is called, and keeps a note for the model's next prompt.
3. Otherwise the beacon goes up at the crosshair and the status bar shows the request. Claude Code sends the prompt to the local server: about 9k to 15k tokens, of which the server reuses all but about 70 when the cache is warm.
4. The model calls tools: `python3 -m bridge cmd`, `bridge saved`, `bridge put`, `bridge brief`, Write.
5. The bridge does the deterministic work and logs every event.
6. When the turn ends, the Stop hook closes the status. If nothing reached the game, it shows a red "!" with the model's last words.

### Parts

| Part | What it does |
|---|---|
| `app/scripts/claude-local.sh` | Starts Claude Code on a local server (`LOCAL_SERVER=ollama\|llamacpp\|lmstudio`, `LOCAL_MODEL`, `LOCAL_SMALL_MODEL`). Sets the window, turns off thinking and betas, stops nonessential traffic, uses the short system prompt, swaps `CLAUDE.md` for `app/LOCAL.md`, keeps only the needed tools, allows writes under `app/builds/` and blocks fast-path prompts. |
| `app/LOCAL.md` | One page of instructions for local sessions: commands, saved builds, style builds, plain shapes, rules. |
| `bridge saved` (`app/bridge/saved.py`) | Finds the saved build a request names. Passes are files sharing a first word and a footprint. |
| `bridge put` | Places one file or several (a build's passes) at one spot. |
| `bridge brief` (`app/bridge/brief.py`) | Packs a designer's skills by priority into 600 to 2,500 tokens, sized to the model's window. |
| `fast.py` | Slash commands, saved builds by name, the blocked-prompt note. |
| `status.py` | The floating red "!" and the reason, by the beacon. |
| `app/scripts/model_tests.py` | The staged tests (`gate`, `tiers`, `agent`, `agent-only`, `builds`): moves the player to a fresh spot, runs, judges from the log, monitors and shows failures. |
| `app/scripts/monitor.py` | Memory, swap, CPU, the model's memory, the Minecraft container and the server's TPS, every second. |
| llama.cpp `llama-server` (router mode) | Serves gpt-oss 20B and Liquid AI LFM3 1.7B behind one address, each with 2 slots and a shared 32k cache. |

## What was built

- One launcher runs Claude Code on Ollama, llama.cpp's `llama-server` (including router mode) or LM Studio.
- The fast path handles "slash" commands and saved builds by name. Prompts it has done are blocked from the model, and the model is told afterwards.
- `bridge saved` and multi-file `bridge put`: every pass of a saved build from a plain name.
- `bridge brief`: a designer's skills fitted to a small model's window.
- Instructions for local sessions cut from 26k to about 15k tokens.
- A staged test runner with warm-up, one model at a time, repeats, 5-minute limits, pass or fail from the game's log, and system monitoring.
- A visible failure in the world: a red "!" and the reason over the red beacon, also for turns that end with nothing done.
- Three progress pages: the offline capability, model tests and the progress page.
- Tests rose from 200 to 218, all passing.

The library: `python3 -m bridge setup --rag local|openrouter|off` turns on a search of the agents' research, skills and instructions. It is SQLite with keyword search (FTS5) and two embedding models, NVIDIA Nemotron 3 Embed 1B at its full 2048 dimensions (a consumer can take the first 1024 or 512 and re-normalise) and Microsoft E5 base v2 at 768. It runs in a Docker container (compose profile `rag`) and reaches Claude Code over MCP as `search_library`. `app/scripts/local-models.sh` serves the local models with llama.cpp's router: OpenAI gpt-oss 20B and the two embedding models, about 15 GB loaded.

## Accomplishments

- **Achieved:** Claude Code playing Minecraft on a model running on this laptop, with nothing leaving the computer.
  - **Measured by:** 120 of 120 one-second samples of the Claude Code process's connections showed only the local model server. A golden apple was in the player's hand 7.2 to 7.9 s after a warm request.
  - **By doing:** pointing Claude Code at a local Anthropic-compatible endpoint, with a short prompt, a cached prefix and only the tools it needs.
  - **Why it matters:** play is private, works offline and costs nothing per request, with the same tools, hooks and safety rules as with Claude.
- **Achieved:** everyday requests with no model at all.
  - **Measured by:** a whole Claude Code request in 0.6 to 1.0 s for a slash command, "sheep" and a saved build by name, against 30 to 120 s when a local model handled them.
  - **By doing:** matching them in the prompt hook, doing them deterministically, blocking the prompt and telling the model afterwards.
  - **Why it matters:** the moments players notice most are instant on any model, and the model's time goes only to what needs it.
- **Achieved:** a model shortlist based on evidence.
  - **Measured by:** 11 models tested in the harness. Of those from outside China, only OpenAI gpt-oss 20B passed: 3 of 3, in 7.6 to 19 s. Meta Llama 3.1 and 3.2 and Microsoft Phi-4 mini made no usable tool calls.
  - **By doing:** a one-request, three-try stage 1 test, judged from the game's log, with one model loaded at a time.
  - **Why it matters:** labels such as "supports tools" were wrong. Testing in the harness took minutes and avoided a model that can't act.
- **Achieved:** the fastest way to serve the chosen model on this Mac.
  - **Measured by:** a median goal time of 7.9 s on llama.cpp with a shared cache, against 8.9 s on Ollama, 10.2 s on llama.cpp with a split cache and 14.1 s on LM Studio's MLX engine. Output was the same on all four.
  - **By doing:** the same model, window, parallel slots and tries on each server, with cache reuse read from llama-server's logs.
  - **Why it matters:** the serving engine mattered as much as the model. Reusing the shared prompt turns a 22 s first answer into 7 s answers.
- **Achieved:** it fits on a busy 32 GB laptop.
  - **Measured by:** peak use of 29 to 30 GB alongside Chrome (23 tabs), about 25 containers and Minecraft. The game held 19.4 TPS or better (20 is full speed). gpt-oss 20B used about 12 GB loaded.
  - **By doing:** a 15 GB loaded-memory budget, a mixture-of-experts model and per-second monitoring.
  - **Why it matters:** it runs on an ordinary working machine.
- **Achieved:** failures you can see.
  - **Measured by:** a red "!" with the reason over the red beacon for 15 s, on reported failures, on turns that end with nothing done, and on every failed test try.
  - **By doing:** name tags at the beacon (shown on Java and Bedrock), the Stop hook's check of the game log, and the test runner.
  - **Why it matters:** the agent tests showed failures were silent; a player shouldn't have to wonder.

## Findings

1. Tool calling decides it. Meta Llama wrote commands as text, Microsoft Phi-4 mini refused, and Alibaba Qwen2.5 returned nothing.
2. Reading the prompt costs the time, not writing. Claude Code sends 9k to 15k tokens before the model writes a word. Cutting the instructions took the sword from 119 s to 86 s on an 8B model.
3. Mixture-of-experts models fit. gpt-oss 20B runs about 3.6B parameters per token and read the same prompt 3 to 5 times faster than dense 4B to 8B models.
4. With one shared cache, llama-server read 4,537 new tokens once and then only 68 to 75 per request. A split cache (two 16k slots) gave the same output with slower warm answers.
5. MLX was expected to win on a Mac. With this model and prompt it came last.
6. 8-bit wasn't better than 4-bit. Alibaba Qwen3 8B passed 3 of 3 either way, but at 8-bit it was slower and 3 GB bigger.
7. Memory estimates mislead. LM Studio estimated 15.8 GB for gpt-oss and it loaded at 11.3 GB. A 25 GB file would have needed about 27 GB.
8. A small model loaded alongside cost little but did nothing here. Claude Code sent it no background calls in one-shot runs, and the 1.7B model stalled when an agent was routed to it.
9. Small models invented commands for "pot of gold". The name-to-files lookup never misses.
10. Designed builds don't work locally yet. gpt-oss built a "Wright pavilion" that was a plain stone box, with the rules in its prompt and none of them in the result.
11. Agents haven't worked locally yet. On gpt-oss the agent step was skipped once, and the model stopped to ask permission once. On the 1.7B model it stalled.
12. Small models asked permission, skipped steps and wandered off, despite instructions not to.
13. Two runs were invalidated or corrected: a player went offline, and a goal time was mis-measured as 1.1 s (it was 8.4 s).

## Measurements

### Stage 1: does the model work in the harness? ("Give me a golden apple.", warmed, 32k window)

| Model | Lab | Passed | Goal time, median (range) | Loaded |
|---|---|---|---|---|
| OpenAI gpt-oss 20B | OpenAI, US | 3 of 3 | 8.9 s (7.6–19.0) on Ollama | 12.0 GB |
| Microsoft Phi-4 mini | Microsoft, US | 0 of 3 | refused | 7.0 GB |
| Meta Llama 3.1 8B, 3.2 3B, 3.2 1B | Meta, US | 0 of 1 each | no tool calls | 2.6–9.1 GB |
| Alibaba Qwen3 4B / 8B 4-bit / 8B 8-bit (background) | Alibaba, China | 4/4, 3/4, 3/3 | 48 s / 45 s / 51 s | 7.6 / 10.0 / 13.0 GB |
| Alibaba Qwen3 1.7B, Qwen2.5 7B (background) | Alibaba, China | 0 of 1 each | no tool calls | 5.3–6.6 GB |

Not tested: Thinking Machines Inkling 2 mini, NVIDIA Nemotron 3.5 Bolt, Liquid AI LFM3 (only as the small model) and Meta Muse Glimmer. They need a newer Ollama, or llama.cpp or LM Studio.

### Which server (OpenAI gpt-oss 20B, three tries, 2 parallel slots)

| Server | Tries | Median goal |
|---|---|---|
| llama.cpp, shared 32k cache | 22.5, 7.2, 7.9 s | 7.9 s |
| Ollama 0.34.3 | 19.0, 8.9, 7.6 s | 8.9 s |
| llama.cpp, split 16k + 16k | 17.8, 8.4, 10.2 s | 10.2 s |
| LM Studio, MLX | 27.0, 14.1, 10.5 s | 14.1 s |

### One model, or a large and a small one (llama.cpp router)

| Setup | Median goal | Requests to gpt-oss / LFM3 |
|---|---|---|
| Everything on gpt-oss | 11.2 s | 7 / 0 |
| Haiku calls routed to Liquid AI LFM3 1.7B | 9.1 s | 7 / 0 |

### Agent test (Wright pavilion, then the world-check agent, 5-minute limit)

| Try | world-check on | Result |
|---|---|---|
| A1 | gpt-oss | built a 147-block pavilion, first block at 90.6 s; skipped world-check |
| A2 | gpt-oss | stopped to ask permission |
| B1 | Liquid AI LFM3 | re-placed an old grid; world-check ran on LFM3 and stalled; timed out |
| B2 | Liquid AI LFM3 | lost track |

### Machine load

| | Before cleanup | After cleanup |
|---|---|---|
| Swap in use | 28 GB | 10.8 GB |
| Memory used | 27.5 GB | 27.4 GB |
| Still running | | Chrome (23 tabs), about 25 containers, Minecraft |

## Bugs found and fixed

The agent test found six bugs, all in the setup, not the models:

1. `bridge put` lost `--look`, `--at` and `--distance` when `saved` was added. This broke every `put --look`, including the fast path's saved builds. Fixed, with a test.
2. `put` didn't resolve file paths given from the repo root. Fixed.
3. The launcher forced every subagent onto the main model, so haiku routing was ignored. Fixed.
4. A one-shot run couldn't answer permission prompts. Writes and folders under `app/builds/` are now allowed in local sessions.
5. `LOCAL.md` still said designs were out of scope. Fixed.
6. There was no per-try time limit. It's now 5 minutes.

Found earlier:

- The test runner and the bridge disagreed on who "me" was when two players were online. Fixed with a named player.
- Spots over water couldn't take the player. Fixed with nearby fallbacks.
- A false pass when a command's target was offline. Commands now count only if the server confirms them.

## Next

- Can a local model run an agent at all? Next is a test where handing off to an agent is the only job (see [2026-12-03-local-agent-test.md](2026-12-03-local-agent-test.md)).
- A design recipe for small models at the end of `bridge brief`: sizes, two materials, the overhang as numbers.
- Parametric builds: a local model picks a template and sets numbers (`bridge build <name> key=value`).
- The untested models above, through llama.cpp.
- Sending "build me a …" to Claude automatically: the hybrid.
