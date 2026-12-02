---
name: sausage-build
description: Use whenever a survival-friendly house, base, cave base, church, wall, room or decorated space is designed, generated, furnished or reviewed in Mythical Sausage's style. The Mythical Sausage method end to end - counted layout, wireframe, plain walls, roof, texture pass, window and trim kit, interior kit, hidden light, then plants around the base - and a review pass. Load the topic skill for the part being built.
---

# Building the Mythical Sausage way

Techniques studied from Mythical Sausage (YouTube @TheMythicalSausage:
the How to Build tutorials, Building with Sausage, the build-ideas
compilations). The full catalog with source videos is
`docs/builders/sausage.md`. This skill is the process; the topic skills
hold the detail:

| Part of the build | Skill |
|---|---|
| timber-frame and stone houses, churches, walls and palisades, roofs, windows, trim | `sausage-facades` |
| furniture, kitchens, bathrooms, wallpaper, room dividers, indoor plants | `sausage-interiors` |
| hidden light, hanging lights, chandeliers, lamp posts | `sausage-lighting` |
| custom trees, ground dressing, cave and underground bases | `sausage-landscape` |

## The order of work

1. **Purpose and rooms.** Say what the place is for and list its rooms
   or zones (storage, kitchen, beds, crops, workshop). A base is planned
   zone by zone before anything is placed.
2. **Layout.** Mark the footprint on the ground and count it: posts
   every fourth block (a space of three), floor heights in blocks, the
   bays and pop-outs. Keep the counts as numbers; the build is
   reproducible from them.
3. **Wireframe.** Raise the posts and corner pillars in one plain block,
   then the cross beams at each floor level. Mirror: build one side and
   repeat it on the other.
4. **Walls and plinth.** A plinth (two courses and an upside-down stair
   course), then infill in one plain block. Recess every window and door
   by one so the surround has room.
5. **Roof.** A step pattern of stairs to the ridge, slabs and trapdoors
   along the eave, smaller roofs recessed by one where they meet, a
   chimney or tower to break the line.
6. **Texture pass.** Only now: sprinkle a second and third block into
   walls (stripped wood into planks, stone into stone bricks, granite
   into brick); rougher and mossier toward the bottom, smoother toward
   the top.
7. **Trim kit.** Upside-down stairs every other block under eaves with
   slabs between; trapdoor shutters beside every window; flower boxes;
   barrels plugging beam ends; buttons on exposed log ends.
8. **Interior.** Furnish each room from the interior kit: seats, tables,
   shelves, planters, wallpaper on double-thick walls. Change one block
   per repeat so no two pieces match.
9. **Light.** Hidden first (carpet over a light, light under leaves),
   then hanging lights and chandeliers where a room needs a centrepiece.
10. **Life around it.** Bushes, tall grass, flowers, ferns and berry
   bushes wrapped round the base; coarse dirt and podzol patches; an
   uneven ground line. Every build ends here.
11. **Review.** Walk round it and inside it. Check: is every window
   recessed and shuttered; does the roof have an eave trim; is any wall
   one flat block with no texture; did any kit piece repeat unchanged;
   are the lights hidden; is the base bare; does the build lean on an
   entity, redstone or a client-specific trick? Fix and look again.

## Where the style needs care

- Mythical Sausage mirrors whole houses. For a single building that
  reads as crafted; across a street or district, vary counts and add a
  bay on one side so the houses do not stamp out the same.
- Several kits use blank signs, item frames, paintings and armor
  stands; item frames, paintings and armor stands are entities.
- Leaf blocks look fluffier in their videos because of a resource pack;
  in vanilla a single leaf block on a pot reads flatter, so use two or
  three where a bush must read.

Patterns for writing builds as seeded generators are in `mc-generator`.
