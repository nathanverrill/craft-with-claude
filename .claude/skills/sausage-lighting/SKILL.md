---
name: sausage-lighting
description: Use when lighting any build, room, street, cave or garden in Mythical Sausage's style - hidden light (carpet, leaves, glass in grass, cauldrons), hanging lanterns on hopper mounts, chandeliers, ceiling fans, lamp posts and festival lines.
---

# Lighting

Source: `docs/builders/sausage.md` (AELzxoE4Nng, TDD6-oin84k,
wlIluLJmn_k, fq79bUXR5no, oUHPny1wJjQ, 2zm7eKlK5bw, hHiG7M7DMww).

Hide the light source first; show a fixture only where it is the
centrepiece.

## Hidden light

- **Carpet over a light** (glowstone or a jack o'lantern): their
  favourite; reads as a rug.
- **Under leaves:** a light under a leaf block, in a garden, along a
  wall, on top of cave beams. Jack o'lanterns give a warm tone.
- **Glass in grass:** a light set in the ground under green stained
  glass among grass, sunk a block for a better blend; for streets.
- **Through a cauldron:** a light under a cauldron for a sink or drain.
- **Behind storage:** a light behind a wall of slabs and chests.
- **Behind a painting** (an entity): see the catalog.

## Hanging lights

- **Mount:** a hopper on the ceiling (or an anvil and a hopper). The
  "chain" under it is any stack of iron bars, glass panes, fences and
  walls; hang the lantern at the bottom.
- **Ceiling fan:** a wall at the top, a fence, trapdoors round as
  blades, a light; banners round the light as a variant.
- **End rods:** two stacked downward with a lantern under.
- **Medieval:** a hopper and grindstone with a campfire under and a
  chain to a lantern; campfires interleaved in the chain.
- **Chandeliers:** a plus of fences and walls with lanterns at the
  arms; a T of walls with grindstones and lanterns under; flower pots on
  top, trapdoors round the hub.
- **Lines:** soul lanterns and lanterns alternating every other one;
  lantern lines hung from walls and fence gates down a nave.
- **Festival lines:** hanging signs and banners between posts with
  lanterns.

## Lamps and posts

- Turtle eggs on an end rod; a chain, an end rod and a soul torch as a
  candle holder; sea pickles on end rods as tall candles.
- Post: a grindstone holding a lantern with trapdoors on top on a fence
  column; wall, fence and hopper with a lantern; walls with an
  anvil-hopper and lantern for a Victorian or steampunk street.
- Frog lights boxed in trapdoors on walls and fences; paper lanterns of
  banners over a frog light.

## Client care

- The creator believed a lantern boxed in trapdoors under an anvil and
  hopper works only on Java.
- The floating-lantern trick (vertical glass panes whose middle
  disappears) depends on a connected-textures mod; in vanilla the panes
  show.

## In generator code

- A hanging light is a column written top-down: mount, then the chain
  pieces, then `lantern[hanging=true]` last; emit it after the ceiling
  exists (see `mc-generator`).
- Hidden lights are a light block one cell under the cover block; place
  the light, then the carpet, leaves or glass. Leaves over a light need
  `persistent=true` so they do not decay.
- Space hidden lights from a value (distance along a route, a room
  centre) rather than a random scatter, so the light reads as a thread
  or a pool, and cap the count in a constant.
