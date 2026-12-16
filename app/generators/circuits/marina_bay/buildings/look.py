"""Elevation pictures of generated masses, before they go in (keralis's fly-out review).

    python3 -m builds.marina_bay.buildings.look OUT.png AXIS X1 Z1 X2 Z2 [scale]

AXIS: 'w' looks east from the west, 'n' looks south, 's' looks north, 'e' looks west, 't' top.
Ground assumed at y 67. Colours are rough block colours."""
import sys

from bridge.survey import png

from . import tile as T

COL = {"white": (235, 235, 235), "quartz": (240, 236, 228), "light_gray": (160, 160, 160), "gray": (80, 80, 85),
       "black": (25, 25, 30), "light_blue": (120, 170, 220), "cyan": (40, 140, 150), "blue": (50, 60, 160),
       "glass": (200, 225, 235), "sea_lantern": (190, 240, 240), "froglight": (250, 230, 170), "shroom": (240, 150, 60),
       "terracotta": (160, 90, 60), "granite": (150, 100, 80), "pink": (220, 150, 150), "yellow": (220, 190, 90),
       "lime": (140, 180, 90), "orange": (210, 120, 50), "green": (60, 110, 50), "leaves": (50, 120, 40),
       "copper": (80, 160, 130), "sandstone": (220, 210, 170), "andesite": (130, 130, 130), "iron": (110, 110, 115),
       "red": (150, 40, 40), "stone": (150, 150, 150), "calcite": (225, 225, 220), "water": (40, 70, 200),
       "log": (90, 70, 40), "concrete": (200, 200, 200), "mushroom": (210, 200, 190), "moss": (80, 120, 50)}


def colour(b):
    for k in ("sea_lantern", "froglight", "shroom", "leaves", "copper", "water", "light_blue", "light_gray", "cyan",
              "black", "lime", "pink", "yellow", "orange", "green", "red", "blue", "gray", "white", "quartz",
              "glass", "terracotta", "granite", "sandstone", "andesite", "iron", "calcite", "stone", "log",
              "mushroom", "moss", "concrete"):
        if k in b:
            return COL[k]
    return (180, 120, 180)


def main():
    out, ax = sys.argv[1], sys.argv[2]
    x1, z1, x2, z2 = map(int, sys.argv[3:7])
    k = int(sys.argv[7]) if len(sys.argv) > 7 else 1
    vox = {}
    for b in T.buildings():
        bx0, bz0, bx1, bz1 = b.bbox
        if bx1 < x1 - 90 or bx0 > x2 + 90 or bz1 < z1 - 90 or bz0 > z2 + 90:
            continue
        o = T.blocks_of(b, 67)
        if o is None:
            continue
        for (x, y, z), blk in o.blocks.items():
            if x1 <= x <= x2 and z1 <= z <= z2 and blk != "air":
                vox[x, y, z] = blk
    best = {}
    for (x, y, z), blk in vox.items():
        if ax == "t":
            u, v, d = x - x1, z - z1, -y
        elif ax == "w":
            u, v, d = z - z1, 320 - y, x
        elif ax == "e":
            u, v, d = z2 - z, 320 - y, -x
        elif ax == "n":
            u, v, d = x2 - x, 320 - y, z
        else:
            u, v, d = x - x1, 320 - y, -z
        if (u, v) not in best or d < best[u, v][0]:
            best[u, v] = (d, blk)
    W = max(u for u, _ in best) + 1
    H = max(v for _, v in best) + 1
    V0 = min(v for _, v in best)
    rows = [[(20, 20, 40)] * W for _ in range(H - V0)]
    for (u, v), (d, blk) in best.items():
        rows[v - V0][u] = colour(blk)
    open(out, "wb").write(png(rows, k))
    print(out, W, H - V0)


if __name__ == "__main__":
    main()
