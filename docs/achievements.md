# Craft with Claude: achievements and stats

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Every figure here comes from the project's own logs in `app/logs/` (gitignored, kept on this computer):

| Log | What it holds |
|---|---|
| `events.jsonl` (1,473 events) | every prompt heard, command, block batch, undo and fast phrase |
| `turns.jsonl` (512 turns) | each Claude Code turn, with its time, tokens and model |
| `worlds.jsonl` (40 snapshots) | the worlds' sizes and blocks placed |
| `local-model.jsonl` (11 runs) | the first local-model comparison runs (later runs go to `model-tests.jsonl`) |

Time is given as working hours.

## Claude Code on this computer alone

With `app/scripts/claude-local.sh`, Claude Code runs on an open model served on this computer (Ollama in the runs below; llama.cpp is now the default). The tools, hooks, bridge, instant phrases, saved builds and logs stay the same; only the model changes. Nothing in the loop needs the internet:

| Part | Where it runs |
|---|---|
| Model | Ollama or llama.cpp, local |
| Minecraft server | Docker, local |
| Bridge | RCON and a live connection, both local |
| Players | Java on this computer, Bedrock over the home network |

- **Achieved:** Claude Code playing in Minecraft with no internet connection for the model.
  - **Measured by:** every one of the 120 per-second samples of the Claude Code process's connections during a local run showed exactly one connection: Ollama on this computer (`[::1]:11434`). There were none to Anthropic or anywhere else (`lsof`, 2026-12-03). On that setup:
    - a diamond sword reached the player in 86 s;
    - "Put another fallen RuPaul statue where I'm looking" placed 3,377 blocks in 48 s;
    - both ran on Alibaba Qwen3 8B (`qwen3:8b`) on an M1 Pro laptop.
  - **By doing:** a launcher that points Claude Code at Ollama's Anthropic-compatible endpoint, with every agent on the local model. It states the model's real window, turns off update checks and telemetry, and uses a short instructions file.
  - **Why it matters:** it works in a classroom, on a plane or on a locked-down network. Players' words never leave the computer, and there is no per-request cost.
- **Achieved:** a short instructions file made the local model faster and correct.
  - **Measured by:**
    - The prompt fell from about 26,000 to 14,600 tokens.
    - The sword went from 119 s to 86 s.
    - "make it day" replies went from 2 min 12 s to 33 s, and the command is no longer sent twice.
    - The RuPaul request went from a failure after 6.5 min to blocks in 48 s.
  - **By doing:** `app/LOCAL.md`, a one-page version of `CLAUDE.md` with the bridge commands and the saved-build rule. Local sessions read it instead of the full file.
  - **Why it matters:** a small model is held back mostly by how much it has to read. Short, exact instructions make it usable.
- **Achieved:** the instant layer is as fast on a local model.
  - **Measured by:** "make it day" done in 0.04 s, and "put another one there" put a 3,377-block saved statue in the world in 5.7 s, while the model was still reading.
  - **By doing:** fast phrases, saved `.nbt` builds and live placement all run in the hooks and the bridge, outside the model.
  - **Why it matters:** whatever model is chosen, the moments players notice most stay instant.
- **Achieved:** a measured local-versus-Claude comparison.
  - **Measured by:** Claude Opus 5.5 was still much faster: 2.5 s for the sword, about 34 times faster, and 21.6 s for the statue.
  - **By doing:** `app/scripts/model_tests.py`. It runs the same prompts through both setups and logs the timings, the tokens and what reached the game (then in `app/logs/local-model.jsonl`, now in `app/logs/model-tests.jsonl`).
  - **Why it matters:** the choice rests on numbers. A small local model handles commands and saved builds offline. Designed builds still need Claude.

Limits:

- Minecraft checks Java and Bedrock sign-ins with Mojang and Xbox Live when a player joins. A fully offline game would also need the server's offline mode, which isn't set up.
- The model and the server need the internet once, to download.
- Not tested with Wi-Fi off: the evidence so far is the process's connections.
- Anthropic doesn't support Claude Code on non-Claude models.

The measurements behind these are in [2026-12-03-local-models.md](changes/2026-12-03-local-models.md). Later results on OpenAI gpt-oss 20B, with their own achievements, are in [2026-12-03-local-models-day.md](changes/2026-12-03-local-models-day.md).

## Talking from a phone, in any language

The phone page lets someone in the game make requests from their phone, on the home Wi-Fi, with no internet on the phone.

| Achieved | Measured by | By doing |
|---|---|---|
| Requests from a phone with no internet, for a named player | requests sent from a phone and done in the game for that gamertag | a small HTTPS page served by the bridge, asking for the gamertag once |
| Pairing by scanning a code | `app/PHONE.png`, opened on the computer and scanned | `qrencode` writing the address as a QR code that stays on the computer; Claude never sees the address |
| Speech to text on the computer | 0.12–0.18 s a request in English (base model), 0.45 s in Spanish (small model) | whisper.cpp's server, started by `bridge web` |
| Requests in other languages | a typed Spanish request done in the game; a spoken "que se haga de noche" turned into "night" and run at once | Whisper's multilingual model detects the language, and gives an English version that is tried against the instant phrases; anything else goes to Claude as said, marked with its language |
| The translation is shown | "Translated from Spanish: night" on the page and in game chat; Claude's bar says "Translating Spanish to English" | the instant phrase notes it; a rule in `CLAUDE.md` tells Claude to |
| Phone requests on the user's own Claude sign-in | a request that failed with "credit balance too low" | stopping an API key in the shell from reaching the page's Claude runs |

Why it matters: anyone can ask for a build in their own language, standing in the game, from a phone with no data plan, and a known phrase still lands in about a second.

- Two passes for another language: 1.2–1.5 s, against well under a second in English.
- Whisper's translation is rough ("haz que llueva" came out "I ask you"). The page now also matches Spanish, Greek and Hebrew words directly, near-misses included; anything else goes to Claude, which understands those languages well.
- Tested with a synthetic Spanish voice; single words came through worst, so full sentences work best.
- The multilingual model takes about 0.6 GB while the page runs.
- Hold-to-talk still needs checking on more phones; the phone's keyboard microphone in the text box works on any of them.

## The project so far

These figures are from the last full report, over 13.5 working hours. Claude was busy for 7.5 of them. Agents, skills, tests and lines of code are counted as of 4 December 2026.

| | |
|---|---|
| Prompts | 257 in 12 Claude Code sessions |
| Tokens read | about 466 million, 98.1% of them from cache |
| Tokens written | 2.6 million, 874k of them thinking |
| Blocks placed | about 375,000 since logging began (an upper bound) |
| Agents | 50: 22 built in, 28 in five plugins |
| Skills | 170 |
| Research | 47 files, about 133,000 words, 644 linked sources and 181 cited YouTube videos |
| Bridge | 5,672 lines of Python, standard library only |
| Tests | 256, all passing, none needing a server |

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
  - **Why it matters:** "sheep", "set them on fire" and "blow them up" respond at once. This also works on a local model.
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
  - **Why it matters:** secrets stay on the computer. With a local model, the conversation does too.
