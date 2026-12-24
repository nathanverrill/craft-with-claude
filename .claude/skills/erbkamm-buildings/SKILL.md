---
name: erbkamm-buildings
description: Use when many real buildings are raised from OpenStreetMap outlines in Louis Erbkamm's manner - height from tags, neighbours or type, building parts, roof shapes by region and age, wall materials that hold a district together, street fronts and party walls, windows and doors, simple interiors by use, and landmarks that need a 3D model instead of an outline.
research:
  - docs/builders/erbkamm.md
---

# Buildings by the hundred

Which outline, tags and parts: `osm-structures`. Here is what to do when most
of the tags are missing, which is common: a height may be mapped
for a quarter of the buildings and a roof shape for almost none. Figures marked * are Arnis's.

## Height

Take the first that applies, and keep a note of which:

1. `height`, which includes the roof; walls are `height` less `roof:height`.
2. `building:levels`: 3 m a storey for homes, 4* for offices, shops and public
   buildings, and about 2 more for the ground floor and top slab. `roof:levels` adds a roof.
3. A measured surface less ground (`real-world-data`), when the file is there.
4. **Neighbours:** the middle value of at least three like buildings, of similar
   size, within 70 m, then 150 m*. A row shares its eaves.
5. **Type and size,** picked by a seeded choice from a short list: houses 1 to 3
   storeys, flats 3 to 6, shops 1 to 2, offices by floor area, garages and sheds
   3 blocks, barns 5 to 7, warehouses 5 to 9, churches 10 to 14*.

`storeys` in `map_plan.py` does 1, 2, 4 and 5. Avoid `bridge.geo.height` for
untagged buildings: it gives every one 6 m, and a street all one height is the
surest sign of a default. If `height` and `levels` disagree, `height` wins and
storeys stretch between 3 and 5 blocks.

## Parts

- If the parts cover half the outline or more, build the parts and leave the
  outline out (`parts_cover`). Otherwise build both.
- Parts are **one building:** they take its type, material, colour and seed unless
  mapped otherwise. A cathedral mapped as 83 plain parts once came out of Arnis as flats
  with balconies.
- `min_height` lifts a part; hold it up by something real.
- Outlines with courtyards: leave the hole open to the sky and give it walls and
  windows too.

## Roofs

- A mapped `roof:shape`, `roof:height`, `roof:direction` and material win.
- Otherwise by **region, age, size and neighbours,** in odds, not all alike. Central
  European old town: mostly pitched. Post-war and new blocks, big halls, and eight
  storeys and up: flat. North American centre: flat; its houses pitched. Hot dry
  towns: mostly flat.
- In a terrace use gables with the ridge along the street, never a hip against a
  party wall. A narrow old northern house may turn its gable to the street.
- Slopes stop growing: an inferred roof rises 9 at most*, then runs flat.
- L and T plans get wings with a ridge each.
- A building enclosed by a taller one gets a flat roof.
- Flat roofs need an edge and something on them: parapet, vents, a stair head.

## Walls and streets

- `building:material` and `building:colour` win. Otherwise **choose per district,
  not per house:** a palette of three or four walls and two roofs that belong to
  the region, and let the seed choose within it. Random walls per house read as noise.
- **Sort each wall first:** street front, back, party wall, open side.
  - Street front: doors, shop windows, even bays, solid corners, a cornice.
  - Back: plainer, fewer windows.
  - Party wall: blank up to the neighbour's roof, windows above it.
- Lay windows out per straight run of wall, centred, one row a storey. Set the
  glass back a block where the wall is thick enough. On diagonal walls keep the
  pattern by distance along the wall, not by x or z.
- **Which side is the front:** the wall nearest the road named in `addr:street`, else the
  nearest road that is not `service`. A corner shop has two.
- Awnings hang over the pavement 3 up or more, and never over a road or a track, where 5 clear
  blocks are needed.
- Doors at mapped `entrance` points, else one on the street front. Check it opens
  onto ground at the same level; on a slope the floor sits at the door's height.
- Shops on the ground floor where the map has a `shop` or `amenity` inside.

For a building seen up close, use `grian-detail` or `keralis-modern` on
top of the mapped footprint, height and roof.

## Interiors

Off unless asked: Arnis leaves them off by default too. When asked, furnish by use: shop
below, flats above; classrooms; pews. Floors at the storey heights of the windows,
a stair that reaches each floor, light in every room. Never in a tower, monument
or hall that has none.

## Landmarks

An outline cannot describe the Eiffel Tower: an older Arnis world made it a
plain box with rooms inside. So before the first tile:

1. List what everyone will look for: `wikidata`, `historic`, `man_made=tower`,
   `tourism=attraction`, the biggest and tallest.
2. For each, take the best of: detailed mapped parts; a 3D model with a licence
   that allows it, through `bridge import` sized to the real height (the person must agree to any
   fetch); a hand-designed build by another builder or architect.
3. Skip its outline, and the buildings within its footprint, in the general pass.
4. Until it is made, leave the site as bare paving and say so. A gap is honest; a wrong box
   is not.

Also skip or treat apart: `building=roof` (a roof on posts, open below),
`construction` (frame and scaffold), `ruins`, `location=underground` (nothing above ground).
