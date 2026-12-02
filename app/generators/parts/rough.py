"""A whole build from parts with default settings, to put its shape in the
world at once while the real design is worked out, and to show how the parts
fit together. A builder copies the function and refines it.

    python3 -m generators.parts.rough pond app/out/<site>.json > app/out/<name>_rough.txt
    python3 -m generators.parts.rough pond app/out/<site>.json --full > app/out/<name>.txt

Rough: graded banks, water over a plain painted floor, willows as trunk and
dome. Full: everything the parts do, with their defaults (a Monet-like pond).
"""

import argparse
import json
import sys

from .bridges import arched_bridge
from .canvas import Canvas
from .planting import flower_clumps, ground_cover, lily_pads, reeds, shrubs
from .terrain import grade, paint_ground, shores
from .trees import willow
from .water import (
    blobs,
    depth_by_distance,
    fill_water,
    gravel_sweep,
    painted_floor,
    pond_shapes,
)


def pond(site: dict, full: bool = False, level: int | None = None) -> tuple[Canvas, list[str]]:
    """A pond sized to the surveyed box: returns the canvas and the gravel sweep."""
    cv = Canvas(site)
    mask = blobs(cv.cols, pond_shapes(cv)) & cv.cols
    if level is None:  # the median ground under the water
        level = sorted(cv.ground[c] for c in mask)[len(mask) // 2]
    land, shore_land, _, dl, dw = shores(mask, cv.cols)
    H = grade(cv, land, dl, level)
    paint_ground(cv, land, H, dl, 1)
    depth = depth_by_distance(dw)
    plain = ["light_blue_concrete"]  # one colour merges into few commands
    painted_floor(cv, mask, level, depth, 1, **({} if full else {"base": plain, "deep": plain}))
    fill_water(cv, mask, level, depth, 2, weed=(lambda c: c[1] < cv.D * .3) if full else None)
    # the bridge crosses the narrowest row of the far half
    far = [f for f in range(cv.D // 2, cv.D - 4) if any((r, f) in mask for r in range(-cv.half, cv.half))]
    width = {f: sum((r, f) in mask for r in range(-cv.half, cv.half)) for f in far}
    bf = min(width, key=lambda f: (width[f] if width[f] >= 6 else 999, -f)) if width else None
    covered = set()
    if bf is not None:
        span = sorted(r for r, f in mask if f == bf)
        covered = arched_bridge(cv, 3, span[0] - 3, span[-1] + 3, bf, level, ground=H)
    # willows on the banks, leaning to the middle of the water
    mid = (0, sum(f for _, f in mask) / len(mask))
    spots = [c for c in sorted(land, key=lambda c: (c[0] * 7919 + c[1] * 104729) % 1009)
             if 2.5 <= dl[c] <= 6 and c not in covered and cv.edge(c) > 7]
    trees = []
    for c in spots:
        if all(abs(c[0] - t[0]) + abs(c[1] - t[1]) > 16 for t in trees):
            trees.append(c)
        if len(trees) == (7 if full else 5):
            break

    def floor(c):
        return level if c in mask else H.get(c, cv.ground.get(c, level))
    wood = set()
    for i, (r, f) in enumerate(trees):
        wood |= willow(cv, 3, r, f, H[(r, f)], trunk=6 + i % 3, radius=5 + i % 2, toward=mid,
                       floor=floor, seed=100 + i, rough=not full)
    if full:
        taken = covered | {(x, z) for x, _, z in wood}
        lily_pads(cv, 4, mask, level, dw, avoid=lambda c: c in covered)
        reeds(cv, 4, shore_land, H, level, taken=taken)
        flower_clumps(cv, 4, [c for c in land if dl[c] <= 4], H, taken=taken)
        shrubs(cv, 4, [c for c in land if 3 <= dl[c] <= 9], H, taken=taken)
        ground_cover(cv, 4, [c for c in land if cv.edge(c) > 0], H, dl=dl, taken=taken)
    return cv, gravel_sweep(cv, mask, level)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", choices=["pond"])
    p.add_argument("site")
    p.add_argument("--full", action="store_true", help="every part, not just the shape")
    p.add_argument("--level", type=int, help="water level (default: median ground under it)")
    a = p.parse_args()
    with open(a.site) as fh:
        site = json.load(fh)
    cv, sweep = pond(site, a.full, a.level)
    leaks = cv.leaks()
    if leaks:
        sys.exit(f"{len(leaks)} water cells are not held in, e.g. {leaks[0]}")
    print("\n".join(cv.commands() + sweep))


if __name__ == "__main__":
    main()
