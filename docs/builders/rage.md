# Build techniques - studied from RagePlaysGames

Notes from 14 videos by RagePlaysGames (YouTube
[@rageplaysgames](https://www.youtube.com/@rageplaysgames), 588K
subscribers), read from auto-captions on 2026-11-12. He is a **Create mod**
creator, not a decorative builder: every video is a working machine - a
factory, a production chain, a train, a walking mech, a plane or an airship
that flies. What he says out loud is mostly how the machine works and what
went wrong; most of the look is built in montage and seldom described. So
this catalog is strong on order of work, mechanisms and fixes, and thinner
on blocks and palettes. Caption-mangled names are marked [?].

Mods matter more here than for any other builder in this folder. Base
**Create** is assumed throughout; anything from an addon is tagged with the
addon's name, or with [addon?] when he never names it. He states no
Minecraft version, Create version or loader in any of these videos. A
technique that needs Create or an addon cannot be used in a world without
it: the "Without Create" section at the end says what carries over.

Videos read:

| id | title | date |
|---|---|---|
| Yy2DDk0AUM4 | Create Mod Trains in Minecraft are INSANE! | 2022-07 |
| NTmeiCRx4ek | The BEST Start with Create in Minecraft Hardcore | 2023-05 |
| C9MVzW_Q0r4 | I Built an IRON FACTORY with Create in Minecraft Hardcore | 2024-01 |
| 2NYl6MKrEnA | I Built a GOLD FACTORY with Create in Minecraft Hardcore | 2024-08 |
| v7UddmzzQzU | I Built the Ultimate Create Mod Village in Minecraft Hardcore | 2024-12 |
| IsbvF7lrTMg | I Made a Working Battle Mech with Create! | 2025-09 |
| SEjxb9hhO7I | I Made a Working A-10 Warthog with Create! | 2025-11 |
| FBvQs0cqrG0 | I Made a Working Spider Mech with Create! | 2025-12 |
| VQ-fSl3YUp0 | I Made a Working Airship with Create! | 2026-04 |
| LFcVWx4UZEs | Create Aeronautics is INSANE! | 2026-04 |
| fAE5AwRMZ6A | I Made a Working Death Star with Create! | 2026-05 |
| yEMSptsvXUQ | I Made a Working Star Destroyer with Create! | 2026-07 |
| 8Nnvir9MOIo | Ruining Minecraft with Create | 2026-07 |
| RCfATYAsuA0 | Industrializing Minecraft with Create | 2026-10 |

## Principles

- **It has to work.** The build is judged by whether it runs: a factory
  is measured in items per minute, a plane must take off and land, a
  smokestack must actually vent. "Most people make decorative smoke
  stacks"; his are piped (8Nnvir9MOIo, RCfATYAsuA0, C9MVzW_Q0r4).
- **But show the machine.** Moving parts are the decoration: a windmill
  on the outside "ties the build together", exposed cogwheels "look kind
  of cool", open ceilings over the machine room, more tanks than needed
  to show the liquid (v7UddmzzQzU). "All the create stuff looks really
  cool on its own", so machine floors stay bare (C9MVzW_Q0r4).
- **Readability over efficiency, where it is cheap.** Brass funnels on
  every basin because "they look way nicer"; nine bulk blasters where
  fewer would do; andesite spent to make pipe runs neat (C9MVzW_Q0r4,
  v7UddmzzQzU, 8Nnvir9MOIo).
- **Crude first, clean later.** Hook it up "extremely crudely", test,
  then case it and tidy; rebuild the machine room "slightly better
  literally every single episode" (C9MVzW_Q0r4, RCfATYAsuA0).
- **One system at a time, tested after each.** Power, then each stage of
  the line; or physics, lift, balance, thrust, gear, weapons, controls
  (C9MVzW_Q0r4, SEjxb9hhO7I, yEMSptsvXUQ).
- **Measure it.** Run for a fixed time and count (about 6,300 ingots an
  hour, ~100 a minute); read live lift per balloon from the diagram view;
  read tilt in degrees (C9MVzW_Q0r4, yEMSptsvXUQ).
- **Copy what works.** Four identical factory modules rather than one
  giant line; one proven windmill design reused across farms
  (2NYl6MKrEnA, v7UddmzzQzU).
- **Match the reference.** Vehicles are compared with a reference photo
  throughout; "lore accurate" is the test: thrusters where the real ones
  are, the right gun, the right plume colour (SEjxb9hhO7I, IsbvF7lrTMg,
  fAE5AwRMZ6A).
- **Industry against nature is the picture.** A big factory set in a
  cherry grove with petals falling in front is "so aesthetic"; pollution
  rising over it is the story (8Nnvir9MOIo).

## Order of work: a factory

1. **Materials first.** Mining trip for the resource, then a long crafting
   session that fills a chest and the toolbox with parts, then a site
   (C9MVzW_Q0r4, 2NYl6MKrEnA). He never counts quantities ahead and makes
   return trips; check leftover chests before crafting (v7UddmzzQzU).
2. **Upgrade the tools that make the parts** before mass-producing them:
   speed up the existing ore line; link mechanical crafters so one input
   feeds the ring (C9MVzW_Q0r4, 2NYl6MKrEnA).
3. **Site:** "not too close, not too far" from base; clear, level, then
   reshape the landform and detail it before machines go in
   (C9MVzW_Q0r4). For a whole site, a gantry of drills sweeping layer by
   layer ("reverse 3D printer"), then pump out the water it exposes
   (2NYl6MKrEnA); for fill, a schematic cannon printing a dirt box
   (v7UddmzzQzU).
4. **Shell:** dig the room, fix the walls, lay floors, light everything
   against spawns - before any technical work (C9MVzW_Q0r4).
5. **Power first,** built and tested before the line (C9MVzW_Q0r4,
   2NYl6MKrEnA).
6. **Storage end first** when spacing a line, so everything else can be
   spaced back from it (C9MVzW_Q0r4).
7. **Follow the material** from input to output, testing each stage
   (C9MVzW_Q0r4).
8. **Measure,** and if output is low enlarge the input stage, not the
   later ones (C9MVzW_Q0r4).
9. **Master switch** before the first full run: one lever on a named
   redstone-link frequency, matching links on a clutch in each module
   (2NYl6MKrEnA).
10. **Tidy:** casing, walls, a cozy upper room with non-torch lighting and a
    display board reading the vault (C9MVzW_Q0r4).

Industry grows in tiers: a temporary water-wheel rig makes the first
machines and brass; brass gives deployers, precision mechanisms and
mechanical crafters; then steel; then oil. Each tier's rig is torn down and
the power area reworked once it has done its job (8Nnvir9MOIo).

## Order of work: a village or base

- Scout; refuse a site with poor terrain unless nothing better exists, and
  then treat it as "a total tear down" (v7UddmzzQzU).
- Tear down, flatten the whole site, build the centre (trading area)
  first, then one building per job - farmhouse, enchanter, forge,
  workshop - each in the largest empty space left, the last big one in the
  last corner (v7UddmzzQzU).
- Each building in three passes: rough outline; a vanilla texture and
  detail pass ("HGTV before and after"); then the machines inside.
  Outdoor decoration waits for one whole-site pass at the end: small
  houses, paths, trees and props in the "dead space" (v7UddmzzQzU).
- Carry the kit as a minecart contraption full of chests, picked up whole
  (8Nnvir9MOIo, v7UddmzzQzU, RCfATYAsuA0).

## Order of work: a vehicle

1. **Test the key part alone** (three autocannons side by side; a tiny hot
   air balloon before the airship) and "build a plane around it"
   (SEjxb9hhO7I, VQ-fSl3YUp0, LFcVWx4UZEs).
2. **Scale from the reference's real dimensions,** then scale up if the
   systems won't fit: the A-10 went from 1:1 to 1.5:1, compared side by
   side. Or for looks: the Star Destroyer bigger than the Death Star
   because "it'll probably look cooler" (SEjxb9hhO7I, yEMSptsvXUQ).
3. **Big hulls start as an outline or skeleton,** filled with WorldEdit
   (the Death Star: an outline 161 wide) (fAE5AwRMZ6A, yEMSptsvXUQ).
4. **Mechs: mechanism first, body last** - legs, gait, gyros and turning
   proven on a bare frame (IsbvF7lrTMg, FBvQs0cqrG0). **Planes and ships:
   shape first, then flight,** with a quick placement test of thrusters
   before the look pass (SEjxb9hhO7I, yEMSptsvXUQ).
5. **Stack systems one at a time:** physics object, lift, balance, thrust
   and steering, gear, weapons, shields, controller (SEjxb9hhO7I,
   yEMSptsvXUQ, fAE5AwRMZ6A). Riskiest last (the bombs).
6. **Leave room inside for systems;** weight added late breaks balance
   (wool to stone took the Death Star from ~16,857 to 65,000 "kg")
   (yEMSptsvXUQ, fAE5AwRMZ6A).
7. **Back up** a fragile build as a schematic (FBvQs0cqrG0); wire the
   controls last, with the key list in front of you (21 keys)
   (yEMSptsvXUQ).

## Factory buildings and look

- **Palettes said aloud:** polished granite walls with brick and granite
  accents, or brick with polished granite and granite accents, under a
  deepslate roof (RCfATYAsuA0); a starter house of stone below and spruce
  above, then a colour pass "to really pop" (NTmeiCRx4ek); andesite for
  machines and pipe runs, cast iron pipes chosen to match grey machines
  (8Nnvir9MOIo); the oil rig mostly andesite with blocks recoloured to
  read as salt-rusted metal and vines as seaweed (RCfATYAsuA0).
- **Smokestacks** make a factory read as a factory - he built three, then
  made them emit. Exhaust he doesn't want seen goes out a small brick
  chimney behind the building: "you can't even tell it's there"
  (RCfATYAsuA0).
- **The power source on the outside:** windmills on the farmhouse and
  workshop; small water wheels round the town fountain, "not super
  intrusive but you can still see them"; two large wheels on the forge fed
  by a pond on top - no physical sense, but it reads (v7UddmzzQzU).
- **Machines on show inside:** open ceiling over the workshop centre;
  exposed cogs; extra tanks for the coloured liquid; lava behind every fan
  so it shows. Belts covered inside a cramped room were rejected
  (v7UddmzzQzU).
- **Hide the drive, show the machine:** shafts and gearboxes under the
  floor, covered (NTmeiCRx4ek); encased chain drives instead of
  gearboxes "saved this entire build" (v7UddmzzQzU).
- **Glass where the process is interesting:** copycat panels in glass case
  the lava cauldrons and the cobblestone generator (C9MVzW_Q0r4).
- **Lines must look even:** belts straight and level (a diagonal belt
  "physically pains me"), none crossing the middle of a floor; a row of
  presses only looks right if all of them run (C9MVzW_Q0r4).
- **A machine as furniture:** the starter kitchen - basin and mixer as
  the counter, a depot under a press, millstone, barrels and slabs on top,
  hanging lanterns, red carpet, crafting table and furnaces boxed in
  trapdoors (NTmeiCRx4ek).
- **Fun outputs:** weighted ejectors throwing product into the vault or a
  central pile, "completely unnecessary but it looks really funny"
  (2NYl6MKrEnA, RCfATYAsuA0).
- **Oil rig kit:** a big flare stack, the derrick straight over the well,
  assorted tanks, a decorative crane, catwalks and railings out over the
  water (his favourite part) (RCfATYAsuA0); a pump jack with truss in the
  middle "for aesthetics" (8Nnvir9MOIo, addon?: likely Create: The Factory
  Must Grow).
- **Ground:** pink petals over the factory grounds so grass couldn't
  regrow; it stayed because it read well (RCfATYAsuA0). Dripstone hung
  from granite inside (C9MVzW_Q0r4).
- **Mine entrance:** clearly marked, a 1 RPM lift inside - slow fits "a
  rickety old elevator" (v7UddmzzQzU).
- **The "advanced" multiblocks are plain grey boxes,** while simple Create
  machines look "infinitely cooler" - so the plain ones go where spinning
  intakes and pipes can dress them (8Nnvir9MOIo).

## Village layout

- Trading area in the middle; one fountain's water wheels power every
  stall round it (v7UddmzzQzU).
- Awkward slopes at the edge become fields, with a small path down; three
  fields on one vertical windmill; the farmhouse placed so a portable
  storage interface pulls wheat straight from the field (v7UddmzzQzU).
- Big buildings spaced apart; the gaps filled with small houses, each
  with its own visible power source used inside (v7UddmzzQzU).
- Inside a factory: ovens in one corner, the product piped across to the
  stove, the furnace in the centre, the stack above the multiblocks;
  pipes routed up into the stack; the speed controller inside the
  building (8Nnvir9MOIo).

## Production chains (base Create unless tagged)

- **Gantry cobblestone generator:** item vaults at the bottom (three
  layers on the gold factory), andesite funnels, spruce trapdoors that
  break the cobble, pumps holding a little lava, tanks with one bucket
  each, moved side to side on a gantry carriage and glued. "The last 5%
  takes even longer than the first 95%" (C9MVzW_Q0r4, 2NYl6MKrEnA).
- **Crushing wheel field:** pairs two across, five or six deep; chutes up
  from a vault, set diagonal to sit flush with the wall; fans lift items up
  the chutes; a main belt with a run of brass tunnels splits evenly to
  every chute. Half speed rather than 256 on the iron line; gearboxes fix
  wrong-way spin. They kill you if you walk into them: keep them out of
  walkways (C9MVzW_Q0r4). The gold factory: 72 wheels per module at 256,
  four modules - expect heavy power use and frame drops (2NYl6MKrEnA).
- **Bulk washing on the floor:** gravel as dropped items, water streams
  under both sides carrying it to one point, a fan blowing across through
  trapdoors. 19 wide is "the exact distance" a fan reaches at 256 RPM;
  fans from both ends overlap the middle (C9MVzW_Q0r4, 2NYl6MKrEnA).
- **Sorting:** a brass funnel filtered to the product pulls it up; a smart
  chute filtered to flint drops it into a lava channel (C9MVzW_Q0r4,
  2NYl6MKrEnA). Lift by fan, carry by belt (C9MVzW_Q0r4).
- **Pressing:** back belt feeding a row of basins through brass funnels,
  presses above, front belt to the vault, a trapdoor over the belt so
  items don't fly off; filter for ingots and blocks or the basins make
  iron trapdoors (C9MVzW_Q0r4).
- **Gold chain:** cobble → gravel → sand; washed for clay; clay pressed to
  blocks; blocks on a very slow belt bulk-blasted from both sides into
  terracotta; terracotta into a barrel that releases full stacks; crushed
  to red sand; washed for gold nuggets; each belt ends in a weighted
  ejector tuned to one central target (2NYl6MKrEnA).
- **Bread line:** windmill; portable storage interface from the field;
  millstone to flour; wash to dough; cook to bread - run slow so one
  washer and one cooker keep pace (v7UddmzzQzU).
- **Trading stall:** two front depots (pay, take); a smart observer under
  the payment depot; redstone that locks the goods barrel until the right
  payment is there; one mechanical arm takes payment in, another brings
  goods to the front (v7UddmzzQzU).
- **Steam power:** blaze burners at the base, tanks above, engines on the
  sides; water pumped straight from a river; a large cog driving a small
  one doubles pump speed (level 4); leave room to grow the boiler (3x2 now,
  4x2 later). Gold factory: one level-9 boiler per module (C9MVzW_Q0r4,
  2NYl6MKrEnA).
- **Burner refuel loop:** lava from pointed dripstone into cauldrons,
  pumped to a spout over a depot; a brass funnel lets only empty buckets
  onto the depot; an arm carries full buckets to every burner and returns
  empties. Forget the funnel and it stalls. Piping lava straight into
  burners needs an addon (C9MVzW_Q0r4, 2NYl6MKrEnA).
- **Speed tuning by trial:** 32 reversed worked where 40 didn't; for the
  crafters 64 and 96 failed and 67 was "the sweet spot" (C9MVzW_Q0r4,
  2NYl6MKrEnA). Mechanical crafters at 8 RPM on one windmill (v7UddmzzQzU).
- **Small facts:** one lost cobblestone can jam a belt; a hand-cranked
  press makes the first iron sheets; a mechanical saw fells a whole tree
  from a valid position; filling a boiler by bucket only works in creative
  (2NYl6MKrEnA, NTmeiCRx4ek, C9MVzW_Q0r4).
- **Steel and oil** (addon?: likely Create: The Factory Must Grow): coke
  ovens vented to a stack or they choke on their own exhaust; creosote
  piped to a blast stove fed by spinning air intakes; a hollow 3x3 blast
  furnace of fire clay bricks with reinforced corners; molten steel and
  slag cast in a basin. Oil: a surface scanner at 64 RPM finds the chunk;
  dig to the deposit at bedrock, run industrial pipe straight up, build
  the rig around the pipe; pump jack hand-crank tested; a distillation
  tower on fireboxes; gasoline to an engine that drives the pump jack;
  cold start by hand (8Nnvir9MOIo, RCfATYAsuA0). Pipe brackets keep two
  side-by-side lines from joining; transparent pipes while debugging
  (RCfATYAsuA0).
- **Pollution** (Pollution of the Realms; other parts addon?): furnaces,
  burners, campfires and ovens release visible gas that pools under
  ceilings, poisons, blinds, and turns grass to podzol. Vent it on purpose
  through stacks and roof holes so it collects as a cloud above the base;
  an optical sensor at range 5 opens a vent by redstone link when gas
  builds up; dust from crushing gets a drop space under the wheels, then
  vents and a pump to a chimney behind (8Nnvir9MOIo, RCfATYAsuA0).

## Trains (Yy2DDk0AUM4)

- Right-click a track end: the preview shows where a curve fits and where
  it is too sharp; right-click the target to lay the whole curve. Height
  changes build their own slope with girders under.
- Station on the track, named; "create a new train" from its menu; train
  casing on the highlighted track makes bogeys (click again for style).
- Glue the whole body; anything unglued stays behind (his first run left
  without the wheels on one side).
- Schedule: travel to A, travel to B, loop forever, given to a seated
  conductor.
- Steam look: a wide base across both bogeys, flywheels on the sides as
  wheels, chutes as stacks (two-high in front, small behind), grey stained
  glass round the cab.
- Not covered in these videos: signals, bridges, tunnels.

## Vehicles: shape and look

- **Copycat blocks are the hull:** light (~10 "kg" a block against ~4,737
  for one ordinary block that tipped the mech over), so the vehicle can
  fly or walk. Build the form untextured, then a separate colouring pass
  with a small palette - "the only six that don't look terrible together"
  for the A-10; orange and black from the reference for the mech
  (SEjxb9hhO7I, IsbvF7lrTMg; copycat addon?).
- **A working part as the detail:** a fan that really spins as the engine
  intake, the thruster behind it; a smokestack at the back of the mech
  "really ties it all together" (SEjxb9hhO7I, IsbvF7lrTMg).
- **A whole moving assembly beats a part pivoting alone:** the mech's
  lower arm pivots with the cannon rather than the cannon tilting on its
  own input ("really boring") (IsbvF7lrTMg).
- **Light the hull asymmetrically:** sea lanterns placed to "look random",
  which he found hard (yEMSptsvXUQ).
- **Plumes and beams from dyed laser pointers** (Create Aeronautics), the
  plume length tied to a velocity sensor so it grows with speed; a ring of
  pointers angled to meet for a superlaser (yEMSptsvXUQ, fAE5AwRMZ6A).
- **Airship:** open bays on each side for the propellers, a lantern,
  fences hanging as "random ropes"; shaping an intentionally messy
  envelope was harder than a neat one (VQ-fSl3YUp0).
- **Moving parts constrain the hull:** legs need clear swing room and
  stop blocks; some spots can't take a block because a part sweeps
  through them (FBvQs0cqrG0, fAE5AwRMZ6A).
- **Showcase only with shaders and Distant Horizons;** shaders break the
  laser beams in play (yEMSptsvXUQ, fAE5AwRMZ6A, VQ-fSl3YUp0).

## Vehicles: mechanisms (mods named where he names them)

- **Physics objects** (Create Aeronautics / Simulated): honey glue, then
  drag with the physics assembler; a slime ball splits; raise the glue
  range in config for huge ships (250-300) - big assemblies nearly crash
  the game. Corner blocks with no support assemble as separate objects and
  fall off (LFcVWx4UZEs, fAE5AwRMZ6A, yEMSptsvXUQ, VQ-fSl3YUp0). Older
  builds use Valkyrien Skies-family physics bearings, gyros and infusers
  (IsbvF7lrTMg, FBvQs0cqrG0).
- **Mass and balance:** check centre of mass with hitboxes; balance with
  dense blocks (lapis near the tail, diamond behind the middle - "the
  dumbest way" but it worked); centre of lift over centre of mass, read
  from the diagram view; one gyro fixed the airship's list (SEjxb9hhO7I,
  yEMSptsvXUQ, VQ-fSl3YUp0).
- **Lift:** small - hot air burner under an envelope, ceiling set by
  envelope volume, an altitude sensor switching it to bob between two
  heights; medium - several hot air pumps on solid burners with hoppers;
  heavy - steam engines into steam vents, lift by vent count, buttons
  stepping vent strength (LFcVWx4UZEs, VQ-fSl3YUp0, fAE5AwRMZ6A).
- **Self-levelling:** front and rear balloons on their own burners; a
  gimbal sensor drives an actuator on a 5-second timer (to stop
  oscillation) that trims each burner; tilt went from 2.89° to 0.24°
  (yEMSptsvXUQ).
- **Thrust and steering:** thrusters (Create Propulsion) fore and aft for
  travel, on the sides for turning (fAE5AwRMZ6A, yEMSptsvXUQ). Propellers:
  blade controller, propeller bearing, inverted clutch plus gearshift for
  reverse, motor; six double-length blades beat one wide one
  (VQ-fSl3YUp0). Aeronautics planes: sails as wings and symmetric sails as
  drag; torsion springs on bearings for control surfaces; opposite
  rotation for ailerons, same for elevators (Create Connected parts)
  (LFcVWx4UZEs).
- **Mech gait:** a gearbox swings legs opposite; a gearshift reverses on a
  pulse timer (Create Connected sequenced pulse generator, 10 ticks on, 10
  off); an inverted clutch toggles walking. Grow the leg one joint at a
  time (femur, tibia, foot), each a physics bearing plus gyro, with stop
  blocks against hyperextension. Gait is a balance of bearing RPM against
  gyro RPM round the centre of mass; body weight breaks the tune. Lock the
  bearings with a wrench so they follow the input. A centre propeller with
  few sails lifts a sagging body; corner thrusters turn; one up-thruster
  jumps (IsbvF7lrTMg, FBvQs0cqrG0).
- **Moving sub-parts:** a sequenced gearshift (turn 25° or 90°, wait for a
  pulse, turn back) behind an energy transmitter keeps the drive compact;
  bearings set to place only near their initial angle so landing gear can
  hide inside the hull; swivel bearings for turrets, two drives each (pan
  and tilt) and five keys (SEjxb9hhO7I, IsbvF7lrTMg, yEMSptsvXUQ).
- **Controls:** redstone links bound to keys; a linked controller for
  many keys, or a tweaked controller with a real gamepad for analog axes
  (expect inverted axes the first time); if everything runs backwards,
  flip every gearshift rather than relink (SEjxb9hhO7I, IsbvF7lrTMg,
  VQ-fSl3YUp0).
- **Weapons** (Create Big Cannons [?], "Tali Ho" [?]): autocannons with an
  impact fuse or rounds don't explode; an autoloader of depots, funnels,
  a smart chute and an arm; a charge sequence that ramps lasers up before
  firing (IsbvF7lrTMg, SEjxb9hhO7I, fAE5AwRMZ6A).
- **Hazards:** ships vanish ("no ship found") or crash the game when moved
  by hand rather than flown; a parked big ship lags the area; a crashing
  object breaks terrain (FBvQs0cqrG0, VQ-fSl3YUp0, yEMSptsvXUQ,
  LFcVWx4UZEs).

## Making it worth watching

- Start from a challenge or the next escalation; countdown before every
  test; keep the failures and the mistakes in; explain the clever system
  out loud, then show it working; before-and-after against the reference;
  end on a joyride and a funny defeat ("a couple blocks of dirt") (all
  vehicle videos).
- Diagram views, seat point of view, and walking the deck while it flies
  are the payoff shots (yEMSptsvXUQ, VQ-fSl3YUp0, LFcVWx4UZEs).

## Tools

Create's schematic table and schematic cannon (lower its delay to 1 in
Create's gameplay settings for speed; it skips blocks already placed and
does not treat path blocks as solid), toolbox, goggles, wrench, display
boards; WorldEdit (and a mod for WorldEdit on ships); VMod tool gun for
ship schematics; Fullbright for recording; Distant Horizons and shaders for
showcase shots (v7UddmzzQzU, yEMSptsvXUQ, FBvQs0cqrG0, C9MVzW_Q0r4).

## Without Create

In a vanilla world (or one with vanilla clients, such as Bedrock players
through Geyser) none of his machines run, and no Create block exists. What
carries over:

- **The industrial look, built as static blocks:** his palettes (polished
  granite with brick, deepslate roofs, stone-and-spruce houses, andesite
  and grey iron for machinery), smokestacks, flare stacks, catwalks and
  railings over water, tanks, a crane, a derrick over a well, pipes run
  straight and level and bundled side by side.
- **Machines as dressing:** vanilla stand-ins for Create parts - grindstones
  and chains for gears and belts, iron and copper blocks and bulbs for
  tanks and casings, lightning rods and iron bars for pipe and truss,
  cauldrons and campfires (smoke) for process, dispensers and hoppers for
  feeders - laid out in the order a real line would run (input, process,
  output, store) so it reads as a working plant.
- **Show the power source outside:** a water wheel or windmill shape on
  the building, even when it doesn't turn.
- **Real movement, sparingly:** pistons, observers and redstone lamps can
  make a part move or a light pulse, but only where redstone is allowed,
  it can't trap a player, and it survives the world's tick rules.
- **His order of work:** materials, site, shell lit before fit-out, power
  first, storage end first, follow the material, one module copied, the
  whole-site detail pass last.
- **Vehicles as sculpture:** his reference-and-scale method (real
  dimensions, then 1.5x if it reads small), the shape-first pass in plain
  blocks then a small palette, and a working-looking detail at each end
  (intake, stack, plume) apply to a parked, wrecked or docked vehicle.
- **Industry against nature:** a works set in the prettiest land nearby,
  with the scar it leaves (a capped shaft, a spill, burned or podzol
  ground, a cleared and half-replanted wood) as part of the build.
