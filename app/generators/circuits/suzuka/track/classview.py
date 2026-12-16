"""Classification picture of a box, 3 px a block: python3 classview.py x1 z1 x2 z2 out.png"""
import sys
import photo
from bridge.survey import png
C = {"red": (220, 30, 30), "yellow": (240, 220, 0), "paint_green": (0, 160, 140), "white": (255, 255, 255),
     "asphalt": (90, 90, 95), "dark": (30, 30, 30), "gravel": (220, 200, 150), "gravel_light": (230, 210, 160), "grass": (100, 190, 60),
     "tree": (20, 80, 20), "other": (255, 0, 255), None: (0, 0, 0)}
x1, z1, x2, z2 = map(int, sys.argv[1:5])
rows = []
for z in range(z1, z2):
    row = []
    for x in range(x1, x2):
        row += [C[photo.classify(photo.rgb(x, z))]] * 3
    rows += [row] * 3
open(sys.argv[5], "wb").write(png(rows))
