# The library is set aside

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The library (a search over every agent's research, skills and instructions, its own container
and MCP server, `craft-library`) is taken out to keep the application simple. In the world-v9
session no agent and not the main session searched it once; everything builders knew came from
their skills and their briefs.

## What changed

- Removed: `app/library/`, its tests, its service in `app/docker-compose.yml`, `.mcp.json`, its
  lines in `.claude/settings.json`, and the step in `bridge setup` that made its settings file.
- Kept, so nothing private leaks: the `.gitignore` lines and the read denial for
  `app/library/library.env`, which may still be on disk with its key, and its index in
  `app/library/data/`.
- The running container was stopped and removed.

## Bringing it back

It is kept whole on the `library` branch (the last commit with it). `git diff main library` shows
every line it needs. The quickest way:

```
git checkout library -- app/library app/tests/test_library.py .mcp.json
```

then restore its service in `app/docker-compose.yml`, the `mcp__craft-library` permission and
`enabledMcpjsonServers` in `.claude/settings.json`, and the `library.env` step in
`cmd_setup_action` from the same branch, and start it with
`docker compose --project-directory app up -d library`.
