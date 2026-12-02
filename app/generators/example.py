"""Example generator: a dry-stone wall across the view that follows the ground.

Builds: a wall one block thick, two to three blocks high, 4 blocks into
the surveyed area, with a gap in the middle to walk through.
Keeps clear of: water, and anything above the wall.
Needs: a survey (python3 -m bridge survey --name example).

    python3 -m generators.example app/out/example.json > app/out/example.txt
    python3 -m bridge run app/out/example.txt

Copy this file to start a new build. Keep the shape: read the site,
fill a {(x, y, z): block} dict in world coordinates, print commands.
"""

import json
import math
import random
import sys

from bridge.geometry import cell_commands, local_to_world

SEED = 7
FORWARD = 4  # blocks into the surveyed area
GAP = 1  # half-width of the opening
PALETTE = ["cobblestone", "mossy_cobblestone", "stone", "andesite"]  # dark to light


def build(site: dict) -> dict:
    rng = random.Random(SEED)
    origin, forward, half = site["origin"], tuple(site["forward"]), site["half"]
    cells = {}
    for i in range(site["width"]):
        right = i - half
        if abs(right) <= GAP or site["water"][FORWARD][i]:
            continue
        ground = site["ground"][FORWARD][i] - origin[1]  # local up of the ground block
        height = 2 + (math.sin(right * 0.7) > 0.3)
        for up in range(1, height + 1):
            # Lighter stone higher up, with smooth variation along the wall.
            value = up / 3 + 0.25 * math.sin(right * 0.9) + rng.uniform(-0.1, 0.1)
            block = PALETTE[max(0, min(len(PALETTE) - 1, int(value * len(PALETTE))))]
            cells[local_to_world(origin, forward, right, ground + up, FORWARD)] = block
    return cells


if __name__ == "__main__":
    with open(sys.argv[1]) as fh:
        print("\n".join(cell_commands(build(json.load(fh)))))
