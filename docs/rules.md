# The rules Claude works by

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

An inventory, not a rule source, and not loaded into any session: each rule lives in one home and
this page points to it. Change a rule there, never here.

**Kind:** **H** hard constraint, always followed; **D** default, unless there's reason not to;
**P** preference, guides judgement; **R** reference knowledge.

**Home:**
- **C**: `CLAUDE.md`
- **W**: `WORLD_CONFIG.md`
- **CB**: `docs/circuit-build-process.md`
- **CD**: `docs/circuit-data.md`
- **M**: Claude's memory
- **S**: Claude Code settings and permissions

## 1. Operating principles

The twelve operating principles at the top of `CLAUDE.md` govern. Everything below supports them.

## 2. Safety and privacy

| Rule | Kind | Home |
| --- | --- | --- |
| Never read, print or copy the secrets files or anything under `app/server/`; never run commands that print them | H | C, S |
| Passwords, logins and network addresses never enter the conversation | H | C |
| Contact nothing but Anthropic; download nothing without the person's go | H | C |
| Never name Nathan's employer or anything tied to it | H | M |
| No raw logs or times of day in the public repo | H | M |
| Never kick or disconnect the player, or restart or switch worlds while they're away | H | M |
| Never turn off the server's `log_admin_commands` | H | C |
| Back up before a build that clears, replaces or writes offline; warn in chat before stopping the server | H | W |
| Ask before destructive or outward-facing actions; commit or push only when asked | H | C, S |

## 3. Engineering and creative guidance

| Rule | Kind | Home |
| --- | --- | --- |
| Scripts and agents by fit: data-driven work is usually a shared script; agents for design, critique, research, debugging, review, verification, exploration and parallel work when worth their overhead; pick the model by complexity and consequence | D | C |
| Preview a representative piece, inspect, refine, then scale; a generator that runs is not proof the build is good | D | C |
| Test logic and invariants early; regression-test recurring or consequential failures; skip scaffolding for disposable experiments; never claim a check that didn't run | D | C |
| Quiet output: one-line summaries, detail in files; bounded waits | D | C |
| The bridge is standard library only (plus the optional mcpq); add dependencies only for a reason | D | C |
| Describe tests and results in plain words | P | M |
| Never say how long Claude's own work will take; give report times as working hours | P | M |
| Don't make an agent from thin sources | P | M |

## 4. Minecraft and world-building

| Rule | Kind | Home |
| --- | --- | --- |
| The world's rules (blocks, Bedrock, fluids, backups, deploys) bind every build | H | W |
| Write only the surface and what holds it up; nothing to bedrock | H | W |
| 5 blocks of air over anything passed under; finished builds leave no beacons | H | W |
| Too tall: a flat, walkable roof at y 316 at most; never squash a map sideways | H | W |
| Keep each `/fill` under 32,768 blocks | H | C |
| A build starts with `status start`; sketch at the spot for anything more than a moment; no status for non-builds | D | C |
| Plain things in one `spec`; a builder agent when its design is worth the overhead, chosen by fit | D | C |
| An artwork by name is that exact work; "in the style of" is a technique | D | C |
| Builds are in Minecraft unless the request says LEGO | D | C |
| Written text is fine where it is accurate | P | M |
| Build ratings live in an artifact database | R | M |

## 5. Circuits

| Rule | Kind | Home |
| --- | --- | --- |
| Agents design, scripts construct, tests verify: the preferred architecture, with exceptions where another approach is better | D | CB |
| Build like a compiler: plan, generate complete objects, validate, compose into an empty world; the world is output only | D | CB |
| Raceable circuits: a future idea, outside current scope | R | M |
| Each building is a closed whole object, saved per landmark and district | D | CB |
| Best data first: national LiDAR and official footprints | D | CD |
| Off-season photos can't settle temporary street layouts | R | CD |
| Raw data stays in the private data repo; OpenF1 is non-commercial | H | CD |
| Circuit layout, accuracy sources, OpenF1 units, old world contents | R | M |

## 6. Publishing, attribution and deployment

| Rule | Kind | Home |
| --- | --- | --- |
| Never deploy unless asked; deploys go through `/deploy` | H | C |
| World files only to the private `craft-with-claude-worlds`, with no player data | H | C |
| Apex FTP truncates uploads: use the panel | R | M |
| Apex gets blocks only; local tooling is unrestricted | R | C, M |
| Published work credits Nathan, Claude, then agents, skills, people and sources; licence attribution and provenance always kept; no invented figures | H | C |
| Branding line on published pages and documents, not internal notes | H | C |
| Docs read fun first, with legal text at the bottom | P | M |

## 7. Rule and memory management

| Rule | Kind | Home |
| --- | --- | --- |
| One home for each rule; point, don't copy | D | this page |
| Historical lessons are guidance; no new permanent rule without Nathan's approval | H | C (principles 11, 12) |
