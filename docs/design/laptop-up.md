# Proposal: designed builds on a laptop model

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Example request: "Put a building there that looks like Frank Lloyd Wright, and then have Trixie Mattel decorate the inside." It should work on a laptop model in seconds, inside Claude Code, with nothing to install beyond an OpenAI-compatible endpoint.

This is for local sessions only. Claude sessions keep the full Agent workflow unchanged: `CLAUDE.md`, the builder, architect and look-designer Agents, their skills and research, freehand grids, passes and reviews.

## What the tests showed

- gpt-oss 20B passed every one-step request. It failed when it had to browse files, choose among many tools and agents, keep a long history or write a 3D grid by hand.
- Code does deterministic work without fail: the fast path, `bridge saved` and `bridge put`.
- Each Claude Code request carries 9k to 15k tokens: the system prompt, tool definitions and a 5k-token list of agents.
- The `*-principles` skills are sourced research, written for a model with room to read all of it.

## Personas as one call

In local sessions, a persona is one stateless chat completion, not a Claude Code Agent:

| | Agent (Claude Code subagent) | Persona call |
|---|---|---|
| What it is | its own context and tool loop over many turns | one chat completion: a persona, one task, the facts, a JSON answer |
| History and tools | yes | none |
| Used | with Claude, unchanged | only in local sessions |

## How it works

```
bridge make "<request>" --style wright --then trixie inside --look
   ├─ 1. sketch at the crosshair (as today)                                ~1 s
   ├─ 2. site facts from the world (size, slope, water), by code          <1 s
   ├─ 3. ask "wright": blocks by role, shapes, proportions (JSON)         ~5 s
   ├─ 4. code checks the shapes and assembles them into a grid            <1 s
   ├─ 5. put it, growing layer by layer (as today)                        ~5 s
   ├─ 6. code finds the inside; ask "trixie" the same questions for it    ~5 s
   └─ 7. assemble and put the inside                                      ~3 s
                                                                  about 20 s in all
```

### The call (`bridge ask`)

- One request to an OpenAI-compatible `/v1/chat/completions`, standard library only. The endpoint comes from `OPENAI_BASE_URL`, `OPENAI_API_KEY` and `CRAFT_MODEL`: llama-server, LM Studio or Ollama on the laptop, or any cloud endpoint.
- System message: the persona's `*-principles` skill, packed to fit by `bridge brief`. Claude's Agents and these calls read the same research files.
- User message: the task in one line, the facts as a few lines of JSON (the site, or the rooms), and what to return.
- The answer must fit a JSON schema (`response_format: {"type": "json_schema", …}`). llama-server, LM Studio and Ollama all enforce it, so even a small model returns valid JSON. Code drops anything still invalid (an unknown block, a shape outside the cube) and keeps the rest.
- Low reasoning where the model has a setting for it, no history, no tools, about 2k tokens in and 300 out.

### The answer

There are no fixed menus of building types and no generator per type. Every persona answers the same general questions, for any kind of build:

- Blocks by role: main, secondary, accent, roof, glass, floor, light. Real block ids, checked by code.
- Shapes: 10 to 30 simple shapes with sizes and positions in the build's cube, in the shape language `bridge spec` already uses (`box` solid, `hollow` or `outline`; `cyl`, `sphere`, `dome`, `pyramid`; `line`), each with a role or a block.
- Proportions: long and low or tall and narrow, overhang depth, how much is open or glass.
- Colours and mood: a few words that guide the block choices.

A small model can write a list of shapes; it can't write a 3D grid block by block.

### Code assembles

One function for every persona and every kind of build: check each block and map roles to blocks, keep every shape inside the cube and on the ground, turn the shapes into a grid, and put it. Undo, `.nbt` saving and "put another one there" work as before.

For "decorate the inside", code finds the enclosed space, gives the persona the rooms' sizes and where the floor and walls are, and places the answer inside that space with the same assembler.

### Claude Code's part

- A skill (`.claude/skills/make/SKILL.md`, about 20 lines) says that a design request in a local session is one `bridge make …` command, which personas exist, and the flags.
- The fast path can catch the common phrasing ("… that looks like X …, then have Y decorate …") with no model.
- In a Claude session the request goes to the builder Agents, as today. Claude may use `bridge make` when someone asks for speed, never in place of the full workflow.

## Adding a persona

No code. The research stays as today: a sourced `docs/<kind>/<name>.md` and a `<name>-principles` skill. Add a short `minecraft:` block at the end of the skill with starting points in the same terms, for example:

```yaml
minecraft:
  blocks: {main: sandstone, secondary: spruce_planks, accent: red_terracotta, roof: dark_oak_slab}
  shapes: long, low boxes; flat or low hip roofs; one vertical core
  proportions: length at least 3 x height; overhangs 2 blocks
```

`bridge ask <name>` finds the skill by name, as `bridge brief` does.

## Compared with today

| Today, a design on a small model | Proposed |
|---|---|
| 9k to 15k-token prompts, all tools, a 5k-token agent list | about 2k tokens per call, no tools |
| multi-turn tool loops, file reads, permissions | one call per persona, no files, no permissions |
| the model writes a 3D grid by hand | the model names blocks and lists shapes; code assembles |
| agents need a strong model | works on gpt-oss 20B |

## Steps

1. `bridge ask <persona> "<task>" --facts <json>`: the single call with a schema. Returns blocks by role, shapes and proportions.
2. The assembler: check and clamp, shapes to grid, put, reusing `bridge spec`'s shapes; finding the enclosed space for "inside". With tests.
3. `bridge make "<request>" --style <persona> [--then <persona> inside] --look`: sketch, each persona's call, assembly and placement. Plus the `make` skill and the fast-path phrase.
4. `minecraft:` starting points in two personas' skills, written from their research.
5. `bridge check`: applies `WORLD_CONFIG.md`'s rules in code before placing. The `world-check` Agent stays for Claude.
6. Measure on gpt-oss 20B and on Claude, for several personas and kinds of build: time to first block and in all, a look at each result, and whether each persona's taste shows.
7. Compare Claude's full Agent workflow with the laptop path on gpt-oss, side by side.

Not proposed: a planner, a message history between personas, an agent framework of our own, or anything beyond an OpenAI-compatible endpoint. (The library search, `search_library`, is separate and optional.)
