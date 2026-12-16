"""A picture of a tile grid from one side or from above, for checking by eye (zonex review).

    python3 -m builds.silverstone.buildings.look GRID OUT.png [west|east|north|south|top] [scale]
"""
import json
import sys

from bridge.image import BLOCK_COLOURS
from bridge.survey import png

GUESS = {"glass": (200, 220, 230), "gray_stained_glass": (70, 75, 80), "black_stained_glass": (30, 30, 35),
         "light_gray_stained_glass": (150, 155, 160), "green_concrete": (73, 91, 36), "smooth_quartz": (236, 230, 223),
         "polished_deepslate": (72, 72, 73), "glass_pane": (200, 220, 230), "sea_lantern": (220, 235, 230), "smooth_stone": (160, 160, 160),
         "polished_andesite": (132, 135, 134), "polished_deepslate_slab": (72, 72, 73), "cauldron": (60, 60, 60),
         "iron_trapdoor": (200, 200, 200), "stone_brick_wall": (120, 120, 120), "lantern": (230, 180, 90)}


def colour(blk):
    n = blk.split("[")[0]
    if n in GUESS:
        return GUESS[n]
    for cand in (n, n.replace("_stairs", "").replace("_slab", ""), n.replace("_stairs", "s").replace("_slab", "s"),
                 n.replace("polished_", "")):
        if cand in BLOCK_COLOURS:
            return BLOCK_COLOURS[cand]
    return (255, 0, 255)


def main():
    g = json.loads(open(sys.argv[1]).read())
    side = sys.argv[3] if len(sys.argv) > 3 else "west"
    k = int(sys.argv[4]) if len(sys.argv) > 4 else 2
    w, h, d = g["size"]
    pal = g["palette"]
    cells = {}
    for u, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch != " " and pal[ch] != "air":
                    cells[i, u, f] = pal[ch]
    sky = (200, 225, 245)
    rows = []
    if side == "top":
        for f in range(d - 1, -1, -1):
            row = []
            for i in range(w):
                ys = [u for u in range(h - 1, -1, -1) if (i, u, f) in cells]
                row.append(colour(cells[i, ys[0], f]) if ys else sky)
            rows.append(row)
    else:
        for u in range(h - 1, -1, -1):
            row = []
            if side in ("west", "east"):
                rng = range(d - 1, -1, -1) if side == "west" else range(d)
                for f in rng:
                    seq = range(w) if side == "west" else range(w - 1, -1, -1)
                    hit = next((cells[i, u, f] for i in seq if (i, u, f) in cells), None)
                    row.append(colour(hit) if hit else sky)
            else:
                rng = range(w) if side == "south" else range(w - 1, -1, -1)
                for i in rng:
                    seq = range(d) if side == "south" else range(d - 1, -1, -1)
                    hit = next((cells[i, u, f] for f in seq if (i, u, f) in cells), None)
                    row.append(colour(hit) if hit else sky)
            rows.append(row)
    open(sys.argv[2], "wb").write(png(rows, k))


if __name__ == "__main__":
    main()
