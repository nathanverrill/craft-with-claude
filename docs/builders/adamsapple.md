# Build techniques - studied from AdamsApple

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Notes from 10 videos by AdamsApple (YouTube
[@AdamsApples](https://www.youtube.com/@AdamsApples)), read from their
auto-captions on 2026-12-16. He converts real circuits and racing-game
tracks into Minecraft and races them in ice boats. He runs the "FC1"
series ("formula craft one"), Grands Prix held on the weekends of real
Formula 1 races, with his community server's racers (3ht1rvXKQjM 0:00,
pn-gRr92ARQ 2:26, UO5xLrly1zY 11:48). His mountain-pass map Mount Akina
is the other well-known one (moPjqLGlNQ8). Each item carries the video id
and the nearest minute (`youtu.be/<id>`). This study is not affiliated
with or endorsed by him.

## What kind of source this is

- **Said** means he states it. **Inferred** means it is read from what he
  describes doing, or is this project's reading of it. Unmarked items are
  said.
- Three tutorials (WCrQ8-V6qkI, dOZrExpF_HE, UVkY9dn9LMc, 2023) are a
  three-part series on turning a 3D model into a Minecraft track. They are
  step by step and carry most of the method. They are tool tutorials:
  Blender, a model-to-schematic converter (captioned "obj schematic" /
  "objection schematic" [?]) and WorldEdit. The technique is recorded
  here; the tools are mapped onto this project's own at the end.
- The drift guide (ByZcY6JlwM4) is about driving, not building. What it
  says about the racing line, apexes and braking markers is what a track
  must offer a driver, so it is kept as design input (inferred).
- The Mount Akina videos (moPjqLGlNQ8, UO5xLrly1zY) tell how that map
  was built and how racers then drove it: what the guardrails, grass and
  ice did to the fastest lines.
- The race videos (LlzW-lBKEZU, 3ht1rvXKQjM, 9kanV2SAGyo, pn-gRr92ARQ)
  are live commentary with several voices. Only their openings talk about
  the build (Monaco 0:32 to 1:22, Silverstone 0:24 to 0:41, the French GP
  0:00 to 1:20); a few remarks later in them are kept.
- **He almost never gives sizes** beyond the converter's height setting
  and the distances he measures. Track widths, kerb and guardrail
  dimensions are not said. The skills give working sizes and say so.
- Left out on purpose: UVkY9dn9LMc 5:21 to 6:34, a passage about a paid
  track editor's licence, was not read and nothing is taken from it. The
  step-by-step for capturing Google Maps' 3D view with a graphics
  debugger (dOZrExpF_HE 0:00 to 7:39) is recorded only as "he captured
  the 3D view": this project takes real places from open data instead.
- Auto-captions mangle names: "render dock" is RenderDoc, "aceto
  Corsa"/"set of Corsa" is Assetto Corsa, "3D simmet" is 3D SimEd, "xn
  convert" is XnConvert, "Pulver card"/"Paul recard" is Paul Ricard,
  "grobnik"/"grab Nick" is Grobnik. Uncertain ones are marked [?].

## Philosophy

- **Bring real motorsport into Minecraft.** He started Akina to bring car
  culture closer to Minecraft, since few racing games let you build your
  own tracks (moPjqLGlNQ8 0:54 to 1:02). The series follows the real
  calendar: a Spa race the weekend F1's was rained off (LlzW-lBKEZU 0:00),
  Silverstone alongside the British GP (3ht1rvXKQjM 0:00).
- **Start from the real place, at one to one.** Akina was built from its
  real counterpart, Mount Haruna (moPjqLGlNQ8 1:20); Paul Ricard "one to
  one scale" on real terrain (pn-gRr92ARQ 0:16, 0:39); a converted map is
  scaled until it is "one-to-one" with real life (dOZrExpF_HE 19:23).
- **Data is the foundation, not the finish.** A converted model is a
  "baseline" (dOZrExpF_HE 17:12); its buildings look janky up close, but
  it is a far better start than nothing (dOZrExpF_HE 20:50 to 21:06). A
  sim-racing map gives the full layout and where the pits go
  (UVkY9dn9LMc 20:13). A borrowed Monaco "gave us a foundation" that his
  team then reworked for days (9kanV2SAGyo 0:41 to 0:57).
- **Check scale by measuring, not by eye.** Measure one known distance in
  the game and on the real map, and rescale by the ratio (dOZrExpF_HE
  17:38 to 19:49).
- **Drivable beats exact.** At true scale Akina's roads took "crazy
  bends" and big slants that were miserable to drift; he smoothed the land
  to the road (moPjqLGlNQ8 2:13 to 2:21, 3:22). He kept one map slightly
  oversized because it drove better than the real size (UVkY9dn9LMc 18:41
  to 18:50).
- **A track should race like the real one.** His Monaco was "pretty easy
  to overtake", which he counts as a miss, since the real one is not
  (9kanV2SAGyo 1:06).
- **Clean, exact finishing.** He placed Akina's trees where the reference
  has them, to under a metre, and calls himself "a little crazy" about
  clean foliage (moPjqLGlNQ8 3:16 to 3:33).
- **Do repeated paint with a tool, not by hand.** Paul Ricard's blue and
  red run-off stripes were laid by a teammate's paint system, so the track
  was done in three days (pn-gRr92ARQ 0:56 to 1:20).
- **Build together, credit everyone.** He thanks each helper by name
  (moPjqLGlNQ8 3:57); Silverstone came from the Build the Earth UK team
  (3ht1rvXKQjM 0:24); his technical director built tracks and the paint
  system (UO5xLrly1zY 11:32, pn-gRr92ARQ 1:05).

## Order of work: converting a model to a track

His series overview: get a model, prepare it in a 3D program (crop,
reduce, align), convert it to blocks, place it, measure, rescale, then
fix the palette (WCrQ8-V6qkI 0:08 to 1:54).

1. **Pick the source.** Three kinds: a game's model file (his example is a
   kart track), a capture of a real place's 3D map, or a sim-racing game's
   track (WCrQ8-V6qkI 0:08 to 1:05). For a real place with little 3D
   detail, a flat aerial picture with some elevation still helps
   (dOZrExpF_HE 6:12 to 6:44).
2. **One folder a track.** The source files in their own folder, each
   export in a numbered version folder ("V1"), and the 3D project saved so
   it can be re-exported (WCrQ8-V6qkI 6:04 to 6:19, 15:12 to 16:39).
3. **Check the model opens and carries its textures.** A model is its
   shape plus a material file naming its pictures; open it in a viewer
   before going on (WCrQ8-V6qkI 6:47 to 8:08).
4. **Crop to the track.** Remove the skybox, the far terrain, roads you do
   not need, and invisible walls and checkpoint boxes the game used
   (WCrQ8-V6qkI 10:16 to 11:31; UVkY9dn9LMc 7:05 to 9:11; dOZrExpF_HE 9:29
   to 9:54). Everything outside the track costs blocks and can crash the
   conversion (UVkY9dn9LMc 12:09 to 12:34).
5. **Reduce the detail.** Keep the model under about a million faces,
   better near 800,000, and do not reduce below about 0.6 of the original
   or the shape suffers (WCrQ8-V6qkI 12:25 to 13:21; UVkY9dn9LMc 12:49 to
   13:35).
6. **Square the start-finish line with the grid.** Rotate about the
   vertical until the main straight runs along an axis, then apply the
   rotation so later steps see it (WCrQ8-V6qkI 13:45 to 14:57; dOZrExpF_HE
   10:20 to 11:37; UVkY9dn9LMc 13:41 to 14:51). Straights along the grid
   "look better in Minecraft" (WCrQ8-V6qkI 14:16).
7. **Export as one file with the textures inside** (`.glb`), so the
   converter gets the colours without the material file (WCrQ8-V6qkI
   18:16 to 19:28; UVkY9dn9LMc 16:22 to 16:30).
8. **First conversion at a guessed size.** He sets the model's height in
   blocks, not its width, since tracks are wide and the converter caps
   size (WCrQ8-V6qkI 20:16 to 20:41): 50 for a kart track judged by its
   tallest trees (20:41 to 21:00), 80 for a city section with a Ferris
   wheel (dOZrExpF_HE 16:49 to 17:04), 30 then 40 for a drift track
   (UVkY9dn9LMc 16:38 to 16:54).
9. **Converter settings.** Leave every block in the palette on, or missing
   ones become air (WCrQ8-V6qkI 22:19 to 22:36). Dithering off: one block
   per colour area, to be swapped later (22:36 to 23:00). Falling blocks
   off (23:00; they fell in dOZrExpF_HE 23:10). Smoothness up a little for
   plainer surfaces (WCrQ8-V6qkI 23:14 to 23:47).
10. **Name each export with its size** ("cheap cheap beach 50"), so the
    scale used is known later (WCrQ8-V6qkI 25:30 to 25:46; UVkY9dn9LMc
    17:26).
11. **Place it in a test world.** An empty void world, one block to stand
    on, paste, fly round it (WCrQ8-V6qkI 26:10 to 26:46; UVkY9dn9LMc 17:51
    to 18:16).
12. **Measure and rescale.** Measure one straight in the game and the same
    straight on the real map or in the game it came from. Measure along a
    grid axis, never a diagonal (dOZrExpF_HE 17:38 to 18:03). The factor is
    real over measured; multiply the size by it and convert again: 500 m
    over 200 blocks is 2.5, so 80 becomes 200 (dOZrExpF_HE 19:08 to 19:49);
    454 over 358 is 1.27, so 60 becomes 76 (dOZrExpF_HE 22:07 to 22:45). The
    second pass measured 504 blocks against 501.69 m (dOZrExpF_HE 20:27 to
    20:42). On a straight that climbs, allow for the height the map's
    measure ignores (dOZrExpF_HE 21:54 to 22:07). Same method for a game
    track (WCrQ8-V6qkI 27:03 to 27:44).
13. **Fix the palette by area.** Select the track region and replace the
    converter's odd picks with sensible blocks: stained glass road to
    concrete, a blue run-off to grass, sculk trees to oak leaves; do the
    rest by hand (WCrQ8-V6qkI 27:52 to 28:39; UVkY9dn9LMc 19:06 to 20:13).
14. **Split what is too big.** Cut a large model into halves, quarters or
    sixths, convert each and join them in the world (dOZrExpF_HE 14:33 to
    16:24). Akina's 400-block-tall terrain was cut into pieces to fit the
    vanilla height limit and stitched back (moPjqLGlNQ8 2:29 to 2:52);
    selections that were too big crashed the game (2:45). Check the seams:
    the stitched mountain had "atrocious spikes" (2:52 to 3:01).

## Order of work: from converted land to a race track

- **Real terrain first.** Paul Ricard was laid on Build the Earth's one to
  one terrain (pn-gRr92ARQ 0:39 to 0:47). For Akina the built-in terrain
  was poor, so he took high-accuracy national elevation data and had it
  rendered for the game (moPjqLGlNQ8 1:20 to 2:13).
- **Then the road, by hand, start to finish:** fly the road, replace it
  with ice, set the lines and guardrails so racers do not fall off
  (moPjqLGlNQ8 3:09 to 3:22). On a ready-made circuit: "ice over the
  surface" and add timing (3ht1rvXKQjM 0:24 to 0:33; pn-gRr92ARQ 0:47 to
  0:56).
- **Then smooth the land to the road**, then the trees, placed exactly
  (moPjqLGlNQ8 3:22 to 3:33).
- **Then the run-off paint**, by tool (pn-gRr92ARQ 0:56 to 1:13).
- **Pits are part of every race**: racers must pass through the pit lane
  a set number of times (pn-gRr92ARQ 3:01 to 3:10; LlzW-lBKEZU 4:37 to
  8:22; 9kanV2SAGyo 3:16 to 3:41). So the pit lane is built and drivable,
  not decoration (inferred).
- **Water elevators** carry racers up somewhere at Silverstone ("water
  elevators well made", 3ht1rvXKQjM 2:29). Where and why is not said [?].

## What a track must give a driver (from the drift guide and Akina)

- **A racing line**: in wide, clip the apex, out wide; the outside line
  carries more speed than the inside (ByZcY6JlwM4 1:13 to 2:03). Some
  turns have more than one apex (2:12). Design reading: leave room on the
  outside of entry and exit (inferred).
- **Braking markers at the side** tell a driver when to turn in
  (ByZcY6JlwM4 2:51 to 3:00).
- **Corner angle sets the drift.** A kink needs little angle, a sharp turn
  a deep one, the "reverse entry" (ByZcY6JlwM4 3:16 to 3:32). Turns that
  chain into each other test the line (3:57 to 4:14).
- **Grass at the edge punishes**: running wide onto grass slows a boat
  (ByZcY6JlwM4 1:39; 3ht1rvXKQjM 5:01). Racers also use it on purpose: a
  "block stop", aiming at the grass to slow and line up (UO5xLrly1zY 3:03).
- **Ice grades matter.** Blue ice is more slippery than ice and so faster
  for boats; racers seek it out (UO5xLrly1zY 3:10 to 3:19). He does not
  say which ice he lays where.
- **Guardrails close to the road change the racing.** On Akina they were
  close enough that racers bounce off them ("wall taps") and keep speed
  (UO5xLrly1zY 5:24 to 6:22). Grass under a guardrail slowed exits; a
  racer tapped a grass block instead (12:15 to 12:37). Design reading:
  what lies at the foot of a barrier is part of the track (inferred).
- **Sketchy geometry shows.** A hairpin entry "a little bit sketchy" was
  noticed by the fastest racers (UO5xLrly1zY 10:47).
- **Bedrock boats behave differently**: grippier, faster, and with no
  control in the air (UO5xLrly1zY 8:33 to 8:41). Design reading: avoid
  jumps and drops that leave a boat airborne (inferred).
- **Seeing ahead.** Visibility through a drift is limited by the field of
  view; a camera mod helped beginners learn tracks (UO5xLrly1zY 17:45 to
  18:16). Design reading: keep the view into each corner open (inferred).
- **Timing must be accurate.** A command-block timer could not tell runs
  apart under a tenth of a second and lagged with chunk loading; a
  data-pack timer later measured to a 500th (UO5xLrly1zY 4:06 to 4:14, 7:29
  to 7:37, 9:51 to 10:16).

## The look of the series

- Boats retextured to look like F1 cars, through a resource pack
  (LlzW-lBKEZU 0:15 to 0:23).
- Event extras: weather (rain at Spa, LlzW-lBKEZU 1:07), switchable
  hazards worked by buttons (pn-gRr92ARQ 1:20 to 1:28, 10:13 to 11:19), a
  quick podium of coloured blocks with fireworks (pn-gRr92ARQ 15:09 to
  15:51).
- He builds the circuit "from scratch" when no one has one (3ht1rvXKQjM
  0:24); otherwise he starts from a community rendition and reworks it
  (9kanV2SAGyo 0:32 to 0:57).

## Fit to Craft with Claude

Here his conversion and track technique is the focus: tracks are built for
cars, as the real ones are. His ice-boat racing is used only when a request
asks for it (`iceboat-circuit`), and never changes a circuit by default.

His outside tools map onto this repo's own:

| He uses | Here |
|---|---|
| Build the Earth terrain, national elevation data | `bridge geo terrain` (skills `real-world-data`, `real-terrain`), fetched only with the person's go and `--online` |
| A captured 3D map of a real circuit | `bridge geo osm` and the circuit stages (`f1-circuit-from-map`, `docs/circuit-build-plan.md`): the track model from open data, laid by `track_paint.py` |
| Aerial view to see run-off colours and kerbs | `aerial-reference` skill |
| Game or sim models through Blender and a converter | `bridge import <file.glb> --size N` or `--scale 1`, `--turn` to square the straight; a model only from a file the person supplies |
| WorldEdit paste in a void world | `bridge put <file> --at X Y Z --facing F` at a clear spot |
| Measuring in game | the saved grid's cells, or `bridge column` at both ends of a straight |
| WorldEdit replace over a selection | a grid of swapped cells put again; `bridge compare` |
| Command-block paint | a tested script or generator (`track_paint.py` for track blocks) |
| Datapack timers, command-block hazards, resource packs, boats | not in this world: `WORLD_CONFIG.md` allows ordinary blocks only, no command blocks, datapacks or entities as detail |

## Sources

| source | title | date | what it gives |
|---|---|---|---|
| WCrQ8-V6qkI | Convert ANY game map to Minecraft | 2023-08-15 | the whole conversion: crop, reduce, align, size, palette, measure |
| dOZrExpF_HE | Convert Google Maps to Minecraft | 2023-08-16 | rescaling by measurement, splitting a big map, a real circuit as baseline |
| UVkY9dn9LMc | Convert Sim Racing maps to Minecraft (Assetto Corsa, Rfactor) | 2023-08-22 | cropping a sim track, palette fixes, keeping a size that drives well (5:21 to 6:34 not read) |
| ByZcY6JlwM4 | How to Drift in Minecraft, A Guide to Ice Boat Racing | 2021-07-17 | racing line, apex, braking markers, corner angle |
| moPjqLGlNQ8 | Minecraft MOUNT AKINA - The Perfect Ice Boat Racing Map | 2021-04-12 | real terrain, slicing and stitching, ice, lines, guardrails, smoothing, trees |
| UO5xLrly1zY | The World Record History of Mount Akina, Minecraft Ice Boat Racing | 2022-10-15 | how guardrails, grass and blue ice shape the fastest lines; timing; Bedrock |
| pn-gRr92ARQ | The F1 French GP but in Minecraft | 2021-06-23 | Paul Ricard one to one on real terrain; run-off stripes by tool |
| 3ht1rvXKQjM | The Minecraft F1 Boat Race of Silverstone, British Grand Prix | 2021-07-21 | FC1; a Build the Earth circuit iced over |
| 9kanV2SAGyo | The RIGGED Minecraft F1 Boat Race of Monaco | 2021-05-26 | a borrowed track reworked; overtaking too easy |
| LlzW-lBKEZU | F1 Cancelled Spa, so we did it in Minecraft | 2021-09-01 | F1-car boat textures; pit stops; weather |
