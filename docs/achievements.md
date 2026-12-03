# Craft with Claude: achievements and stats

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Every figure here comes from the project's own logs in `app/logs/` (gitignored, kept on this computer):

| Log | What it holds |
|---|---|
| `events.jsonl` (1,473 events) | every prompt heard, command, block batch, undo and fast phrase |
| `turns.jsonl` (512 turns) | each Claude Code turn, with its time, tokens and model |
| `worlds.jsonl` (40 snapshots) | the worlds' sizes and blocks placed |
| `local-model.jsonl` (7 runs) | the local-model comparison runs |

Time is given as working hours.

## Headline: it runs on this computer alone

With `app/scripts/claude-local.sh`, Claude Code runs on a model served by Ollama on this computer, and nothing in the loop needs the internet:

| Part | Where it runs |
|---|---|
| Model | Ollama, local |
| Minecraft server | Docker, local |
| Bridge | RCON and a live connection, both local |
| Players | Java on this computer, Bedrock over the home network |

- **Achieved:** Claude Code playing in Minecraft with no internet connection.
  - **Measured by:** during a 2-minute local run, every one of the 120 per-second samples of the Claude Code process's network connections showed exactly one: Ollama on this computer (`[::1]:11434`). There were none to Anthropic or anywhere else (`lsof`, 2026-12-03). On the same setup, a diamond sword reached the player's hand after 1 min 59 s and a 3,377-block statue was placed from a saved build after 2 min 6 s.
  - **By doing:** a launcher that points Claude Code at Ollama's Anthropic-compatible endpoint. It runs every agent on the local model, states the model's real context window, trims the prompt to fit, and turns off update checks and telemetry.
  - **Why it matters:** it works in a classroom, on a plane or on a locked-down network. A player's words never leave the computer, and there is no per-request cost.
  - **Caveats:**
    - These samples cover only the Claude Code process.
    - It has not been tried with Wi-Fi switched off.
    - The first download of the model and the server needs the internet, once.
    - Anthropic doesn't support Claude Code on non-Claude models.
- **Achieved:** the instant layer is the same speed on a local model.
  - **Measured by:**
    - "make it day" done in 0.08 s on the local model (0.03 s on Claude).
    - "put another one there" put a 3,377-block saved statue in the world within 10 s, while the local model was still reading its prompt.
  - **By doing:** fast phrases, saved `.nbt` builds and live placement all run outside the model, in hooks and the bridge.
  - **Why it matters:** whatever model is chosen, the moments players notice most stay instant.
- **Achieved:** an honest local-versus-Claude comparison on the same requests.
  - **Measured by:** Claude Opus 5.5 handed over the sword in 2.5 s against the local model's 119 s, about 48 times faster. Claude placed "another fallen RuPaul statue" in 21.6 s. The local model failed that request after 6.5 min: it didn't know saved builds exist and sent an empty spec three times.
  - **By doing:** `app/scripts/bench_local.py`. It runs the same prompts through both setups and logs the timings, the tokens and what reached the game.
  - **Why it matters:** the choice rests on numbers. A small local model handles fixed commands and saved builds offline. Designed builds need Claude.

## Local model runs (Apple M1 Pro, 32 GB; qwen3:8b, 40,960-token window)

| Request | Local qwen3 8B | Claude Opus 5.5 |
|---|---|---|
| "make it day" | game changed in 0.08 s (fast phrase); reply after 2 min 12 s; the command was sent twice | 0.03 s; reply after 4.8 s |
| "put another one there" | 3,377 blocks in 10 s; reply after 1 min 51 s | the same hook |
| "Give me a diamond sword." | 1 min 59 s | 2.5 s |
| "Put the saved build app/builds/fallen_rupaul.nbt where I'm looking." | 2 min 6 s | not run |
| "Put another fallen RuPaul statue where I'm looking." | failed after 6.5 min | 21.6 s |

Nearly all of the local wait is the model reading its prompt (13k to 26k tokens, at about 220 tokens a second) before it writes a word. See `docs/changes/2026-12-03-local-models.md`.

## The project so far

These figures are from the last full report, over 13.5 working hours. Claude was busy for 7.5 of them.

| | |
|---|---|
| Prompts | 257 in 12 Claude Code sessions |
| Tokens read | about 466 million, 98.1% of them from cache |
| Tokens written | 2.6 million, 874k of them thinking |
| Blocks placed | about 375,000 since logging began (an upper bound) |
| Agents | 48: 21 built in, 27 in five plugins |
| Skills | 164 |
| Research | 47 files, about 133,000 words, 644 linked sources and 181 cited YouTube videos |
| Bridge | 4,188 lines of Python, standard library only |
| Tests | 180, all passing, none needing a server |

- **Achieved:** the first block of a designed build appears 6.3 times sooner.
  - **Measured by:** time to first block fell from 7 min 33 s to 1 min 12 s on the same Water Lilies request.
  - **By doing:**
    - a beacon at the crosshair the moment a prompt arrives;
    - a sketch put in before any design work;
    - builders that hand over blocks, not code;
    - builds that grow layer by layer.
  - **Why it matters:** players see work start straight away instead of waiting in silence.
- **Achieved:** common spoken commands are effectively instant.
  - **Measured by:** a median of 0.07 s, down from about 5 s.
  - **By doing:** phrase matching in the prompt hook, before any model runs.
  - **Why it matters:** "sheep", "set them on fire" and "blow them up" feel like a game, not a queue. It also holds offline (see above).
- **Achieved:** blocks go into the world about 25 times faster.
  - **Measured by:** the same synthetic landscape, timed over RCON and over the live connection.
  - **By doing:** one call for every position of a block type, through the local `mcpq` plugin, with RCON as the fallback.
  - **Why it matters:** big builds land in seconds, and grow visibly as they go.
- **Achieved:** any build can be repeated in seconds.
  - **Measured by:** a 3,377-block statue repeated in 10 s.
  - **By doing:** every placed grid is saved as a standard Minecraft structure file (`.nbt`).
  - **Why it matters:** "put another one there" needs no model at all, local or Claude.
- **Achieved:** worlds can be versioned and reset safely.
  - **Measured by:** worlds v1 to v5, each kept with its own build list and undo, and 15 archives; nothing has been deleted.
  - **By doing:** a world folder per version, selected by one setting.
  - **Why it matters:** the world can be reset after a release without losing the old one.
- **Achieved:** every claim here can be checked.
  - **Measured by:** the four logs above.
  - **By doing:** every bridge action is logged as it happens, and Claude Code's transcripts are copied into `turns.jsonl` when each turn ends.
  - **Why it matters:** speed-ups and comparisons are measured, not guessed.
- **Achieved:** passwords, addresses and sign-in tokens never enter the conversation.
  - **Measured by:** 9 actions stopped by permission rules, and no secret printed.
  - **By doing:** deny rules on secret files, and a bridge that reads them itself.
  - **Why it matters:** with a local model, even the conversation itself now stays on the computer.
