# Agents and skills

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

How the designers and builders in this repo are put together, how a build
passes between them, and how to add one.

## What there is

| Kind | Always loaded | In a plugin | Research | What they produce |
| --- | --- | --- | --- | --- |
| Builders | 13 | | `docs/builders/` | Blocks: a grid of the build's cube, or a box spec |
| Architects | 2 | 15 (`architects`) | `docs/architects/` | A design brief for a building, and a review |
| Look designers | 2 | 4 (`film-design`) | `docs/designers/` | A look brief for a place, vehicle or scene, and a review |
| Face and character artists | 2 | 1 (`makeup-artists`) | `docs/designers/` | A look brief for a face, figure or costume, and a review |
| Painters | 2 | 3 (`painters`) | `docs/designers/` | A look brief for a mural, facade, garden or scene, and a review |
| Clockmakers and watchmakers | | 12 (`clockmakers`) | `docs/clockmakers/` | A design brief for a mechanical clock, watch or clock tower, and a review |
| Formula 1 | | 5 (`formula-1`) | `docs/designers/` | A look brief for the Rwanda circuit, a team's look and sponsors, or a display of sponsored organizations |
| `anatomy` | 1 | | `docs/designers/` | A check of a figure's proportions, pose, balance and joints, or a short pose spec |
| `world-check` | 1 | | `WORLD_CONFIG.md` | A check of the build against this world's rules |
| `gis` | 1 | | `docs/specialists/` | Map data for a real place found, measured, combined and checked, as geography (GeoPackage, GeoTIFF), with its accuracy and licence |
| `wu` | 1 | | `docs/specialists/` | Map data made from pictures: aerial photographs, screenshots or masks turned into clean, correct GeoJSON, with a score |
| Circuit designers | | 34 (`circuit-designers`) | `docs/circuit-designers/` | A racing circuit, its safety or its buildings designed, reviewed or changed in one named person's or firm's way, in metres and lap order |
| Circuit references | | 25 (`circuits`) | `docs/circuits/` | What is really at a circuit, how big, since when and according to whom, and the sources of what was built |
| Circuit survey | | 7 (`circuit-survey`) | `docs/circuit-survey/` | A real circuit measured from photographs, laser scans and track data, each size with its doubt; what stands beside the track; a built circuit checked against sourced facts |
| Open data sources | | 6 (`open-data`) | `docs/open-data/` | What an open data source holds, how to ask for it, how far to trust it, and its licence and credit, from its maker's own code, documents and replies |
| Drivers and teams | | 34 (`f1-grid`) | `docs/grid/` | How a driver drives and races, or how a team and its car work, with the source and minute behind each claim |
| Critics | 5 | | `docs/critics/` | A review of a made build in the `critique-format` form: verdict, score with reasons, ranked fixes. Technique critics: `rowann` (houses and small buildings), `fwhip` (towns and streets), `alpine1` (layout, flow and function). Audience raters: `drdonut` (first impression, 0 to 10), `crave` (survival bases, 0 to 10) |

Always-loaded agents are in `.claude/agents/` with their skills in
`.claude/skills/` (110 skills). Each plugin is a folder,
`plugins/<plugin>/`, with its own `agents/` and `skills/` (291 skills
across the twelve) and a manifest in `.claude-plugin/plugin.json`;
`.claude-plugin/marketplace.json` at the repo root lists them. A plugin's
agents load only for someone who has installed it, and are named
`<plugin>:<agent>`. Put a new agent in a plugin unless it belongs in
everyone's default set. Each agent has two to six of
its own, named `<agent>-<topic>`, and three skills are shared:

| Shared skill | Used by | Holds |
| --- | --- | --- |
| `mc-generator` | every builder | How to write a build as a cube of blocks (a grid file) for `bridge put`, and the checks to run on it |
| `architect-brief` | every architect | The form of a design brief and of a review |
| `art-direction-brief` | every look designer, character artist and painter | The form of a look brief and of a review |

## Words

| Word | Meaning | Where it lives |
| --- | --- | --- |
| Knowledge | What a person knows, with its sources | Research, `docs/` |
| Skill | A reusable capability, open to every agent | `.claude/skills/`, `plugins/*/skills/` |
| Technique | How a person selects, orders and applies skills: philosophy, foundational skills, order of work | Their technique skill (`grian-build`, `wright-principles`) and their agent's body |
| Agent | A specialist practising one person's technique | `.claude/agents/`, `plugins/*/agents/` |
| Tool | Something that runs | The bridge |
| Style | How a finished work looks | Words in a request, not a file |

Say "Grian's building technique", "Wright's architectural technique",
"Monet's painting technique". Creativity is combining techniques in a new
place: Wright's architectural technique with Grian's building technique,
Gehry's way of composing angular forms used for hair.

## The three files behind an agent

```mermaid
flowchart LR
    sources["Sources<br/>videos, interviews, essays"] --> research["Research<br/>docs/builders/zonex.md"]
    research --> skills["Skills<br/>.claude/skills/zonex-*/SKILL.md"]
    skills --> agent["Agent<br/>.claude/agents/zonex.md"]
    shared["Shared skill<br/>mc-generator"] --> agent
```

- **Research** (`docs/`) is the record: what the person said or showed,
  each item with its source. Nothing reads it at build time. It exists so
  a skill can be checked and corrected.
- **Skills** (`.claude/skills/<name>/SKILL.md`) are the instructions. Each
  covers one part of the work (surfaces, roofs, interiors, a review); one
  of them, the person's technique skill, holds the order of work. Each
  names the research it came from in its `research:` front matter.
- **The agent** (`.claude/agents/<name>.md`) is short. Its frontmatter
  says when to choose it and which skills it starts with. Its body states the
  style in one paragraph and the order of work.

Agent frontmatter:

```yaml
---
name: zonex
description: Minecraft builder agent practising zOnex's megabuild technique - very large planned projects. Use for ...
skills:
  - mc-generator
  - zonex-build
  - zonex-surfaces
model: inherit
effort: medium
---
```

- `description` is all Claude sees when it picks an agent. It says what
  the agent is for and names no other agent: agents know nothing about
  one another, only their own technique and that others can be found.
- `skills` are the person's foundational skills, loaded in full when the
  agent starts: its technique is there before it reads its task. They
  are not a limit. Every skill is open to every agent, so an agent can
  load another person's skills to combine techniques. `mc-generator`
  comes first for builders: it is this project's grid format, shared,
  not part of anyone's technique (as `architect-brief` and
  `art-direction-brief` are for briefs).
- `model: inherit` uses the model selected in Claude Code, as does an
  agent with no `model:` line. `world-check` is set to `haiku`.
- `effort` is how much the agent thinks before acting: `low` for
  designers, architects, `anatomy` and `world-check`, `medium` for builders.
  Plugin agents have no `effort:` line and use the session's.

A skill's own `description` says when to load it. Every skill is open to
every agent. A skill's provenance (the research file it comes from) is in
its own `research:` front matter, which is not loaded with the skill; the
research file holds the sources and video ids.

## Who knows what

```mermaid
flowchart TB
    subgraph designers["Know the subject, not Minecraft"]
        architect["Architect"]
        look["Look designer or character artist"]
    end
    subgraph builders["Know Minecraft, not this world"]
        builder["Builder"]
    end
    subgraph world["Knows this world only"]
        bridge["bridge: refuses or fixes what code can check"]
        check["world-check: reviews the rest, when it helps"]
    end
    architect -->|design brief| builder
    look -->|look brief| builder
    builder -->|grids of blocks| bridge
    builder -.->|optional review| check
    config["WORLD_CONFIG.md"] --> bridge
    config --> check
```

For most builds the builder loads the designer's skills itself (for
example `monet-principles`) and takes the look from them, so there is one
handoff instead of two. A designer agent writes a separate brief only for
big builds, or reviews when asked. A named artwork ("the Water Lilies
painting") is reproduced from an image of it, not designed in its maker's
manner.

Briefs are written in metres, proportions, light and material, so any
builder can act on them. Builders translate a brief into blocks. Rules
about this world (ordinary blocks only, must show on Bedrock, protected
areas) are in `WORLD_CONFIG.md` and nowhere else, so the same agents work
in another world unchanged.

## How a designed build runs

```mermaid
sequenceDiagram
    participant You
    participant Claude as Claude Code
    participant D as Designer agents
    participant B as Builder agent
    participant Bridge as bridge
    participant MC as Minecraft
    You->>Claude: "Make a statue of a dragon on that hill"
    Claude->>Bridge: status start "Dragon statue" --look --doing "choosing a builder"
    Bridge->>MC: boss bar, beacon on the site
    Claude->>Bridge: survey
    opt big builds only
        Claude->>D: purpose and site
        D-->>Claude: brief
    end
    Claude->>B: request, designer skill to load, site file, --at X Y Z
    loop each pass
        B->>Bridge: cube (what the cube holds now)
        B->>B: write app/builds/dragon/wings.grid.json
        B->>Bridge: put wings.grid.json --at X Y Z --facing F
        Bridge->>MC: blocks, rising a tenth at a time
        B->>Bridge: compare wings.grid.json (every cell checked)
        B->>Bridge: status agent pearl "wings"
    end
    B-->>Claude: what was built, what it would still change
    Claude->>Bridge: status done "Built a dragon on the hill"
    Bridge->>MC: green bar, chat line, sound
```

Claude chooses the agents from their descriptions when the request names
nobody, and decides the order of work itself; the diagram shows one
common way. For a plain shape, Claude sends a box spec itself with
`bridge spec`. The world's rules in `WORLD_CONFIG.md` bind every build;
the bridge enforces those that code can check.

A builder works in passes (shape, then roofs or water, then openings and
detail, then planting and interiors) and puts its grid after
each, so the build grows in the world while the agent is still working.
Each pass rises from the ground up over a few seconds, a tenth at a time
(`BRIDGE_GROW_STEPS` in `docs/reference.md`).
Each agent has a boss bar that says what it is doing and, with `--eta`,
how long is left.

## What a builder writes

A build is a cube of blocks. The builder gets the brief, its cube (where it
is, which way it faces, how big) and what the cube holds now, from
`python3 -m bridge cube`: the land, an earlier build, a statue to repaint.
It writes back the blocks the cube should hold, as a grid:

```json
{"name": "Stone hut", "size": [5, 4, 5],
 "palette": {".": "air", "#": "cobblestone", "o": "oak_planks"},
 "layers": [["#####", "#ooo#", "#ooo#", "#ooo#", "#####"],
            ["#####", "#...#", "#...#", "#...#", "##.##"]]}
```

Layers go from the bottom up, rows from the player's side away, and each
row from the player's left to their right. A space leaves a cell as it is,
so a grid holds only what changes. A structure `.nbt` file works too.
`python3 -m bridge put <file> --at X Y Z --facing F` places it, rising from
the ground up, and records it for `bridge undo`. Nothing checks the design: what
the grid says is what is built. `python3 -m bridge compare <file> --at X Y Z
--facing F` checks that it was: every cell against the world, with a grid of
just the cells that differ, to put again. A palette is one character a block,
and any character works, so a cube can hold thousands of kinds of block.

## Adding a builder from YouTube videos

```mermaid
flowchart LR
    pick["1. Pick the creator<br/>and the gap they fill"] --> list["2. Choose 10 to 20 videos<br/>that explain method"]
    list --> captions["3. Get the captions<br/>as text"]
    captions --> notes["4. Write the research<br/>docs/builders/name.md"]
    notes --> split["5. Split into skills<br/>one per part of the work"]
    split --> agentfile["6. Write the agent file"]
    agentfile --> register["7. List it in CLAUDE.md<br/>and docs/guide.md"]
    register --> test["8. Build something small<br/>and compare"]
    test -->|fix the skill| split
```

1. **Pick the creator and the gap.** Decide what this builder is chosen
   for that no installed builder covers. If that cannot be said in a
   sentence, the agent will not be picked.
2. **Choose the videos.** Tutorials, build-school series and narrated
   builds give method. Let's-plays and timelapses with music give little.
   Ten to twenty videos is enough; a small channel can be read whole.
3. **Get the captions.** YouTube's auto-captions are the source. Either
   open "Show transcript" under a video and copy it, or use a tool such
   as `yt-dlp`:

   ```sh
   yt-dlp --flat-playlist --print "%(id)s %(title)s" "https://www.youtube.com/@<channel>/videos"
   yt-dlp --skip-download --write-auto-subs --sub-langs en --sub-format vtt "https://youtu.be/<id>"
   ```

   Or, simplest and closest to YouTube's own use: open the video's "Show transcript" panel in a
   browser and copy it. Transcripts belong to the creator: keep them outside the repo only while
   the research is written, then delete them; the research keeps ideas in your own words, quotes of
   a few words and the video id and minute of each.

   Fetch slowly. YouTube rate-limits caption requests; record any video
   that could not be read.
4. **Write the research file.** Use an existing one as the pattern
   (`docs/builders/zonex.md`):
   - The channel, the date read and a table of the videos (id, title,
     date, what each covers).
   - A section on what kind of source it is and what it cannot tell you.
   - Principles, then techniques by topic. Each item carries the video id
     and the nearest minute, so it can be checked.
   - Mark each item **said** (the creator states it) or **inferred**
     (read from what was built).
   - Auto-captions get block and tool names wrong. Mark uncertain ones
     `[?]`.
   - Quote a few words, not paragraphs.
5. **Split it into skills.** One `<name>-build` skill holds the order of
   work, a table of the other skills and a review checklist. The rest
   take one part each (surfaces, roofs, interiors, landscape). In each:
   - Name the research file in the skill's `research:` front matter, not
     in its body: the body is what the agent loads, the sources stay in
     the research file.
   - State rules as things to do, with block names and sizes.
   - Creators rarely say dimensions. Where a skill gives a size the
     source does not, say it is a working size.
   - Say how the technique is written as blocks (a gradient as an
     ordered list of blocks, a count kept the same across passes).
   - Give the `description` the situations that should load the skill.
6. **Write the agent file.** Frontmatter as shown above, with
   `mc-generator` first in `skills`. The body: the style in one
   paragraph, the order of work as a numbered list, and what to do when
   the method needs something a world may not allow (mods, entities,
   shaders).
7. **List it.** The agent's `description` is how it is chosen, so no
   table needs a row. Add the ways voice dictation mishears the name to
   `CLAUDE.md`, and the agent's name to
   `docs/guide.md` (the agents table and "Sources and citations"). Start a new Claude Code session: agents are read at
   startup.
8. **Test it.** Ask for something small in that style and compare it
   with the videos. When the result is wrong, correct the skill, not the
   request.

Things learned from the twelve builders here:

- Captions hold what is said, not what is shown. A shape that only
  appears on screen is known by name only; write that down instead of
  guessing its form.
- Survival series are mostly farming. Keep only what carries a planning
  or design lesson.
- Older videos use old block names ("stained clay" is terracotta) and
  editing tools (WorldEdit, Axiom). Record the technique, not the tool.
- Keep one fact in one place. The research holds sources, the skills
  hold instructions, the agent file holds neither.
- Keep anything about a particular world out of all three. It belongs in
  `WORLD_CONFIG.md`.
- A builder's review checklist is as useful as its build rules: it is
  what lets the agent find a flat wall or an empty room in its own work.

## Adding an architect, look designer or character artist

The files are the same; the sources and the output differ.

- **Sources** are mostly written: interviews, lectures, essays, prize
  citations, the published work itself. List them with links at the end
  of the research file and key each item to one.
- **Videos count when their words were read.** For Monet, Banksy, Lichtenstein and Mondrian,
  museum talks, conservation studies, art-history lectures and technique
  demonstrations were read from their captions and listed in a "Videos
  read" table. A video that could not be read is listed as "found, not
  read" and nothing is taken from it.
- **A subject can be a thing as well as a person.** `mclaren`,
  `williams`, `rwanda` and `partners` are studies of a team, a proposed
  circuit and a set of organizations, and `f1` is a study of the FIA's
  2026 regulations. They carry the season or date
  their facts are for, because sponsors, liveries and plans change.
- **A subject can be a body of knowledge.** `anatomy` is a study of
  figure-drawing canons, classical statuary, clinical joint ranges and a
  public body-measurement survey. It checks and specifies a figure's
  body and leaves its look to others, so its skills are
  `anatomy-proportions`, `anatomy-pose` and `anatomy-review`. `gis` is
  another: its skills are `gis-method`, `gis-heights` and `gis-check`,
  which carries a script and its tests. `wu` and `erbkamm` practise the
  method of people who write software in the open, Qiusheng Wu's from picture
  to map data and Louis Erbkamm's from map data to blocks. Their research pages
  mark what is the person's own, what others made and what is general
  practice. The
  agents in `circuit-designers` each have one skill of their own,
  `<name>-circuits`, and share `circuit-design`, `circuit-review` (each with a
  script and tests) and `circuit-atlas`, researched in
  `docs/specialists/circuit-design.md`.
  In `circuit-survey`, five agents practise the published method of a named
  person (`gantelius`, `butler`, `heilmeier`, `schonberger`, `footman`);
  `trackside` is a subject and `circuit-inspector` a role. Six of the seven
  carry a script with tests.
  Agents in `open-data` are named after the person behind a source. They hold
  the subject only, never findings from this project's own saved data.
  Agents in `circuits` and `f1-grid` are written by a script from one data
  file each (`plugins/<plugin>/data/<slug>.json`): facts with ids, how sure
  each is, and sources. Edit the data and run `ref.py render`, never the
  agent, skill or page. `ref.py ledger` lists the sources of what was built.
- **Skills** are `<name>-principles` (how to direct a design),
  `<name>-review` (an ordered checklist, what the person praises and
  rejects, corrections stated as outcomes) and usually one topic skill
  (`corbusier-modulor`, `fraser-light`, `raven-makeup`).
- **The agent** lists the shared brief skill first (`architect-brief` or
  `art-direction-brief`) and writes briefs and reviews, never blocks.
- **Sizes** are in metres and ratios. A block is a metre; the builder
  does the translation.
- **The description** says which subjects the agent is for, and names no
  other agent.

## When not to make an agent

An agent built on thin information gives confident wrong direction. Do
not make one when:

- The subject is known from a single mention or a list article.
- A builder has few narrated videos, so the method would be guessed.
- The sizes, colours or layout the agent exists to give cannot be
  sourced and would all be working values.

Where an agent is kept despite gaps, its research file says what is not
sourced and its skills label each working value. `rwanda` is an
example: the headline figures are published, the full layout is not.

## Naming real people

These agents are studies of published work and methods. The same holds for teams, companies and organizations. They do not
speak as the person, and they are not affiliated with or endorsed by
anyone they are named after. A research file about a living person says
so near the top. Agents and skills keep that statement only as a `#`
comment in their front matter, which the model never reads: it belongs in
reports and documents, not in what an agent works from or says. Keep it
that way in anything added.
