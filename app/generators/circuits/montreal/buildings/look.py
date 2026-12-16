"""An oblique picture of a grid (from the south-east, above), to judge facades and
roofs without flying out. python3 -m builds.montreal.buildings.look grid.json out.png [px] [--from sw|se|nw|ne]"""
import json
import sys

from bridge.survey import png

COL = {
    "white_terracotta": (209, 178, 161), "pink_terracotta": (161, 78, 78), "yellow_terracotta": (186, 133, 35),
    "orange_terracotta": (161, 83, 37), "terracotta": (152, 94, 67), "granite": (149, 103, 85),
    "smooth_sandstone": (223, 214, 170), "cut_sandstone": (217, 206, 159), "sandstone": (216, 203, 155),
    "white_concrete": (207, 213, 214), "smooth_quartz": (236, 230, 223), "quartz": (236, 230, 223),
    "calcite": (223, 224, 220), "mushroom_stem": (203, 196, 185), "light_gray_concrete": (125, 125, 115),
    "polished_andesite": (132, 134, 133), "smooth_stone": (158, 158, 158), "deepslate_tile": (54, 54, 55),
    "stone_brick": (122, 121, 122), "glass": (175, 213, 219), "light_blue_stained_glass": (102, 153, 216),
    "light_gray_stained_glass": (153, 153, 153), "glowstone": (255, 220, 120), "water": (50, 90, 200),
    "copper": (90, 160, 130), "oak": (160, 130, 80), "spruce": (110, 80, 50), "birch": (200, 190, 140),
    "warped": (40, 120, 110), "jungle": (160, 115, 80), "dark_oak": (66, 43, 20), "wool": (200, 60, 60),
    "azalea": (90, 130, 50), "cauldron": (70, 70, 70), "iron": (190, 190, 190), "blue_concrete": (45, 47, 143),
    "gray_concrete": (55, 58, 62), "black": (20, 20, 20), "red": (160, 40, 40), "green": (80, 110, 40),
}


def colour(b):
    n = b.split("[")[0]
    if n in COL:
        return COL[n]
    for k, v in COL.items():
        if k in n:
            return v
    return (255, 0, 255)


def main():
    g = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    k = int(sys.argv[3]) if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else 2
    view = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "se"
    pal = g["palette"]
    w, h, d = g["size"]
    cells = []
    for u, layer in enumerate(g["layers"]):
        for f, row in enumerate(layer):
            for i, ch in enumerate(row):
                if ch != " " and pal[ch] != "air":
                    cells.append((i, u, f, pal[ch]))  # f: 0 at the near (south) edge
    sx = 1 if view in ("se", "ne") else -1
    near_s = view in ("se", "sw")
    # depth: distance from the viewer; screen: u = x*... oblique
    def proj(i, u, f):
        x = i if sx > 0 else w - 1 - i
        dz = f if near_s else d - 1 - f
        return x - dz * 0.5 + d * 0.5, (h - u) + dz * 0.5
    W, H = int(w + d * 0.5 + 2), int(h + d * 0.5 + 2)
    img = [[(235, 240, 245)] * W for _ in range(H)]
    order = sorted(cells, key=lambda c: (-(c[2] if near_s else d - 1 - c[2]), (c[0] if sx < 0 else -c[0]) * 0, c[1]))
    for i, u, f, b in order:
        px, py = proj(i, u, f)
        r, gg, bb = colour(b)
        shade = 1.0
        for X, Y, s in ((px, py, 1.0), (px, py - 0.5, 1.15)):
            xi, yi = int(X), int(Y)
            if 0 <= xi < W and 0 <= yi < H:
                img[yi][xi] = (min(255, int(r * s * shade)), min(255, int(gg * s * shade)), min(255, int(bb * s * shade)))
    open(out, "wb").write(png(img, k))


if __name__ == "__main__":
    main()
