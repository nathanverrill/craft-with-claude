"""Free quay cells on the paddock from a cube survey (keralis): top solid block, the air above it,
outside rage's corridor, the map's footprints and the set pieces already built."""
import json

from . import landmarks as L
from . import plan as P

X0, Z1, Y0 = 1595, 11850, 58


def read(path="out/kmon_paddock_survey.grid.json"):
    g = json.load(open(P.APP / path))
    pal = g["palette"]
    w, h, d = g["size"]
    top, col = {}, {}
    for u, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch == " ":
                    continue
                b = pal[ch]
                x, z, y = X0 + i, Z1 - f, Y0 + u
                if b != "air":
                    col.setdefault((x, z), []).append((y, b))
    for c, ys in col.items():
        y, b = max(ys)
        top[c] = (y, b)
    return top


_FREE = []


def free():
    if _FREE:
        return _FREE[0]
    top = read()
    keep = L.tight_keepout()
    taken = set()
    for b in P.load():
        taken |= b.cells
    for name, box, facing in L.STANDS:  # the set pieces already standing (not the pits: they are re-made)
        taken |= L.stand_cells(box)
    taken |= P._cells(P.BY_ID[("way", L.SPORTS)])
    ok = ("smooth_stone", "stone", "polished_andesite", "gray_concrete", "grass_block", "moss_block", "dirt",
          "coarse_dirt", "gravel", "andesite", "stone_bricks")
    _FREE.append(({c for c, (y, b) in top.items() if 64 <= y <= 72 and b in ok
                   and c not in keep and c not in taken}, top))
    return _FREE[0]
