# Craft with Claude: achievements and stats

Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Every figure here comes from the project's own logs in `app/logs/` (gitignored, kept on this computer). Each section says when its figures were counted.

| Log | What it holds | Lines on 7 December |
|---|---|---|
| `events.jsonl` | every prompt heard, status step, block batch, compare, undo and fast phrase | 19,470 |
| `blocks.jsonl` | every block command the bridge sent, with its request id (since 6 December) | 270,256 |
| `turns.jsonl` | each Claude Code turn, with its time, tokens and model | 1,265 |
| `worlds.jsonl` | the worlds' sizes and blocks placed | 119 |
| `minecraft/` | the server's own log, copied with addresses removed (since 7 December) | 40 files |

Time is given as working hours.

## Later on 7 December: the README's example built live, and twelve clockmaker agents

Counted on 7 December 2026 from the report for that day (5.3 working hours, Claude busy for 3.8):
71 requests, 171 builds, about 1.44 million cells placed, 16 commits, a median of 0.5 s to the
first feedback in the game.

- **Achieved:** the README's own example request built by three agents at once, each in a named person's technique.
  - **Measured by:** "Make a house designed by Frank Lloyd Wright with a car in the driveway
    designed by Frank Gehry. Put a big statue in front with makeup by Raven." `grian` (Wright's
    technique) finished the house in 14.5 minutes, `rage` (Gehry's) the car and driveway in 4.0, and
    `pearl` (Raven's makeup) the statue in 16.9, all running together. The house is about 6,800
    blocks and the car and drive about 770. Every pass was checked cell by cell with
    `bridge compare`, with 0 placing errors. Asked for "much larger", `pearl` rebuilt the statue at
    79 blocks tall (about 12,400 blocks) in 7.7 minutes, with a turned head, a face in relief,
    fingers and jewellery.
  - **By doing:** a sketch at the crosshair within seconds, then one cube per part, each handed to the
    builder whose technique fits, with the designer's skills loaded into that builder (one handoff).
  - **Why it matters:** a sentence naming three real designers becomes one scene in about a quarter of
    an hour, and a change of mind ("cancel", "put it where I'm looking", "much larger") is one more
    sentence.
- **Achieved:** a new optional plugin of clockmakers, watchmakers and a clock-tower architect.
  - **Measured by:** 12 agents and 36 skills in `plugins/clockmakers/`: John Harrison and Clickspring
    (clocks with gears), Lord Grimthorpe and Augustus Pugin (the Westminster clock and its tower),
    Breguet, Adrien Philippe, F. A. Lange and George Daniels (historical watchmakers), and Philippe
    Dufour, F.P. Journe, Kari Voutilainen and Roger W. Smith (working today). All 12 passed the
    source check; their research in `docs/clockmakers/` links 286 sources, every item marked
    **said** or **inferred**. Each researcher took 6.5 to 9.6 minutes, six at a time.
  - **By doing:** one brief for every researcher with a gate (write nothing unless the person's method
    can be cited from sources read in full), "found, not read" lists, and working values labelled
    wherever a source gives no number, which is most tooth counts.
  - **Why it matters:** clock towers, gear trains and watches can now be directed by the people who
    defined them, and every rule can be traced to where it came from.
- **Achieved:** the project explained as a case study.
  - **Measured by:** a published case study page covering the brief, how a request becomes blocks,
    before-and-after results, the four-agent Buddha build, the phone and languages, how agents are
    made from public YouTube tutorials and other sources (with the prompts and a researcher brief),
    all agents by kind, what was dropped, and screenshots of this build going up.
  - **By doing:** every figure taken from this file and the day's reports.
  - **Why it matters:** the project can be shown to others in one page.

## 6 and 7 December: builds that check themselves, and a simpler app

Counted on 7 December 2026 over 8.8 working hours from the start of 6 December: 167 requests,
262 builds, about 1.6 million cells placed, 35 commits. Claude was busy for 5.8 of those hours;
the median request took 17 s, and the game showed the first feedback in a median of 0.4 s.

- **Achieved:** a large designed build with four agents, placed and checked with no block set by hand.
  - **Measured by:** "Buddha in a formula one car driving through a small town in the fall": 78,159
    cells in 41 passes from `keralis`, `rage`, `pearl` and `scar`, the first blocks 92 s after the
    request, done in 24.6 minutes including a change of livery to Williams mid-build. 0 placing
    errors, 40 cell-by-cell checks over 146,479 cells, and 0 `fill` or `setblock` commands typed by
    hand. In the world-v9 session earlier the same day, builders sent 861 commands by hand across
    38 builds, 226 of them re-placing doors, plants and hanging blocks the bridge had broken.
  - **By doing:**
    - two-part and hanging blocks placed last by exact `setblock`, after what they rest on;
    - `bridge compare`, which checks every cell of a grid against the world and writes a grid of
      just what differs, to put again;
    - each pass joining its build through the build list, so the saved `.nbt` holds the whole build.
  - **Why it matters:** builders spend their time building, and "is it right?" has a yes or no answer.
- **Achieved:** a cube can hold any number of kinds of block, and how block characters work is explained on one page.
  - **Measured by:** 21,593 grid characters, up from about 90; `bridge cube` had refused 6 cubes in
    the world-v9 session. A published explainer, "Blocks and grid characters", shows a grid turning
    into blocks, the character ranges with their counts, and the nine steps from a character to a
    block in the world and back.
  - **By doing:** palette characters beyond ASCII (other alphabets, then CJK ideographs), written as
    UTF-8; the explainer written from the bridge's code.
  - **Why it matters:** detailed builds no longer have to be cut into smaller cubes, and anyone can
    see how a builder's file becomes blocks.
- **Achieved:** the server's own log is complete and safe to read.
  - **Measured by:** 39 finished logs back to 4 December plus the current one (about 100 MB) copied,
    with 0 address-like strings left in the copy. Docker's copy had kept only the last two hours.
    Once both were recording every block, the server log and the bridge's `blocks.jsonl` agreed
    block for block (10,241 each).
  - **By doing:** `bridge logs`, run as each turn ends, copying the log out with every address
    removed; a request id on every status bar and every bridge log line; mcpq's debug lines on.
  - **Why it matters:** any build can be checked from two independent records.
- **Achieved:** builds placing at the same time no longer queue behind each other.
  - **Measured by:** in the world-v9 session up to 16 builds were placing within the same five
    minutes, and the busiest minute held the shared lock for about 57 s of placing. The lock is now
    held only while the request's state is read and saved.
  - **By doing:** placing blocks outside the lock, then attaching to the request again to update it;
    and showing a build a tenth at a time (`BRIDGE_GROW_STEPS`), where the growing animation had
    been 72% of live placing time.
  - **Why it matters:** several agents can build at once without waiting on each other.
- **Achieved:** a simpler application.
  - **Measured by:** the library (search over research and skills) set aside after 0 searches in 37
    agent runs; `app/bridge/__main__.py` cut from 1,694 lines to 294, with no file in the bridge over
    600; 14 of the limits the bridge set on building now settings in `app/.env`.
  - **By doing:** keeping the library whole on its own branch to bring back later; moving the
    command code into modules by job, unchanged; reading limits from `app/.env` when they are used.
  - **Why it matters:** fewer moving parts to run, read and change.
- **Achieved:** the record of every turn is whole again.
  - **Measured by:** 1,263 turns caught up into `turns.jsonl`, after the end-of-turn hook had been
    failing quietly on a transcript with an empty token count.
  - **By doing:** treating an empty count as none, and copying the server log before the stats.
  - **Why it matters:** reports and these figures rest on it.
- **Achieved:** the beacon is seen where work begins.
  - **Measured by:** the player's report that it was out of sight until they looked up; it now sits
    on the surface at the build site, and a spot ahead of a flying player drops to the ground.
  - **By doing:** `BRIDGE_BEACON_LIFT` 0 by default, and the ground height from the live connection.
  - **Why it matters:** the first sign that a request was understood is where the player is looking.
- **Achieved:** every change is tested on every push.
  - **Measured by:** 291 tests, up from 256 on 4 December, none needing a server, with a GitHub workflow (`.github/workflows/tests.yml`) set to run them on each push.
  - **By doing:** a test for each fix above, in plain-Python fakes of the server and the world.
  - **Why it matters:** the bridge can change quickly without breaking the game.

## Talking from a phone, in any language

The phone page lets someone in the game make requests from their phone, on the home Wi-Fi, with no internet on the phone.

| Achieved | Measured by | By doing |
|---|---|---|
| Requests from a phone with no internet, for a named player | requests sent from a phone and done in the game for that gamertag | a small HTTPS page served by the bridge, asking for the gamertag once |
| Pairing by scanning a code | `app/PHONE.png`, opened on the computer and scanned | `qrencode` writing the address as a QR code that stays on the computer; Claude never sees the address |
| Speech to text on the computer | 0.12–0.18 s a request in English (base model), 0.45 s in Spanish (small model) | whisper.cpp's server, started by `bridge web` |
| Requests in other languages | a typed Spanish request done in the game; a spoken "que se haga de noche" turned into "night" and run at once | Whisper's multilingual model detects the language, and gives an English version that is tried against the instant phrases; anything else goes to Claude as said, marked with its language |
| The translation is shown | "Translated from Spanish: night" on the page and in game chat; Claude's bar says "Translating Spanish to English" | the instant phrase notes it; a rule in `CLAUDE.md` tells Claude to |
| Phone requests on the user's own Claude sign-in | a request that failed with "credit balance too low" | stopping an API key in the shell from reaching the page's Claude runs |

Why it matters: anyone can ask for a build in their own language, standing in the game, from a phone with no data plan, and a known phrase still lands in about a second.

- Two passes for another language: 1.2–1.5 s, against well under a second in English.
- Whisper's translation is rough ("haz que llueva" came out "I ask you"). The page now also matches Spanish, Greek and Hebrew words directly, near-misses included; anything else goes to Claude, which understands those languages well.
- Tested with a synthetic Spanish voice; single words came through worst, so full sentences work best.
- The multilingual model takes about 0.6 GB while the page runs.
- Hold-to-talk still needs checking on more phones; the phone's keyboard microphone in the text box works on any of them.

## The project so far

Counted on 4 December 2026, from the last full report then, over 13.5 working hours. Claude was busy for 7.5 of them.

| | |
|---|---|
| Prompts | 257 in 12 Claude Code sessions |
| Tokens read | about 466 million, 98.1% of them from cache |
| Tokens written | 2.6 million, 874k of them thinking |
| Blocks placed | about 375,000 since logging began (an upper bound) |
| Agents | 50: 22 built in, 28 in five plugins |
| Skills | 170 |
| Research | 47 files, about 133,000 words, 644 linked sources and 181 cited YouTube videos |
| Bridge | 5,672 lines of Python, standard library only |
| Tests | 256, all passing, none needing a server |

- **Achieved:** the first block of a designed build appears 6.3 times sooner.
  - **Measured by:** time to first block fell from 7 min 33 s to 1 min 12 s on the same Water Lilies request.
  - **By doing:**
    - a beacon at the crosshair the moment a prompt arrives;
    - a sketch put in before any design work;
    - builders that hand over blocks, not code;
    - builds that grow layer by layer.
  - **Why it matters:** players see work start straight away instead of waiting in silence.
- **Achieved:** common spoken commands are effectively instant.
  - **Measured by:** a median of 0.07 s, down from about 5 s.
  - **By doing:** phrase matching in the prompt hook, before any model runs.
  - **Why it matters:** "sheep", "set them on fire" and "blow them up" respond at once.
- **Achieved:** blocks go into the world about 25 times faster.
  - **Measured by:** the same synthetic landscape, timed over RCON and over the live connection.
  - **By doing:** one call for every position of a block type, through the local `mcpq` plugin, with RCON as the fallback.
  - **Why it matters:** big builds land in seconds, and grow visibly as they go.
- **Achieved:** any build can be repeated in seconds.
  - **Measured by:** a 3,377-block statue repeated in 10 s.
  - **By doing:** every placed grid is saved as a standard Minecraft structure file (`.nbt`).
  - **Why it matters:** "put another one there" needs no model at all, local or Claude.
- **Achieved:** worlds can be versioned and reset safely.
  - **Measured by:** worlds v1 to v5, each kept with its own build list and undo, and 15 archives; nothing has been deleted.
  - **By doing:** a world folder per version, selected by one setting.
  - **Why it matters:** the world can be reset after a release without losing the old one.
- **Achieved:** every claim here can be checked.
  - **Measured by:** the four logs above.
  - **By doing:** every bridge action is logged as it happens, and Claude Code's transcripts are copied into `turns.jsonl` when each turn ends.
  - **Why it matters:** speed-ups and comparisons are measured, not guessed.
- **Achieved:** passwords, addresses and sign-in tokens never enter the conversation.
  - **Measured by:** 9 actions stopped by permission rules, and no secret printed.
  - **By doing:** deny rules on secret files, and a bridge that reads them itself.
  - **Why it matters:** secrets stay on the computer.
