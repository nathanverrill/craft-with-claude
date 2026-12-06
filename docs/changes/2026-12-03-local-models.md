# Claude Code on a local model: first runs

> Removed in v2: the local-model session tooling this note describes (`claude-local.sh`, `LOCAL.md`, `model_tests.py`, `local-models.sh` and the rest) is no longer in the project. This is a record of what was measured.

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Branch `llama`. Claude Code can run on a model served by Ollama on this computer, so a request never leaves it. Claude Code is still the harness: the same tools, hooks, bridge, fast path, saved builds and logs. Only the model changes. Anthropic does not support this ("doesn't support routing Claude Code to non-Claude models through any gateway"), so anything that breaks is ours to fix.

The rest of the day's work, with more models and servers, is in [2026-12-03-local-models-day.md](2026-12-03-local-models-day.md).

## How to run it

```sh
app/scripts/claude-local.sh                      # interactive, on qwen3:8b
LOCAL_MODEL=gemma3:12b app/scripts/claude-local.sh
app/scripts/claude-local.sh -p "Give me a diamond sword."
```

The script:

- makes `craft-<model>`, a copy of the model with its whole context window switched on (Ollama otherwise serves only a few thousand tokens);
- points Claude Code at Ollama's Anthropic-compatible endpoint (`/v1/messages`), which streams and handles tool calls;
- runs every model alias and every subagent on that model;
- states the real window (`CLAUDE_CODE_MAX_CONTEXT_TOKENS`), turns off thinking and beta fields, uses the short system prompt and keeps only Bash, Read, Edit and Write, with no MCP tools;
- reads `app/LOCAL.md`, a one-page version, instead of `CLAUDE.md` (`CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`, `--append-system-prompt-file`), and leaves the per-machine parts out of the system prompt so the model server can reuse its reading of it between requests (`--exclude-dynamic-system-prompt-sections`);
- stops update checks and telemetry (`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`).

All of this is set in that one process's environment. A normal `claude` keeps using Anthropic. The hooks (fast path, beacon, status, logs) work the same on both, because they don't use a model.

`app/scripts/model_tests.py` (then `bench_local.py`) runs each prompt as one `claude -p` turn and records it in `app/logs/local-model.jsonl` and as `local_model_run` events: wall time, time to first token, model turns, tokens, the reply and what reached the game.

## Measurements

Apple M1 Pro with 32 GB, Alibaba Qwen3 8B (`qwen3:8b`, Q4_K_M, 40,960-token window) against Claude Opus 5.5, in world-v5 with one player online. Each request ran once. Times run from the prompt to the change in the game; the whole turn is in brackets.

| Request | Local, full `CLAUDE.md` | Local, `app/LOCAL.md` | Claude Opus 5.5 |
|---|---|---|---|
| "make it day" (fast phrase) | 0.08 s (2 min 12 s; the model ran the command a second time) | 0.04 s (33 s) | 0.03 s (4.8 s) |
| "put another one there" (fast phrase, saved `.nbt`) | 3,377 blocks in 10 s (1 min 51 s) | 3,377 blocks in 5.7 s (38 s) | the same hook, no model |
| "Give me a diamond sword." | 1 min 59 s (2 min 15 s) | 1 min 26 s (1 min 39 s) | 2.5 s (7.1 s) |
| "Put another fallen RuPaul statue where I'm looking." | failed: it didn't know saved builds exist, sent an empty box spec three times and ran out of turns after 6.5 min | 48 s (1 min 10 s) | 21.6 s (26.5 s) |
| "Put the saved build app/builds/fallen_rupaul.nbt where I'm looking." | 2 min 6 s (2 min 44 s) | not run | not run |

- Reading the prompt is almost all of the wait. Every first request carried about 13,000 to 26,000 tokens (the system prompt, tools and `CLAUDE.md`). The 8B model read them in about 110 to 120 s, about 220 tokens a second, before writing anything. Writing the answer is quick.
- `app/LOCAL.md` cut the first request from about 26,000 to about 14,600 tokens, and every local request then worked.
- Anything deterministic runs the same on either model: the fast path, saved `.nbt` builds, bridge commands and live placement (3,377 blocks in about 10 s).
- Claude was about 48 times faster to the sword (2.5 s against 119 s) and completed the request the local model first failed.
- With the full `CLAUDE.md`, the small model followed exact instructions but missed what a request implied (a saved build) and ignored the note that the fast path had already done the job.

The achievements from these runs are in [docs/achievements.md](../achievements.md).

## Next steps

- A model better at tool use (Ollama's examples include qwen3.5 and gemma4) or a bigger one. This needs a download; nothing has been downloaded yet.
- A mixed setup: Claude runs the session and a local model the small jobs, through a gateway such as LiteLLM. Not set up yet.
