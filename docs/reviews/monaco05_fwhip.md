Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Monaco at 0.5 m (world-v11): the town, reviewed in fWhip's manner

Critic: the `fwhip` agent (fWhip's reviewing technique, skills `fwhip-critique` and `critique-format`), 2026-12-17.
Request: "as accurate as possible Monaco circuit so it looks spot-on from a flythrough perspective... make it epically awesome".

Work judged: the district styles and town plan by **keralis** (`styles.json`), extruded by `app/generators/circuit/buildings.py`;
the ground (`ground.py`), trees (`trees.py`, `vegetation.py`), boats (`boats.py`) and race-day kit (`raceday.py`), all scripts.
The landmarks are by **gehry** with a second pass by **grian** (Casino), **keralis** (Hôtel de Paris, Fairmont),
**rizzial** (Sainte-Dévote), **zonex** (Palace), **bdubs** (Oceanographic Museum), **wright** in `styles.json` / **grian** with
Keralis's modern skill in commit 581a76b (Yacht Club) and **alpine1** (Stade Nautique). Four are mid-refinement, so I judge only how
they sit in the town, not their details.

## What I looked at

Eight new renders in `app/out/render/`: `fwhip_harbour_water.png`, `fwhip_albert1er.png`, `fwhip_casino_district.png`,
`fwhip_fairmont_portier.png`, `fwhip_rock.png`, `fwhip_condamine.png`, `fwhip_establish_harbour.png`, `fwhip_establish_montecarlo.png`;
the earlier `m05_harbour.png`, `m05_rascasse.png`, `m05_pits_v.png`, `m05_casino_front.png`, `m05_chicane_open.png`;
`bridge column` at nine spots; the facade code in `buildings.py` (`building()`), the ground classes in `ground.py`, `styles.json`
and the README's known issues.

Which checks apply: this is a harbour town around a circuit, so all nine apply to the buildings, streets and ground. The track
surface, kerbs, barriers and run-off are outside this critic's material and are not judged.

## Verdict

From the air it is unmistakably Monaco: the real LiDAR heights give the real skyline, the harbour full of yachts, the Rock and
the Casino on its terrace, and the districts mostly hold together. Up close and from a low flythrough it is a town nobody lives
in: every ordinary building has the same grid face, roofs read as contour maps, the ground between buildings is lawn or bare
stone, and there is not one café table, lamp, awning or planter outside the race-day kit.

## Score: 6 / 10 (working scale)

- Base 7: the four rules hold in three of three regions checked (Monte-Carlo 4 of 4; La Condamine and Monaco-Ville 3 of 4, colour
  split by the brown `terracotta` slabs).
- +1 varied skyline (scan heights, towers, the Rock, the Casino domes).
- −1 bland streets (no props of any kind off the track), −1 hard edges (buildings straight onto lawn or raw stone, the sea floor's
  stepped rings).
- Not added: street life, working edges, a purpose per ordinary building. Sight lines are the real town's and work, but nothing
  was added to sharpen them.

## What works

1. **The skyline.** `fwhip_rock.png`, `m05_rascasse.png`: the Rock with buildings along its crest, the towers of La Condamine and
   Monte-Carlo stepping up behind the harbour. Height varies because the scan does; no equal boxes.
2. **Districts as families.** Monte-Carlo's cream, white and grey with quartz trim (`fwhip_establish_montecarlo.png`) next to
   La Condamine's pink and ochre (`fwhip_albert1er.png`) reads as two quarters of one town. Pink, yellow and white terracotta
   tie La Condamine to Monaco-Ville.
3. **The harbour and the plane trees.** Moored yachts by the hundred and the tree lines along Boulevard Albert 1er
   (`fwhip_albert1er.png`, `m05_harbour.png`) are the most lived-in thing in the build.

## What does not work (most important first)

1. **Streets are bare (check 7, Life).** Off the track there is nothing: no awnings, café terraces, lamps, planters, benches,
   flags, kiosks or parked scooters (`fwhip_condamine.png`, `fwhip_albert1er.png`, `m05_pits_v.png`). Monaco's ground floors are
   all shops and cafés; this is the biggest gap between "accurate" and "awesome".
2. **Lawn and raw stone where the town is paved (checks 4 and 8).** In La Condamine the ground between buildings is `grass_block`
   (`fwhip_condamine.png`): the scan-only cells cut out as "vegetation" become parkland. Steep ground shows as plain grey `stone`
   (`fwhip_casino_district.png` foreground, `m05_pits_v.png` hillside). Buildings meet it with no plinth.
3. **Roofs read as noise (check 6).** Each roof cell picks `roof_pitched` or `roof_flat` on its own slope, so pitched roofs come out
   orange-and-grey speckled (`m05_pits_v.png`, `m05_rascasse.png` foreground), and flat roofs show the scan's height steps as
   contour lines (`fwhip_establish_montecarlo.png`, lower left and right). The roofscape is what a flythrough sees most.
4. **Brown slabs (check 9, and the colour rule in La Condamine).** Plain `terracotta` reads as dark brick-brown; on the long quay
   block under the Rock and on the tall towers (`fwhip_rock.png`, `fwhip_harbour_water.png`, `m05_harbour.png`) it becomes the
   main colour of the harbour view. Monaco is ochre, salmon and cream.
5. **One face for every building (checks 1 and 3).** The same bay, window and trim-every-floor grid on a 1900s villa and a
   30-storey tower; balconies are in the config but not placed; long frontages (the quay block, 150 m) are one wall with one
   colour. Nothing says which building is a hotel, a block of flats or a shop.
6. **Slivers and blank towers.** Thin, one-to-two-block-thick wall slabs standing in the grass of La Condamine
   (`fwhip_condamine.png`, centre) and a scan-only tower at Portier with no windows at all (`fwhip_fairmont_portier.png`, centre).
   Inner step faces down to a lower roof are also windowless wall.
7. **The sea floor shows its terraces (check 8).** Through clear water the invented floor reads as concentric steps
   (`fwhip_establish_harbour.png`, `fwhip_harbour_water.png`).

## Fixes, ranked by how much they lift the flythrough

1. **Pave the town.** `app/generators/circuit/ground.py`: a cell classed GREEN only because the scan's surface is over ground
   becomes GREEN only where `vegetation.green_mask` is 1 (or the OSM tags in `GREEN_TAGS` say park); otherwise PAVED. Inside
   the Monaco-Ville and La Condamine polygons pave with a 3:1 mix of `polished_andesite` and `smooth_sandstone`
   (chosen by a hash of x, z in 4x4 patches, not single cells); keep Monte-Carlo `polished_andesite`. Steep faces (STEEP_K)
   get a mix of `stone`, `andesite`, `tuff` and `mossy_stone_bricks` by 3x3 patch, plus `vine` hung on the top two blocks of
   every steep face over 6 blocks high, on one face cell in four.
2. **One roof per building, and roof life.** `app/generators/circuit/buildings.py`, `building()`: decide pitched or flat once per
   building (pitched if over 40% of its cells pass the slope test), not per cell. Flat roofs: draw every inner height step's top
   edge in `trim` instead of `roof_flat`, so steps read as parapets, not contour lines; then on every flat roof add, by a hash of
   the building id, one lift-housing box (3x3x3 in the wall block) on roofs over 200 m², 2 to 4 AC units (1x1x1
   `light_gray_concrete` with a `iron_trapdoor` lid) per 150 m², and on one roof in three a planter strip (`moss_block` under
   `flowering_azalea` and `potted` palms) along one parapet. Pitched roofs: all `roof_pitched`, with a `smooth_sandstone` ridge row.
3. **Street life script.** A new `app/generators/circuit/streetlife.py` (config `app/generators/circuits/monaco05/streetlife.json`),
   run after `buildings.py`, placing only on PAVED or FOOT cells and never in the strip or a `keep` box:
   - awnings: over the ground-floor bay of street-facing facades, a one-block-deep strip of `*_wool` carpet on fence posts or of
     coloured `*_banner`, on one building in three by building id; colours by district (La Condamine and Monaco-Ville: red, green,
     dark blue, white; Monte-Carlo: black and white);
   - café terraces: a group of 2 or 3 tables (`spruce_fence` + `spruce_pressure_plate`, `spruce_stairs` chairs, a white `banner`
     parasol on a fence post) in front of one awning in two, every 40 to 90 m along footways and pedestrian streets, with gaps;
   - lamps every 25 m both sides of roads tagged primary, secondary and tertiary (`polished_blackstone_wall` 4 high, `lantern`);
   - planters (`decorated_pot` or `potted_azalea_bush` on `smooth_sandstone_slab`) in pairs every 30 m along Boulevard Albert 1er,
     Avenue de Monte-Carlo and Avenue des Beaux-Arts;
   - Monaco flags (red over white `banner`) on one lamp in four along the lap, and on the parapet of buildings facing the track
     every 20 m of frontage.
4. **Warm the La Condamine and Monaco-Ville palettes.** `app/generators/circuits/monaco05/styles.json`: remove `terracotta` from both
   `walls` lists and use `yellow_terracotta`, `pink_terracotta`, `white_terracotta`, `smooth_sandstone`, `orange_terracotta`
   (one in seven, for the ochre-orange fronts), with `light_gray_terracotta` only in Monaco-Ville. In `buildings.py`, for a facade
   longer than 40 blocks (20 m), change the wall block every 24 to 36 blocks along it (hash of building id and segment), with a
   `trim` pier at each change, so long blocks read as the row of buildings they are.
5. **A tower style and balconies.** `styles.json`: add a `Tower` style used by `buildings.py` for any building whose roof is over
   30 m above its base, in any district: walls `white_concrete` and `smooth_quartz`, window `light_blue_stained_glass_pane` the
   full bay width less one, `trim` only every second floor; and place the configured `balcony` on every second bay from the second
   floor up on street-facing facades, in the outer cell row (a `smooth_quartz_slab` floor and the balcony block as rail), so no
   balcony crosses the footprint into the street.
6. **Clean up slivers and blank faces.** `buildings.py`, `_scan_buildings`: drop scan-only components less than 6 blocks thick in
   both directions unless they touch a mapped building; give scan-only buildings the full facade (windows, trim) like mapped ones;
   on inner faces that drop a full floor or more to a lower roof, apply the same window rule as outer walls.
7. **A plinth.** `buildings.py`: the lowest 2 blocks of every outer wall in the district's base (`polished_andesite` in Monte-Carlo,
   `smooth_sandstone` in La Condamine and Monaco-Ville), and the shopfront glass only on facades that face a road or footway
   (OSM), with plain wall and windows on the others.
8. **Hide the sea floor's steps.** `app/generators/circuit/sea.py`: add ±1 block of noise to the floor depth in 5x5 patches and
   mix `sand`, `gravel`, `mud` and `clay` by patch, so the stepped rings disappear under the water.

If only five are done: 1, 2, 3, 4, 5. Fixes 1 and 2 change most of the pixels in any aerial frame; 3 is what makes it look lived in
at street height.

## What I could not judge

- Interiors (they are shells) and the town at night: no night render, and the street-lighting fix is untested by eye.
- Fontvieille and the frame's outer edges: none of my views reached them.
- Building-by-building accuracy against the aerial photos; I judged the town as a place, not the survey.
- The landmarks' own details (four are mid-refinement).
- Some views were weaker than planned: `fwhip_establish_harbour.png` is mostly open sea (the camera looked past the town) and
  `fwhip_albert1er.png` is close to a facade, so the harbour establishing view relies on the earlier `m05_harbour.png`.
- Two columns (x 2300 z 1000, x 2500 z 1250) show a building or roof with air beneath it over the ground; it may be an overhang
  of the Rock or a floating building. Worth one `column` check by the coordinator; I did not render it close.
