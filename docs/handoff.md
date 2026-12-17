# Handoff

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Where things stand on 16 December 2026, for a new session starting with no context. Read `CLAUDE.md` first: it holds the working rules (credit everyone, efficiency before brute force, scripts over agents for mechanical work). Running and fixing the stack is in `docs/runbook.md`; what everything does is in `docs/guide.md`; every command and setting is in `docs/reference.md`; what is left to do is in `docs/PLAN.md` ("To do").

## Now: Monaco at 1 block = 0.5 m (16 December)

The work in progress. Plan: `docs/monaco-circuit-plan.md` (its Status line). Sources, method,
checks and every known issue: `app/generators/circuits/monaco05/README.md`; read it before going on.

- **Where:** `world-v11`, the superflat world (grass at y 0), now the active world. The circuit's
  area is the lap plus 300 m, centred on x 3000, z 0 (box x 1664..4336, z -1574..1573), sea at
  y -16, 0.5 m a block across and up. Pole position: `tp @me 2272 -8 363`.
- **Done (plan steps 0-9 and the scripted part of 12):**
  - IGN LiDAR (50 cm) and IGN photos fetched, taking Nathan's "build ... per the plan" as the go;
  - frame and feasibility;
  - centre line: MultiViewer's trace map-matched onto OpenStreetMap, 3,322 m, -0.43%;
  - track config by adamsapple;
  - heights, with 41.9 m of climb;
  - racing line;
  - track strip (3.1 M blocks);
  - ground and sea (22.6 M);
  - 1,121 buildings (8.8 M) in four district styles by keralis.

  All six checks in `checks.py` pass.
- **Not done:**
  1. The nine landmarks: their footprints are empty. Keralis's picks of builder, with OSM ids, are in `styles.json: landmarks`. alpine1 was named for the swimming pool stadium but is a critic, so choose a builder.
  2. Trees and gardens (scar); cars (`f1-car`).
  3. The pole-lap playback (step 11a) and the telemetry checks: fit the pole lap to the built line. Outside the tunnel, 9 samples are up to 1 m beyond the edges.
  4. The four reviews (adamsapple-review, alpine1, fwhip, world-check).
  5. Keralis's script asks: a tower sub-style for roofs over 30 m, and balconies.
- **Nathan's open questions:** whether to start the landmark builders (about eight design agents: the biggest token cost left), and whether to run the pole-lap check.
- **Uncommitted:**
  - `app/generators/circuit/` (shared, scale-aware scripts: `frame`, `feasibility`, `centre`, `photos`, `strip`, `ground`, `buildings`, `checks`, `rasterize`, `common`);
  - `app/generators/circuits/monaco05/` (`frame.json`, `track.json`, `track_config.json`, `styles.json`, `README.md`);
  - `app/tests/test_circuit_shared.py`;
  - the plan's status line and this file.

  Commit when Nathan asks.
- **To rerun any pass:** `PYTHONPATH=app python3 app/generators/circuit/<script>.py monaco05 plan|write --server-stopped`, from the repo root. Writes need the server stopped (`docker compose --project-directory app stop mc`, then `start mc`). Back up first with `app/scripts/backup.sh`, while the server runs. The backup before the first writes is `app/backups/world-v11-20261216-215033.tar.gz`. Passes have no undo snapshot: the backup is the undo. Order: `strip.py plan` (writes the strip mask the others keep out of), then ground, strip, buildings; then `checks.py`. Working files are in `app/out/circuit/monaco05/` (gitignored): the scan rasters (`*.f32`), the area mask, `stations.csv` (station to photo tile and pixel), and every pass's figures.

## State

- **Branch:** `main`, 561 tests pass (`cd app && .venv/bin/python -m pytest -q`). Not pushed since the F1 work began: push when Nathan asks.
- **Worlds:** `world-v11` (active, superflat: Monaco at 0.5 m). `world-v10` is the F1 world: all 25 circuits of the 2027 calendar plus Rwanda's proposed Bugesera circuit, at real size. The local server runs in Docker (`python3 -m bridge play`; stop with `docker compose --project-directory app down`). Command blocks are on (the F1 kit counter at the atlas).
- **Apex (production):** a new server, Paper 26.3 build 277 with Geyser 2.12.2, Floodgate 2.2.5 and the MCXboxBroadcast extension (production Xbox account `craftwithclaude`), `auth-type: floodgate`, `enable-command-block=true`. The world release **F1 v1** is on the private repo `nathanverrill/craft-with-claude-worlds` as a GitHub Release (in two parts) with its credit fingerprint. **Upload to Apex through the panel or FileZilla, never the old FTP mirror:** FTPS uploads from this computer arrive cut short. `app/scripts/apex.sh` reads Apex's files (listings, configs, logs) safely.
- **Running services:** the Minecraft server (world-v11) and the library container; no agents or background jobs.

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
- **Scripts outside the bridge** must `os.chdir(app/)` and call `bridge.common.load_env()` before writing: without them `worlds.region_dir()` points at a world called "world" that does not exist, and the anvil writer cannot find the game version ("No chunk or level.dat says which game version"). `circuit/common.py: write_pass` does both.
- **The formula-1 plugin is not installed** as a plugin, so `subagent_type: adamsapple` does not exist. Run it as a general-purpose agent that first reads `plugins/formula-1/agents/adamsapple.md` and its skills.
- **Stopping the server for offline writes kicks players:** warn in chat a minute before (`bridge cmd "say ..."`).
- **F1's positions drift in Monaco's tunnel** by up to about 18 m: never use them for the road's shape there.

