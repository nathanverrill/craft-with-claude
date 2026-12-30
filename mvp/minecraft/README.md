# A circuit in Minecraft at half a metre a block

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

Suzuka, as on an empty race-weekend morning in spring 2026 with the cherry trees in bloom. World `world-v13` (local only).

## How it is made
1. `suzuka/site.py` makes the plan of the ground from the circuit's maps, the ground survey and the aerial photograph.
2. One script a layer (`track pits stands tunnels landmarks roads buildings land trees`) puts blocks in a layer with `kit.py`. `suzuka/BRIEF.md` says who builds what and by which rules.
3. `compose.py` joins the layers into a volume; the race road is never overwritten. `check.py` measures it, `names.py` asks the server whether it knows every block, `render.py` makes pictures.
4. `put_world.sh <world>` stops the server, writes the volume into that world's files and starts it again; it refuses while players are online. `readback.py` compares the saved world with the plan.

`./build.sh` does steps 1 to 3 in order; name layers to do only those. A change to `track`, `pits`, `tunnels` or `landmarks` needs `roads buildings land trees` after it. Everything made lies in `mvp/data/minecraft/suzuka/` (not in git).

A new world: `PYTHONPATH=app python3 -m bridge world new <name> --flat`, then `put_world.sh`. It overwrites the chunks it covers, so never use it on a world with anything else in it.

## Frame
x = 2 × metres past the finish line along the main straight, z = 2 × metres to its right, y = 2 × metres above sea level. North is towards (−0.77, −0.64) in x and z.

## Guesses and gaps
- Most outer stands have fewer rows than the height list, because a row that can be walked needs a metre.
- Kerb colours, most sponsor boards, lamps, interiors, tunnels' insides, 58 building heights and all but 11 of the cherry trees are chosen, not sourced.
- Boards on slanting walls break up from the driver's eye. The road climbs in whole blocks (266 half-metre steps a lap). The pit entry has two.
- Not built: temporary stands A1 and D, the park's pool, the railway. Not yet seen from Bedrock.

## Who and what
Directed by Nathan Verrill, coordinated by Claude. Builders: adamsapple (track), keralis (pits, stands), rage (landmarks, tunnels), erbkamm (buildings, roads), scar with cortez's garden skill (land, trees). Reviewed by circuit-inspector and f1.
Data: © OpenStreetMap contributors (ODbL); Geospatial Information Authority of Japan (heights, photographs); Esri imagery; Meta canopy heights; GlobalBuildingAtlas; noribento's suzuka-3d facility tables; Wikimedia Commons photographs (`data/heights/suzuka/photos/credits.json`); FIA circuit map.
