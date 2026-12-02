---
name: cortez-gardens
description: Use when designing or generating a small landscape or garden in Cortezerino's style - 16x16 chunk builds that tile together, parks with entrances on every side, layered stone-and-gravel paths, still ponds with waterlogged rims, bamboo and sugar cane at set heights, leaf-block bushes and potted tiny trees, stone lanterns, lantern posts, arched bridges, torii gates, benches and pergolas, and cherry trees built in slices.
---

# Gardens and chunk builds

Source: `docs/builders/cortez.md` (qDBgVv7aG9A, hCAZJ9rJ6kE,
BP3OgV5VMcU, tgcAIIq2GsU, B0co1AH-QU8).

## Modules

- A garden is a 16x16 chunk build (or 2x2 chunks) with a marker
  border; modules tile into larger groups or slot into a compound.
  Remove the border at the end and blend the edge with leaf bushes and
  grass.
- A park rectangle (25x45) with an entrance on every side can sit in
  a town block or along a path. Edge it with a leaf hedge, broken at
  each entrance by lantern posts.
- A module cut by a wall is built only where it fits.

## Order of work

1. Border and front.
2. Dig in passes: one depth or one material per pass, from an aerial
   map.
3. Bed and banks, paths, then ground lights.
4. Water, then underwater planting.
5. Structures: bridge, lanterns, torii, seats.
6. Tall plants (bamboo, cane), then bushes, then flowers, then grass
   and petals, then fish.
7. Fill any dirt that shows under stairs or objects.

## Ground and paths

- Paths mix coarse dirt, path blocks, cobblestone, andesite, gravel
  and stone, with stairs where an edge steps; or mostly path blocks
  with the odd coarse dirt; or rooted dirt and coarse dirt stepping
  stones.
- Ground lights: a light block sunk flush under moss carpet (gray or
  light gray carpet in stone).
- Pebbles: stone buttons on rocks, grass and sand.
- Raked-sand patch: sand with buttons as stones.

## Ponds

- Sand floor; bed and banks of stone, andesite, cobblestone and mossy
  cobblestone as blocks, stairs and bottom slabs, gravel patches;
  rim rocks mixed cell by cell with coarse dirt and grass.
- Water one block below the rim; every stair and slab at or under the
  water line waterlogged; still water only.
- Seagrass (tall in the deep part), lily pads, sea pickles, fish.
- Compound ponds: rectangles two deep, sand floor, one layer of water.

## Planting

- Bushes are leaf blocks: jungle leaves most, then azalea, flowering
  azalea, oak and mangrove leaves.
- Tiny tree: flower pot with a dead bush and two leaf blocks above;
  a decorated pot under it for height.
- Bamboo and sugar cane at set heights: cap with string at the height
  wanted (scaffolding to reach it), plant, grow. Vary heights from
  three to ten.
- Flowers in small mixed groups (lilacs, peonies, rose bushes, tulips,
  alliums, orchids); pink petals sparingly and on one side only.
- Bank planting: melons, big dripleaf, large ferns.
- A podzol bed boxed with trapdoors for rose bushes.

## Structures

- Stone lantern: dirt core ringed by stone stairs (one mossy), a stone
  block, upside-down stone brick stairs, a shroomlight boxed in
  trapdoors, a stone brick cap with slabs, one mossy; vary which
  blocks are mossy between a pair.
- Lantern posts: a wall block (red sandstone, andesite, red nether
  brick) with a lantern; a fence stack with a lantern on the middle
  one.
- Arched bridge: log posts in the banks, slab beams, a slab deck
  rising in runs of five to a flat top three wide, stair and trapdoor
  railing, a lantern post at each corner.
- Torii: wall-block bases, three fences up each side with one more
  poking toward the middle, a fence gate between, a row of five
  trapdoors across the top.
- Seat: put-out campfires as a bench under a four-fence frame with
  gates across the top and a trapdoor canopy; trapdoor-and-slab
  benches.
- Pergola walk: fence posts four tall joined by fence gates at the top
  over a slab walk.
- Boulder: stone and andesite blocks, stairs and slabs wrapped round
  each other.

## Cherry trees

- Trunk of nether bricks and their slabs and stairs mixed with cherry
  log and wood, splitting into three; branches of nether brick walls
  (low) and fences (above), one slab out on the diagonal for a bend;
  lanterns on chains from the branches.
- Canopy in horizontal slices (seven to nine), each slice from a
  top-down plan, with a marker pillar as the vertical reference and
  temporary supports where leaves do not touch.

## In generator code

- A module is a 16x16 (or 32x32) array set at an origin; keep the
  border as a separate ring that is never written to the world.
- Store the pond and path design as a stack of layer maps (dig depth,
  then one material per layer) exactly as the tutorials do; a map is
  a set of `(x, z)` per layer, so a review can compare passes.
- Water level `w` = rim height minus one. Set `waterlogged=true` on
  every stair and slab at or below `w`; assert no water cell is at the
  rim height and no water cell has air beside it at or below `w`.
- Stone mixes in banks and paths: choose the variant per cell from a
  thresholded smooth-noise field so variants clump; never per-cell
  uniform random.
- Bamboo and cane: place the plant column directly at the chosen
  height and a string block above it; take heights from a seeded list
  with a minimum spread between neighbours.
- Canopy slices: store the tree as `{y: set((x, z))}`, place bottom-up
  after the trunk, and apply the `mc-generator` leaf rule.
- Cap counts in named constants: bushes, flowers, petals, buttons,
  lantern posts per module.
- The lily pad on a coral fan over a cherry trapdoor, and plants
  hung from chains, are Java placement behaviour; Cortez says they may
  not work on Bedrock Edition.
