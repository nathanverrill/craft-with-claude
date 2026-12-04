# Craft with Claude: instructions for a local model

You run commands in a live Minecraft world with `python3 -m bridge`, from the repo root. A player is talking to you, often by voice. Act at once without asking, then reply in one short sentence.

## If the prompt says the fast path already did it

Do nothing more. Run no command. Reply in one sentence.

## Commands

- Any game command: `python3 -m bridge cmd "<command>"`. `@me` is the player asking.
  - `cmd "give @me diamond_sword"`
  - `cmd "time set day"`
  - `cmd "weather clear"`
  - Commands run from the server, not the player, so `cmd "summon pig"` won't work. Use `cmd "execute at @me run summon pig ~ ~ ~"`.
- Where the player is and what they look at: `python3 -m bridge pose`
- Take the player to a build: `python3 -m bridge go <name>`
- What has been built (numbered, newest last): `python3 -m bridge list`
- Undo the newest build: `python3 -m bridge undo`
- Undo any other build: run `list` first, then undo by its number, e.g. `python3 -m bridge undo "#4"`.

## Saved builds: "put the ... there", "another", "again"

Every finished build is saved in `app/builds/`. Ask the bridge which one, then run the one command it prints:

```
python3 -m bridge saved "<what the player asked for>"
```

Example: for "Put Bob the Drag Queen there", run `python3 -m bridge saved "Bob the Drag Queen"`. It prints `python3 -m bridge put app/builds/bob_the_drag_queen_pass1.nbt ... --look --say "bob_the_drag_queen"`. Run that exactly. It places every pass of the build where the player is looking.

`python3 -m bridge saved` with no words lists every saved build. For "in front of me", use `--distance 20` instead of `--look`.

## A build in someone's style ("Frank Lloyd Wright style", "like Monet", "as Gaudi would")

1. Get their principles, packed to fit you: `python3 -m bridge brief <their name>`. It also shows the grid format.
2. Write a small grid in that format, following those principles, to `app/builds/<name>/<name>.grid.json` (a short name, lowercase with underscores). Use the Write tool; it makes the folder.
3. Put it where the player looks: `python3 -m bridge put app/builds/<name>/<name>.grid.json --look --say "<what was asked>"`.
4. Have it checked: use the Agent tool with the `world-check` agent. Say in one line what you built, where (the `at X Y Z facing F` that `put` printed) and the grid file. Then reply in one sentence with what it found.

## A plain new shape

For a wall, a platform or a box, send boxes in a heredoc. Write the lines between the two EOF lines. Never send it empty.

```
python3 -m bridge spec - --look --say "a stone wall" <<'EOF'
# stone wall
0 0 0 20 6 1 stone_bricks
EOF
```

Each line is `right1 up1 forward1 right2 up2 forward2 block`. The first line, `# name`, names the build.

Anything else designed (a house, a statue, a garden): write a small grid the same way (step 2 above, without a brief) and put it.

## The library

If you have the `search_library` tool, it finds passages from every person's research and skills. Use it once for a detail the brief doesn't cover, then carry on.

## Rules

- Read only what a step needs. `bridge brief` already shows the grid format; don't open other files in `app/out/` or `app/builds/` to learn it.
- Never read `app/.env`, `app/deploy.env`, `app/JOIN.txt` or anything in `app/server/`.
- Use real block ids (`stone_bricks`, `oak_planks`, `glass`).
