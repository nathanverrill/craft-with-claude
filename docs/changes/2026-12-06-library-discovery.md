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

- Agents list their skills as `references-skills`, not Claude Code's `skills:`, which loaded
  them in full at start. Nothing is preloaded; the agent loads what its task needs. The
  library still records the list as relationships (215 references, all to existing skills).
- A skill's research files moved from its body to its `research:` front matter: 132 credit
  sentences (studied-from lines, source video ids, "sources are in ...") left the loaded text,
  about 11,700 characters, 1.5% of it. Every video id removed is still in its research file. Pointers that serve
  the work (where to check a figure, a palette table) stayed.
- Searches return attribution, research files and cited sources only with `provenance`;
  `query_library` reaches all of it.
- Not yet verified: how agents behave without preloaded skills. Agent files are read when a
  session starts, so this shows from the next session, in the build results and the logs.
