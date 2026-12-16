"""Top-down picture of the plan over a box: python3 builds/interlagos/track/view.py X1 Z1 X2 Z2 out.png"""
import subprocess, sys
import plan as PL
p = PL.load()
x1, z1, x2, z2 = map(int, sys.argv[1:5])
C = {"gray_concrete": (70, 72, 78), "white_concrete": (240, 240, 240), "black_concrete": (25, 25, 30),
     "red_concrete": (190, 30, 30), "grass_block": (110, 150, 60), "gravel": (200, 185, 150),
     "oxidized_copper": (90, 170, 130), "dark_prismarine": (51, 91, 75), "waxed_weathered_copper": (108, 153, 110),
     "polished_blackstone": (40, 36, 44), "polished_deepslate": (95, 95, 97), "red_terracotta": (143, 61, 46),
     "white_terracotta": (209, 178, 161), "gray_terracotta": (57, 42, 35), "light_gray_concrete": (125, 125, 115), "yellow_concrete": (240, 200, 20), "smooth_stone": (160, 160, 160)}
top = {}
for (x, z), (y, kind) in p.surf.items():
    if x1 <= x <= x2 and z1 <= z <= z2:
        b = p.paint.get((x, z)) or ("black_concrete" if kind == PL.DITHER else PL.SURF.get(kind, "grass_block"))
        top[(x, z)] = C.get(b, (255, 0, 255))
for (x, y, z), b in p.above.items():
    if x1 <= x <= x2 and z1 <= z <= z2:
        top[(x, z)] = {"iron_bars": (0, 0, 160), "andesite_wall": (0, 0, 160), "light_gray_concrete": (255, 140, 0),
                       "black_wool": (255, 140, 0)}.get(b.split("[")[0], (200, 0, 200))
for (x, y, z), b in getattr(p, "carve", {}).items():
    if x1 <= x <= x2 and z1 <= z <= z2 and b == "air":
        top[(x, z)] = (0, 255, 255)
for (x, z) in p.keep_clear:
    if x1 <= x <= x2 and z1 <= z <= z2 and (x, z) not in top:
        top[(x, z)] = (120, 60, 20)
W, H = x2 - x1 + 1, z2 - z1 + 1
buf = bytearray()
for z in range(z1, z2 + 1):
    for x in range(x1, x2 + 1):
        buf += bytes(top.get((x, z), (0, 0, 0)))
out = sys.argv[5]
open(out + ".ppm", "wb").write(f"P6 {W} {H} 255\n".encode() + buf)
subprocess.run(["sips", "-s", "format", "png", out + ".ppm", "--out", out], capture_output=True)
print("carve", len(p.carve), "tiles")
