# Handoff

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Where things stand on 15 December 2026, for a new session starting with no context. Read `CLAUDE.md` first: it holds the working rules (credit everyone, efficiency before brute force, scripts over agents for mechanical work). Running and fixing the stack is in `docs/runbook.md`; what everything does is in `docs/guide.md`; every command and setting is in `docs/reference.md`; what is left to do is in `docs/PLAN.md` ("To do").

## State

- **Branch:** `main`, 515 tests pass (`cd app && .venv/bin/python -m pytest -q`). Not pushed since the F1 work began: push when Nathan asks.
- **World:** `world-v10`, the F1 world: all 25 circuits of the 2027 calendar plus Rwanda's proposed Bugesera circuit, at real size. The local server runs in Docker (`python3 -m bridge play`; stop with `docker compose --project-directory app down`). Command blocks are on (the F1 kit counter at the atlas).
- **Apex (production):** a new server, Paper 26.3 build 277 with Geyser 2.12.2, Floodgate 2.2.5 and the MCXboxBroadcast extension (production Xbox account `craftwithclaude`), `auth-type: floodgate`, `enable-command-block=true`. The world release **F1 v1** is on the private repo `nathanverrill/craft-with-claude-worlds` as a GitHub Release (in two parts) with its credit fingerprint. **Upload to Apex through the panel or FileZilla, never the old FTP mirror:** FTPS uploads from this computer arrive cut short. `app/scripts/apex.sh` reads Apex's files (listings, configs, logs) safely.
- **Running services:** none left running by the last session (the LEGO viewer, the phone page and every render were stopped).

## What was built recently (10 to 15 December)

1. **The F1 circuits.** Built by builder agents practising real Minecraft creators' techniques (Scar, RagePlaysGames, Keralis, zOnex, synn0, BdoubleO100, PearlescentMoon, Grian, Rizzial), from OpenStreetMap, elevation data and aerial photos (Monaco's ground from French LiDAR). The finishing pass (5 blocks of air for riders, land spilled in at the edges) was done for the last nine circuits by scripts, not agents. Each circuit's generators and plans are committed in `app/generators/circuits/<circuit>/`, so any circuit can be rebuilt with no AI.
2. **Credit down to the block.** Every placement is signed; `bridge whomade X Y Z` (or `--look`) names the person who directed it, the coordinator and its model, the agent and its model, its skills, the creator whose technique it practised and their sources, and the data. Saved builds (`.nbt`) carry a credit tag; each release's credit record has a fingerprint (`bridge release fingerprint|verify|prove`); LEGO exports credit every part, splitting parts that span several makers by studs.
3. **LEGO.** Three LEGO designers made from public sources: Kobe (Rok Žgalin Kobe, landmark sets to a piece budget), Tiny Brick City (microscale) and Wayne R. Tyler (real places at microscale, with Brick Sculpt's landscaping). `bridge lego --budget N` shrinks a model to a part count mechanically; the agents do the design judgement. `bridge lego-view` renders a model like a LEGO viewer (BrickLink Studio's parts library). `bridge credentials` signs the model pictures with C2PA Content Credentials (local certificate: verifiers show it untrusted).
4. **Monaco, in both media.** The Grand Hotel hairpin as a 1,450-part set, plus two modular sections that join it (Mirabeau and the hill, 1,425 parts; the Fairmont and the tunnel, 996 parts): plan and generators in `app/builds/lego/` (gitignored, like all builds; `monaco_modular_plan.md` holds the seams and height ledger).
5. **Renders of the world.** `bridge render` drives Chunky (path traced, CPU) on a copy of the world, with status beacons left out of the copy. Best shot so far: `app/out/monaco_heli_4.png` (camera in `app/out/monaco_heli_camera.json`, framing chosen the way synn0's composition skill describes).
6. **Writing.** Two artifacts on claude.ai: "Every block has a name" and the essay "The economics of hijacked expertise" (Monaco in both media, LEGO Ideas and Minecraft Marketplace rules of thumb, value over effort, consent and association).

## Open decisions for Nathan

- **An Economist-style writer agent:** economist.com refuses automated reading. Sources to choose from: Nathan pastes the style guide pages, his own copy of the book, or secondary sources (weaker).
- **The 10 low spots** left over circuits' race surfaces (`app/builds/f1_issues.md`); left as "good enough" for now.
- **The remaining modular Monaco sections** (tower backdrop, terraces, the climb to the Casino) and swapping Technic bricks into the hairpin set's seams.
- **Consent and association** for the creators credited (see the essay): opt-in, review before naming, payment schemes.

## Gotchas learned the hard way

- **Captions:** YouTube refuses `yt-dlp` caption requests (HTTP 429) for hours. Read transcripts from the browser's transcript panel instead, save them outside the repo, and delete them once the research is written: they belong to their creators.
- **Agents and waits:** never leave an agent or a loop waiting. A wait loop whose test matched its own command line ran for hours. Give every wait a time limit and stop stragglers.
- **Renders take minutes:** always run a 15-second preview (`--spp 8 --size 640x360`) before a final. The Nishita sky renders black in this Chunky setup; use `"sky": "Preetham"` with the sun around 30°.
- **Status beacons** appear wherever the latest build is while a request is open: they show in renders and screenshots taken mid-turn (`bridge render` now strips them from its copy).
- **Live puts leave a status open:** close it (`bridge status done ... --force` if old agent bars linger) and clear the beacon (`bridge beacons X1 Z1 X2 Z2 --clear`).
- **The build list keeps only 200 entries;** the permanent record of who placed what is the `credit` events and `app/logs/credits_backfill.jsonl`.
- **Spend limits:** heavy multi-agent passes hit the account's limit. Prefer scripts for mechanical passes.
