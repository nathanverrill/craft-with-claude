"""Picture of the aerial photo colours by world block over a box (a guide only, never published).
python3 builds/interlagos/track/photoview.py X1 Z1 X2 Z2 out.png [scale]"""
import subprocess, sys
import photo
x1, z1, x2, z2 = map(int, sys.argv[1:5])
step = int(sys.argv[6]) if len(sys.argv) > 6 else 1
buf = bytearray()
W = len(range(x1, x2 + 1, step)); H = len(range(z1, z2 + 1, step))
for z in range(z1, z2 + 1, step):
    for x in range(x1, x2 + 1, step):
        c = photo.rgb(x, z)
        buf += bytes(int(v) for v in c) if c else b"\0\0\0"
out = sys.argv[5]
open(out + ".ppm", "wb").write(f"P6 {W} {H} 255\n".encode() + buf)
subprocess.run(["sips", "-s", "format", "png", out + ".ppm", "--out", out], capture_output=True)
