---
name: f1-car
description: Use when an F1 car or a bust of an F1 driver is built in blocks - the car's scale, body, wheels, halo, wings and livery, and a driver's suit, head, hair and sponsor banners.
research:
  - docs/f1/f1-car.md
---

# F1 car and driver bust

Taken from Wheelassassin's three tutorials. The tutorials use item frames and sign text, which
this world refuses; use the block-only substitutes below.

## Order

1. **Body first, detail after.** Shape the car or the bust, then add livery, then logos. Build
   one half and copy it: symmetry is checked left against right before any detail.
2. **Count blocks per row** and write them in the spec; do not build by eye.
3. **Slabs and stairs for the form.** Slopes come from slabs, stairs and trapdoors.
4. **Keep the car dark.** Choose every detail block dark (black, gray, deepslate); only the logos
   and livery are light. End rods are the right mirrors and lamps; lightning rods are brown.

## The car

5. Wheels: `black_concrete`, three blocks of body between left and right. Fence gates are axles
   pointing in.
6. Body: `deepslate_tile_stairs` and slabs for the form; livery in the team colour (crimson stairs,
   slabs and trapdoor for Red Bull; red and yellow wool for the stripe).
7. Cockpit: halo from a fence gate with a slab above and a gap below; intake from upside-down stairs
   behind it; seat of black carpet.
8. Rear: engine block behind the head, rear wing from slabs; mirrors from end rods beside gray
   carpet.
9. Scale: sitting size (the tutorial's car can be sat in); for a car beside a circuit build use the
   real car at 1 block = 1 m (about 5.5 long, 2 wide) *working*.

## The bust

10. Body: coloured concrete powder and wool in rows of four to nine; white concrete collar and
    sponsor strip; white carpet stripes; shoulders carry sponsor patches.
11. Head: five wide, stripped birch (or oak) for skin, a one-block nose, white concrete eyes
    with a coloured pupil, ears one block out and exactly symmetric, a beard layer in oak.
12. Hair carries the likeness: dark oak planks, stairs and slabs; upside-down stairs and slabs for
    curls; trapdoors for eyebrows.
13. A shared suit means one body and several heads for a team of two.

## Logos and lettering without entities

14. A block that echoes a logo's shape stands in: bones for Puma, a nautilus shell for Shell,
    paper for HP. Use coloured concrete or terracotta for flat logos.
15. Banners: the tutorials make logos and letters on a loom (patterns plus borders). Banner
    pattern data is not carried by plain commands; check the bridge first, else build the logo
    from coloured blocks, a few cells high. Letters are lettering made of blocks.
16. Sign text and item frames are refused; do not use them. Keep the back plainer than the front.

## Review

- Left and right match. Nothing is a floating block.
- A dark car with its logos light, the livery colour right, the halo visible from above.
- No beacons left behind (`WORLD_CONFIG.md`).
