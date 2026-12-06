# Can an agent run on a local model?

> Removed in v2: the local-model session tooling this note describes (`claude-local.sh`, `LOCAL.md`, `model_tests.py`, `local-models.sh` and the rest) is no longer in the project. This is a record of what was measured.

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The agent hand-off works locally, but the agent didn't do its job. In three tries the main model handed off to the `world-check` agent every time, the agent ran with its own prompt on the local model, and its answer came back. Claude Code counted 2 of 3 as successes, but 0 of 3 checked the build. Most causes are in the setup and can be fixed; a few are the model's own.

## Setup

- Request, one turn of `claude -p`: "Use the world-check agent to check the flw_pavilion build in app/builds/flw_pavilion/." There is no design or building: the only job is the hand-off. `flw_pavilion` is a 7 × 3 × 7 grid that gpt-oss wrote in an earlier test.
- Models: OpenAI gpt-oss 20B for both the main session and the agent. `world-check` is `model: haiku`, and haiku was mapped to gpt-oss for this test. Served by llama.cpp's router with a shared 32k cache and 2 slots.
- Harness: Claude Code through `app/scripts/claude-local.sh`, with the short system prompt plus `app/LOCAL.md` instead of `CLAUDE.md`; the tools Agent, Bash, Edit, Read and Write; writes allowed under `app/builds/`.
- Capture: `app/scripts/capture_proxy.py` sat between Claude Code and llama-server, passed every request through unchanged and saved a copy: 46 requests in `app/logs/captures/`, not in git.
- Runner: `app/scripts/model_tests.py --plan agent-only --repeat 3`, with a 5-minute limit per try and the system monitored throughout. Tries were judged first by Claude Code's own counts (agents spawned and completed), then by reading the captures.

## What the model was sent

| Request | System prompt | Tools offered | First message | Tokens in |
|---|---|---|---|---|
| Main session | 8,414 characters: Claude Code's short prompt plus `LOCAL.md` | Agent (5,322 characters of definition), Bash (4,262), Read (1,975), Edit (1,006), Write (663) | environment (4.3k characters), then the list of all available agents (19.8k characters), then the request | about 5,600 |
| world-check agent | 3,184 characters: Claude Code's agent preamble plus the body of `.claude/agents/world-check.md` | the same five, including Agent | environment plus the main model's one-line task (2k characters) | about 3,800 |
| Agent, after its first tool call | same | same | the full agent list again (18.9k characters) | read from cache |

- After the first request, each request read only 5 to 190 new tokens from outside the cache.
- The agent list, about 5k tokens describing 25+ agents, is the largest single part of every prompt. It is sent to the agent too, which can't use most of it.

## What happened

1. The main model calls the Agent tool with `subagent_type: world-check` and a one-line task such as "Check the flw_pavilion build … using grid file app/builds/flw_pavilion/".
2. Claude Code starts the agent in the background and tells the main model "Async agent launched successfully".
3. The main model replies at once ("World-check … started", "I'll let you know when it finishes") while the agent works on the second slot.
4. The agent:

   | Try | What the agent did |
   |---|---|
   | 1 | Tried to read `/absolute/path/to/app/builds/flw_pavilion/grid.txt` and `/absolute/path/to/…/README.md`. Grepped for "validate". Listed the folder correctly, then read the grid at `/absolute/path/to/…`. Searched outside the project (refused). Gave up: "I don't have permission to read…" |
   | 2 | Tried to read `/workspace/WORLD_CONFIG.md`. Gave up: "I don't have permission to read WORLD_CONFIG.md". |
   | 3 | Listed the folder. Grepped the parent folder for a "world-check script" (refused). Wrote a Python script (refused). Tried to read `/root/app/world_check.py`. Gave up. |

5. The agent's report reaches the main model, which replies:

   | Try | Reply | Time |
   |---|---|---|
   | 1 | After the agent failed, it searched for the folder, read the grid, then placed the build in the world ("I placed the flw_pavilion build…"), which wasn't asked. | 127 s, 10 turns |
   | 2 | Passed on the failure: "I couldn't read WORLD_CONFIG.md…". | 42 s |
   | 3 | Searched the repo for a "world-check script", read `world-check.md`, then read the test runner's own source. It invented `bridge agent world-check`, filled its 32k window and was compacted three times until the 5-minute limit. | timed out |

The machine peaked at 29.4 GB, and Minecraft held 19.2 TPS or better.

## Why it failed

In the setup (fixable):

1. Paths. The Read tool needs absolute paths. The agent guessed them (`/absolute/path/to/`, `/workspace/`, `/root/`) instead of using the working directory in its environment message. Reads outside the project were refused, and the agent took the refusal as "no permission".
2. `world-check`'s instructions are out of date. They tell it to read "the generator, … the emitted command file, and any preview renders". Builds are grids now, so it looked for scripts and files that don't exist. This would mislead Claude too.
3. The agent list, about 5k tokens of 25+ agents, goes to the main model and again to the agent. Most of it is irrelevant, and it fills the 32k window.
4. The agent gets the Agent tool, which it doesn't need: more prompt, and a chance to nest agents.
5. Background hand-off. The main model was told "launched" and had to wait for the report. A small model replied early and then improvised: in try 1 it placed the build.
6. A 32k window is small for agent work. Try 3 compacted three times and never recovered. gpt-oss supports far more; the memory cost of a bigger window hasn't been measured.
7. Permissions. Reads outside the project, compound shell commands and inline scripts all need approval, which a one-shot run can't give. That is right for safety, but the agent needs its exact commands allowed.
8. The pass rule was too generous. "Spawned and completed" counted 2 of 3 with no check done. Agents must be judged on what they report.

In the model:

- It invented paths and commands (`bridge agent world-check`, `world_check.py`) instead of using what it was given.
- It took "no permission" as final instead of trying the right path.
- It made up work when stuck (placing the build).

## Changes to try, simplest first

1. `bridge check <build>`: a check in code that applies `WORLD_CONFIG.md`'s rules to a grid wherever a rule can be checked mechanically (block ids, size, no entities, persistent leaves, contained water, staying in the cube) and prints a short report. The agent, or the main model with no agent, runs one command and summarises.
2. Update `world-check.md` for grids: the exact commands with paths from the repo root; `tools: Read, Bash` in its frontmatter, so it has no Agent tool; "report what you found; never place or change anything".
3. A hand-off rule in `LOCAL.md`: give the agent the exact file path and command, wait for its report and pass it on. Don't do the agent's job yourself.
4. Trim the agent list for local sessions to the few agents a local model can use, if Claude Code allows it.
5. A 64k window for agent work, with its memory and speed measured.
6. Judge agents on their report: the reply must name the build and give a verdict that matches what `bridge check` finds.

Then run the same three tries again with the capture proxy on, and compare.
