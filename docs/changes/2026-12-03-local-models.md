# Claude Code on a local model

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Branch `llama`. **Claude Code is still the harness**: the same tools, hooks, bridge, fast path, saved builds and logs, with only the model swapped. Claude Code can run on a model served by Ollama on this computer, so a request never leaves it. Anthropic does not support this ("doesn't support routing Claude Code to non-Claude models through any gateway"), so anything that breaks is ours.

## How to run it

```sh
app/scripts/claude-local.sh                      # interactive, on qwen3:8b
LOCAL_MODEL=gemma3:12b app/scripts/claude-local.sh
app/scripts/claude-local.sh -p "Give me a diamond sword."
```

The script:

- **Model copy.** It makes `craft-<model>`, a copy of the model with its whole context window switched on. Ollama otherwise serves only a few thousand tokens.
- **Endpoint.** It points Claude Code at Ollama's Anthropic-compatible endpoint (`/v1/messages`), which streams and handles tool calls.
- **Models.** Every model alias and every subagent runs on that model.
- **Fitting the window.** It states the real window (`CLAUDE_CODE_MAX_CONTEXT_TOKENS`) and turns off thinking and beta fields. It uses the short system prompt and keeps only Bash, Read, Edit and Write, with no MCP tools.
- **Short instructions.** It reads `app/LOCAL.md`, a one-page version, instead of `CLAUDE.md` (`CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`, `--append-system-prompt-file`). It also leaves the per-machine parts out of the system prompt, so the model server can reuse its reading of it from one request to the next (`--exclude-dynamic-system-prompt-sections`).
- **Traffic.** It stops update checks and telemetry (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`).

Everything is set in that one process's environment. A normal `claude` keeps using Anthropic, and the hooks (fast path, beacon, status, logs) work the same on both, because they don't use a model.

`app/scripts/bench_local.py local|claude "<prompt>" ...` runs each prompt as one `claude -p` turn and records the results in `app/logs/local-model.jsonl` and as `local_model_run` events. Each run records:

- wall time and time to first token;
- model turns and tokens;
- the reply;
- what reached the game.

## First measurements

Setup: an Apple M1 Pro with 32 GB, `qwen3:8b` (Q4_K_M, 40,960-token window) against Claude Opus 5.5, in world-v5 with one player online. Each request ran once.

| Request | Local qwen3 8B | Claude Opus 5.5 |
|---|---|---|
| "make it day" (fast phrase) | done by the hook in **0.08 s**; reply after 2 min 12 s, and the model ran the command a second time | done by the hook in **0.03 s**; reply after 4.8 s |
| "put another one there" (fast phrase, saved `.nbt`) | done by the hook in 0.03 s; **3,377 blocks in the world in 10 s**; reply after 1 min 51 s | (the same hook) |
| "Give me a diamond sword." | sword after **1 min 59 s** (2 min 15 s in all) | sword after **2.5 s** (7.1 s in all) |
| "Put the saved build app/builds/fallen_rupaul.nbt where I'm looking." | 3,377 blocks after **2 min 6 s** (2 min 44 s in all) | not run |
| "Put another fallen RuPaul statue where I'm looking." | **failed**: it didn't know saved builds exist, sent an empty box spec three times, and ran out of turns after 6.5 min | 3,377 blocks after **21.6 s** (26.5 s in all) |

- **Reading the prompt is almost all of the wait.** Every first request carries about 13,000 to 26,000 tokens (the system prompt, tools and `CLAUDE.md`). The 8B model reads them in about 110 to 120 s before writing anything, about 220 tokens a second. Writing the answer is quick.
- **Anything deterministic is as fast as ever.** The fast path, saved `.nbt` builds and bridge commands run the same on either model. So does live placement: 3,377 blocks in about 10 s.
- **Judgement is what a small local model lacks.** It followed an exact instruction, but it missed what a request implied (a saved build) and ignored the note that the fast path had already done the job.

## With the short instructions

With `app/LOCAL.md` in place of `CLAUDE.md`, every local request worked:

- **Diamond sword:** 1 min 26 s.
- **"Put another fallen RuPaul statue where I'm looking":** blocks after 48 s. This had failed before.
- **"make it day":** reply after 33 s, with the command no longer sent twice.
- **"put another one there":** 3,377 blocks after 5.7 s.

The first request carried about 14,600 tokens, against 26,000 with `CLAUDE.md`. The full table is in `docs/achievements.md`.

## Achievements (first runs, before the short instructions)

- **Achieved:** Claude Code running entirely on this computer, with no request leaving it.
  - **Measured by:** a diamond sword in the player's hand after 1 min 59 s, and a 3,377-block saved statue placed after 2 min 6 s, both on `qwen3:8b` through Ollama.
  - **By doing:** a launcher that points Claude Code at Ollama's Anthropic-compatible endpoint with the model's full window and a trimmed prompt.
  - **Why it matters:** the project can run with no network at all. That suits a classroom, a plane, or anyone who wants nothing to leave the computer.
- **Achieved:** instant actions stay instant on any model.
  - **Measured by:** "make it day" done in 0.08 s, and a repeat of a 3,377-block statue in the world within 10 s, with the local model still reading its prompt.
  - **By doing:** keeping the fast path, saved `.nbt` builds and live placement outside the model.
  - **Why it matters:** the slow part of a local model never touches the moments players notice most.
- **Achieved:** a measured comparison on the same requests, recorded in `app/logs/local-model.jsonl`.
  - **Measured by:** Claude was about 48 times faster to the sword (2.5 s against 119 s). It also completed the request that the local model failed.
  - **By doing:** a script that runs the same prompts through both setups and logs the timings, the tokens and what reached the game.
  - **Why it matters:** the choice between local and Claude rests on numbers. A small local model suits fixed commands and saved builds. Designed builds still need Claude.

## Next steps

- **A faster or bigger model.** A model better at tool use (Ollama's examples include qwen3.5 and gemma4) or a bigger one would close part of the judgement gap. It needs a download, and nothing has been downloaded yet.
- **A mixed setup.** Claude would run the session and a local model the small jobs, through a gateway such as LiteLLM. That is not set up yet.
