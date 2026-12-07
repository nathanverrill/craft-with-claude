# The library finds agents and skills, not only passages

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

## What changed

- The library builds a catalog of agents and skills from their own front matter (it used to strip
  it), with relationships: an agent *references* the skills it lists, a skill *cites* research files.
- No skill belongs to an agent. Any agent may use any skill; an agent's list is descriptive.
  A skill's attribution is the people whose research it cites (167 of 170 skills; the three
  general methods, `architect-brief`, `art-direction-brief` and `mc-generator`, have none).
- MCP tools: `search_agents`, `search_skills`, `search_library`, `library_schema` and
  `query_library` (one read-only, bounded SELECT over exposed views). `library_people` is gone.
- Each record says whether Claude Code has it installed, from its own installed-plugin record.
- Every search, query, index pass and embedding call is logged to `app/library/data/activity.jsonl`.
- Agents and skills carry no instructions about the library; the tool descriptions are enough.

Kept: SQLite, FTS5, the embeddings, reciprocal rank fusion, incremental indexing, word-only fallback.

## Verified (2026-12-06)

- 278 tests pass (`cd app && python3 -m pytest`).
- All five MCP tools were called through the real `mcp==2.3.0` server code, on the real repo,
  with search by words only.
- Read-only queries refuse writes, ATTACH, pragmas, extensions, hidden tables and second
  statements, and stop an endless query at the time limit.
- In Claude Code, a subagent can see and load any skill, not only the ones its file lists.

## Not yet verified

- The container: not built or run, since Docker was not running. That includes the read-only
  mount of `~/.claude/plugins`.
- Search by meaning, and so hybrid ranking, against the configured embedding endpoint.
- Whether any of this changes what agents do. The activity log will show it in normal use;
  no search at all is an acceptable result.

## Skills are chosen, provenance is kept apart (later the same day)

- For a while agents listed their skills as `references-skills`, so nothing was preloaded.
  That was reversed the same day (below): a person's foundational skills are their technique,
  not orchestration.
- A skill's research files moved from its body to its `research:` front matter: 132 credit
  sentences (studied-from lines, source video ids, "sources are in ...") left the loaded text,
  about 11,700 characters, 1.5% of it. Every video id removed is still in its research file. Pointers that serve
  the work (where to check a figure, a palette table) stayed.
- Searches return attribution, research files and cited sources only with `provenance`;
  `query_library` reaches all of it.

## Technique as the core concept (later the same day)

- A person's technique is how they work: philosophy, foundational skills, order of work.
  Style is how a finished work looks. Both words are defined once, in `docs/README.md` and in
  `CLAUDE.md`.
- Agents preload their foundational skills again (`skills:`); every skill stays open to every
  agent, so techniques combine. `mc-generator`, `architect-brief` and `art-direction-brief`
  are the project's shared formats, not anyone's technique.
- 43 agent descriptions lead with "<person>'s <discipline> technique" ("Minecraft builder
  agent practising Grian's building technique"); each person's technique skill
  (`grian-build`, `wright-principles`, `raven-makeup`...) starts its description the same way.
  "A study of published work, not the person" and non-endorsement wording left the
  descriptions and bodies of 41 agents and skills; each keeps it as a `#` comment in its front
  matter, which the model never reads. It stays in research files, docs and reports. Agents that are not one person's (anatomy, world-check,
  the Formula 1 teams, circuit and partners) are unchanged.
- Library: 215 agent-to-skill references, 166 citations; technique-worded searches find the
  person's technique skill first. 278 tests pass.
- Not yet verified: whether the new descriptions change which agent is chosen. Agent files
  are read when a session starts; the logs will show it.

## Agents know only their own technique (later the same day)

- No agent's description or body names another agent ("Pick scar for terrain", "Choose Mead
  for vehicles" are gone), and no skill sends work to a named agent. An agent
  knows its technique (its skills), that every skill is open to it, and that the library's
  `search_agents` finds others.
- The F1 and Banksy agents no longer carry rules about voice, identity or published material;
  that wording, like the rest of the provenance, is a front-matter comment the model never reads.

## Discovery that does not depend on the skill listing (later the same day)

What Claude Code does, from its documentation (code.claude.com/docs/en/skills, /sub-agents):

- It lists every skill's name, and its description only while the listing fits a budget of 1%
  of the context window (each entry at most 1,536 characters). Beyond that it drops the
  descriptions of the least-used skills first; the name stays. The Skills row in `/context`
  shows what is actually sent, and `/doctor` estimates it. `skillListingBudgetFraction` or
  `SLASH_COMMAND_TOOL_CHAR_BUDGET` raise the budget.
- A subagent can load any skill through the Skill tool, listed or not; `skills:` preloads full
  text (up to 32) and does not limit access. Subagents inherit MCP tools when `tools` is
  omitted, as here, so every agent has the library. Subagents also load CLAUDE.md.

Here: 170 skills, about 23,400 characters of names and descriptions (137 on average). The 88
project skills were all listed with descriptions in this session; with every plugin installed
the listing may exceed the budget, and it will as the library grows. Searchable discovery does
not depend on it: `search_skills` ranks every skill by meaning and words and returns
`invoke_as`, the exact name the Skill tool loads, and `installed`.

- `invoke_as` for a plugin skill now takes the plugin's name from its `.claude-plugin/plugin.json`
  (`<plugin>:<skill>`), not the folder name. A test covers it. 279 tests pass.
- Not verified: the listing size with every plugin installed (`/context` will show it), and
  that `#` comments in front matter parse (valid YAML; a parse failure would show as an empty
  description in the listing, and in `--debug`).

## Verified once Docker ran (2026-12-06, evening)

- The container builds and serves on 127.0.0.1:8766; Claude Code connects to it. With
  `qwen3-embedding:0.6b` on this computer's Ollama (1024 dimensions), the first pass embedded
  all 2,356 passages and records in about 28 minutes, with no failed call; searches then embed
  the query and log `"meaning": true`.
- Search by meaning finds what shares no words with the query: "someone who makes a face look
  like a plastic toy" gives trixie, raven, makeup-artists:kimchi; "making a hillside look less
  artificial" gives terrain and landscape skills. A cross-discipline brief with nothing like it
  in the library ("futuristic airport terminal with a sweeping roof and night lighting") ranks
  poorly: factories and the Rwanda circuit first, no Hadid, Mead or Fraser in the top eight.
- `installed` reads the mounted plugin record: 88 project skills 1, the 82 plugin skills 0
  (no plugin installed here).
- With the skill listing forced to a 400-character budget (Claude Code warned "Skill listing
  over budget ... descriptions will be truncated"), `wright-usonian` showed as a bare name, and
  both the main session and the grian agent loaded it by that exact name with the Skill tool.
  At the default budget, 117 skills (29,592 characters) fit without a warning.
