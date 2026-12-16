"""Rwanda: the houses already on the land, read from the aerial photos (a guide only).

    python3 -m builds.rwanda.buildings.houses      (from app/; writes houses.json)

A roof is a compact patch of grey metal or red tile; each patch becomes a house
footprint (its cells, closed), kept only if it is the size and fullness of a
house. Run once; plan.py reads houses.json.
"""
import json
import math

from . import site as S

OUT = S.HERE / "houses.json"


def roofish(c):
    if c is None:
        return 0
    r, g, b = c
    mx, mn = max(c), min(c)
    lum = 0.3 * r + 0.59 * g + 0.11 * b
    sat = (mx - mn) / (mx + 1)
    if sat < 0.2 and 95 < lum < 250 and mx - mn < 40:
        return 1  # grey metal
    if r > 120 and g < 0.5 * r and b < 0.5 * r and lum < 150:
        return 2  # red tile
    return 0


def main():
    x0, z0, x1, z1 = S.BOX
    cls = {}
    for z in range(z0, z1 + 1):
        for x in range(x0, x1 + 1):
            k = roofish(S.photo_rgb(x, z))
            if k:
                cls[x, z] = k
    seen = set()
    houses = []
    for start in list(cls):
        if start in seen:
            continue
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            c = stack.pop()
            comp.append(c)
            for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + d[0], c[1] + d[1])
                if n in cls and n not in seen and cls[n] == cls[start]:
                    seen.add(n)
                    stack.append(n)
        if not 14 <= len(comp) <= 400:
            continue
        xs, zs = [c[0] for c in comp], [c[1] for c in comp]
        w, d = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
        if min(w, d) < 4 or max(w, d) > 30:
            continue
        cells = set(comp)
        # close small holes and bites
        for _ in range(2):
            add = {(x, z) for x in range(min(xs) - 1, max(xs) + 2) for z in range(min(zs) - 1, max(zs) + 2)
                   if (x, z) not in cells and sum((x + a, z + b) in cells for a in (-1, 0, 1) for b in (-1, 0, 1)) >= 5}
            cells |= add
        # drop ragged edge cells (fewer than 3 side neighbours)
        cells = {c for c in cells if sum((c[0] + a, c[1] + b) in cells for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1))) >= 2}
        fill = len(cells) / (w * d)
        # rotated rectangles fill about half their axis box; ragged soil fills less
        if fill < 0.45:
            continue
        houses.append({"kind": "red" if cls[start] == 2 else "grey", "cells": sorted(cells),
                       "centre": [round(sum(xs) / len(xs)), round(sum(zs) / len(zs))]})
    OUT.write_text(json.dumps(houses))
    print(len(houses), "houses")


if __name__ == "__main__":
    main()
