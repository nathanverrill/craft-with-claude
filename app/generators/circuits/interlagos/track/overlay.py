"""Photo colours with the map's lap line (magenta) and pit lane (cyan) over a box: X1 Z1 X2 Z2 out.png"""
import subprocess, sys, math
import photo, line
x1, z1, x2, z2 = map(int, sys.argv[1:5])
L = line.lap()
P = line.Line(line.chain([33779109]), closed=False)
mark = {}
for (x, z) in L.pts:
    mark[(math.floor(x), math.floor(z))] = (255, 0, 255)
for (x, z) in P.pts:
    mark[(math.floor(x), math.floor(z))] = (0, 255, 255)
buf = bytearray()
for z in range(z1, z2 + 1):
    for x in range(x1, x2 + 1):
        c = mark.get((x, z)) or photo.rgb(x, z)
        buf += bytes(int(v) for v in c) if c else b"\0\0\0"
out = sys.argv[5]
open(out + ".ppm", "wb").write(f"P6 {x2-x1+1} {z2-z1+1} 255\n".encode() + buf)
subprocess.run(["sips", "-s", "format", "png", out + ".ppm", "--out", out], capture_output=True)
