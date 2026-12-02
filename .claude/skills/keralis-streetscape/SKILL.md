---
name: keralis-streetscape
description: Use when filling streets, squares, courtyards and waterfronts with life - storefronts, street furniture, lamps, crossings, laundry lines, bridges and underpasses, rooftop clutter, fake lived-in windows, construction sites, trees and bushes, piers and working harbours. Keralis's street-life and planting rules and how to place them along streets in a generator.
---

# Streets, squares and the water's edge

Source: `docs/builders/keralis.md` (s30rVgtECgU, DYXUtR118FA,
6FEOauZuM6M, fnPGTHl3msE, oMEzxQs2Uro, q1l0b5VgHp0, XrHmZtGU-ZQ,
d6oiFezFBpo, 9F0fazNPIZ8, 6yjQJ39s3VA, ZphGLVAkLHM).

## Fronts

- Ground floor shops (bakery, clothes, restaurant, fishmonger), homes
  above. Tell each shop by what shows in its window and a coloured
  awning.
- Paint fronts: cyan, pink, yellow, orange read as real streets.
- Balconies on many fronts, bushes on ledges, one front that juts out
  at a corner.
- Frescoes above the shop line in map art.

## Furniture

- Post boxes, parking machines, painted parking bays, trash bins, stop
  posts, small street trees, benches.
- Lamp: yellow concrete with a redstone lamp and a daylight sensor.
- Corner bollards at sharp building corners.
- A paved crossing where a lane meets a main street.
- Laundry lines across lanes, sagging slightly; banners here and there.

## Over and under the road

- A road on a bridge wants an arch or a double arch; a steep ramp wants
  support beams under it.
- An underpass gets a mural and room for a skate park or market.
- A sky train or monorail on its own track along a street adds motion
  to the skyline.

## Rooftops and windows

- Air-conditioning units, vent drums, a helipad, roof terraces, a roof
  pool on the lower wing.
- Empty buildings: block the inside of windows so they do not show
  void, and light a few upper windows so the flats look lived in.
- A building site as a set piece: scaffolding round a half tower, a
  crane, a road for the lorries.

## Trees and bushes

- Never leave a street without bushes; trees make a street.
- Plant in offset groups: three of one tree at slightly different
  heights, never in a row, never mirrored either side of a door.
- One tree in front of whatever is ugly, one behind, offset.
- A big crooked tree leaning across water frames the view from the far
  side.
- Less is more in a yard: about five trees for a shop yard.
- A rock divider and shrubs instead of a wall; a boulder where a road
  forks; retaining walls on terraced fields.
- Borrow the neighbour's tree style so the backdrop matches.

## The water's edge

- Replace a messy shore with docks: wharves, cranes, depots, a shipyard
  with gates for ships and a catwalk across it.
- Decide whether a harbour is working (cranes, crates, grime) or
  welcoming (a tree or statue on the quay); do not mix the two.
- Piers with small fishing decks off them and stairs to the water; nets;
  one coloured awning.
- Bushes and rocks on the harbour floor; boats of every kind moored.

## In generator code

- Walk each street segment as a polyline and place furniture at a
  spacing (lamps every 8 to 12, a bin or post box every 15 to 20),
  alternating sides, with a seeded jitter of one or two blocks. Skip a
  slot that falls within two blocks of a door, a crossing or an
  intersection.
- Trees from a small list of species per district; place them in groups
  of one to three with a seeded offset and height difference, and keep
  a cap per street (a named constant) so a review can turn it.
- Laundry: pick lane cells where both sides are walls at the same
  height, string a line between them one block below the lower eave and
  drop the middle cell by one.
- Lit windows: choose a seeded fraction (about one in six) of
  upper-storey window cells and put a light block behind them; fill the
  rest of an empty interior's window backs with a dark solid block.
- Every placed item checks the street keep-out mask so nothing blocks a
  walking line.

Armor-stand props, villager shopkeepers and mob-pulled boats are entity
tricks.
