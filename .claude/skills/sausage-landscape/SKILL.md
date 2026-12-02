---
name: sausage-landscape
description: Use when placing or generating custom trees, ground dressing around a build, or a cave or underground base in Mythical Sausage's style - the base-branches-tips-connect tree method with per-species droop, matching ground cover, and the rough-curve-colour-beam method for natural caves.
---

# Trees, ground and caves

Source: `docs/builders/sausage.md` (ns86kA_28NQ, oUHPny1wJjQ,
fq79bUXR5no, 1R6zyIN_rzo, ABqXpewIIxg, S9RWxWDEwmw, p8-NPgNvZX8).

## Custom trees: the order

1. **Base:** trunk plus roots of stairs, slabs and sideways logs.
2. **Branches:** limbs of all-bark wood blocks, ending in fences at most
   two out; fences also smooth a bend. Add a limb wherever a direction
   looks empty.
3. **Wrap the tips:** leaves round each branch end, top and sides, few
   underneath.
4. **Connect:** fill between the clumps, leaving gaps so sky shows from
   below.
5. **Droop:** hang leaves under the crown by species.
6. **Check every side**; fix the weak one. Stop when it reads.
7. **Ground dressing** to match.

## Species

| Tree | Trunk and limbs | Leaves | Ground |
|---|---|---|---|
| Oak | thick curving base, straight angled limbs | moderate, a little droop | coarse dirt, grass, podzol, logs in the ground |
| Spruce | single trunk ~11 high; limbs in tiers every 3, at most 3 long | tiers smaller upward, then break the pattern; little droop | podzol, mossy cobble, gravel, coarse dirt, stones |
| Birch | split trunk twisting up; limbs up and to the side, never down | at the tips, out and up; trunk visible | coarse dirt, flowers, grass |
| Jungle | 2x2 ~23 high, buttress base; branches bigger higher up | umbrella crown, ~75% droop; vines on the trunk only; cocoa | oak leaf bushes, coarse dirt, podzol, dead bush |
| Acacia | thick plus-shaped base; double-thick angled limbs | wide, almost no droop; only the top canopy joins | tall grass, dead bush, coarse dirt |
| Dark oak | ~4x4 base 8 high, roots stepping 1-4; limbs up and out, drop limbs under | ~40% droop; mushroom blocks on the side | spruce bushes, ferns, mossy rocks, mushrooms |

Look at photos of the real species before building an unfamiliar one.

## Life around a build

- Wrap the base of every build in bushes, tall grass, flowers, ferns
  and berry bushes; patches of coarse dirt and podzol; a few rocks with
  mossy cobble. Leave the ground uneven.

## Caves and underground bases

1. **Shape:** blast or carve a rough, irregular hollow; plan zones
   (storage, kitchen, beds, crops, workshop, pens) as pockets off a
   main hall.
2. **Floor:** coarse dirt, grass, gravel, cobble, mossy stone and plank
   patches, with dips and step-ups.
3. **Rough walls** in plain stone, then **curve** them with smooth
   stone slabs and stairs; set stairs into the wall to break it.
4. **Colour:** earth tones (mossy, coarse dirt, dirt, a brown powder)
   and some cobble or andesite slabs in place of smooth ones.
5. **Beams:** wood beams crossing at random and running into the
   walls, barrels hanging from them, leaves on top over hidden light;
   stalagmites.
6. **Rooms:** furnish from `sausage-interiors`; crops need shafts to
   the sky hidden in surface bushes; a portal recessed so its frame
   hides; noisy things deepest in.

## In generator code

- Trees follow the same seven steps as functions: `trunk`, `limbs`
  (a list of polylines), `wrap_tips` (leaf cells within radius 1-2 of
  each limb end, few below), `connect` (add leaves between tips with a
  seeded fill fraction under 1 so gaps remain), `droop` (extend leaf
  columns down under the crown with probability = the species' droop,
  shortening with distance from the trunk), `check` (count leaves per
  side and top up the thinnest side).
- Keep the species table as data: droop fraction, tier spacing, max
  limb length, max fence reach. Seed per tree.
- Leaves need `persistent=true` or they decay away from logs.
- Ground dressing is a ring around the footprint: a value from distance
  to the wall plus smooth noise picks bush, tall grass, flower or bare,
  thinning outward.
- Caves: instead of TNT, carve with smooth noise blobs (`mc-generator`),
  then a curve pass that replaces edge cells with slabs or stairs facing
  into the void, then a colour pass by smooth noise.
