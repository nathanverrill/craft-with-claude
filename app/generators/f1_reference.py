"""F1's own line for each circuit, saved as a reference to overlay on the builds.

F1 timing positions put every car on one fixed line per circuit (cars only move along it),
so a few cars' laps give that line. This takes the median of the fitted cars' fastest laps
(the sessions in the circuit's f1_frame, cached by openf1.py), turns it into world blocks
through the f1_frame, and writes, in gitignored app/out/openf1/reference/:

  <slug>.line.csv      s_m, x, z, y in world blocks, every metre round the lap from the line
  <slug>.overlay.png   transparent, 1 pixel = 1 block, F1's line only, for overlaying
  <slug>.preview.png   the same with our built centre line in red under F1's in blue
  <slug>.json          where the images sit in the world (top-left block, blocks per pixel),
                       and the line's source

Run from the repo root: PYTHONPATH=app python3 app/generators/f1_reference.py [slug ...]
Position data: OpenF1 (openf1.org), CC BY-NC-SA 4.0; non-commercial, kept out of the public repo.
"""
from __future__ import annotations

import json
import math
import statistics
import struct
import sys
import zlib
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge.f1frame import F1Frame  # noqa: E402
from openf1_align import CIRCUITS, centre_line, load_traces, resample  # noqa: E402

OUT = APP / "out" / "openf1" / "reference"
MARGIN = 20
LEN_TOL = 0.04     # a lap more than 4% off our lap length has gaps in the feed
BLUE = (30, 110, 255, 255)
RED = (220, 40, 40, 255)


def png(path: Path, w: int, h: int, px: bytearray) -> None:
    raw = b"".join(b"\x00" + bytes(px[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def draw(px, w, h, x0, z0, pts, colour, r):
    for i in range(len(pts)):
        a, b = pts[i - 1], pts[i]
        n = max(1, int(abs(b - a) * 2))
        for k in range(n + 1):
            p = a + (b - a) * k / n
            cx, cz = p.real - x0, p.imag - z0
            for dx in range(-r, r + 1):
                for dz in range(-r, r + 1):
                    if dx * dx + dz * dz <= r * r + 0.5:
                        X, Z = int(cx) + dx, int(cz) + dz
                        if 0 <= X < w and 0 <= Z < h:
                            px[(Z * w + X) * 4:(Z * w + X) * 4 + 4] = bytes(colour)


def f1_line(slug):
    f = json.loads((CIRCUITS / slug / "frame.json").read_text())
    ff = F1Frame.from_dict(f["f1_frame"])
    sessions = f["f1_frame"]["fitted_from_sessions"]
    laps = []
    for _, _, rows in load_traces(sessions):
        w = [complex(*ff.to_world(r["x"], r["y"])[::2]) for r in rows]
        h = [ff.to_world(r["x"], r["y"], r["z"])[1] for r in rows]
        laps.append((w, h))
    ours = centre_line(slug)
    ref = sum(abs(ours[i + 1] - ours[i]) for i in range(len(ours) - 1))
    lap_len = lambda w: sum(abs(w[i + 1] - w[i]) for i in range(len(w) - 1))
    laps = [(w, h) for w, h in laps if abs(lap_len(w) / ref - 1) < LEN_TOL]   # drop laps with feed gaps
    if not laps:
        raise SystemExit(f"{slug}: no whole cached laps")
    length = statistics.median(lap_len(w) for w, _ in laps)
    n = int(length)
    start = laps[0][0][0]
    lines, heights = [], []
    for w, h in laps:
        k = min(range(len(w)), key=lambda i: abs(w[i] - start))     # every lap from the same point
        w, h = w[k:] + w[:k], h[k:] + h[:k]
        lines.append(resample(w, n))
        hz = resample([complex(i, v) for i, v in enumerate(h)], n)
        heights.append([q.imag for q in hz])
    line = [complex(statistics.median(l[i].real for l in lines), statistics.median(l[i].imag for l in lines))
            for i in range(n)]
    ys = [statistics.median(hh[i] for hh in heights) for i in range(n)]
    return line, ys, sessions, len(laps)


def main(slugs):
    OUT.mkdir(parents=True, exist_ok=True)
    done = []
    for slug in slugs:
        line, ys, sessions, cars = f1_line(slug)
        ours = centre_line(slug)
        xs = [p.real for p in line + ours]
        zs = [p.imag for p in line + ours]
        x0, z0 = math.floor(min(xs)) - MARGIN, math.floor(min(zs)) - MARGIN
        w, h = math.ceil(max(xs)) + MARGIN - x0, math.ceil(max(zs)) + MARGIN - z0
        with open(OUT / f"{slug}.line.csv", "w") as fh:
            fh.write("s_m,x,z,y\n")
            for i, (p, y) in enumerate(zip(line, ys)):
                fh.write(f"{i},{p.real:.2f},{p.imag:.2f},{y:.2f}\n")
        px = bytearray(w * h * 4)
        draw(px, w, h, x0, z0, line, BLUE, 1)
        png(OUT / f"{slug}.overlay.png", w, h, px)
        pv = bytearray(b"\xff\xff\xff\xff" * (w * h))
        draw(pv, w, h, x0, z0, ours, RED, 2)
        draw(pv, w, h, x0, z0, line, BLUE, 1)
        png(OUT / f"{slug}.preview.png", w, h, pv)
        (OUT / f"{slug}.json").write_text(json.dumps({
            "top_left_block": [x0, z0], "blocks_per_pixel": 1, "size_px": [w, h],
            "lap_m": len(line), "cars": cars, "sessions": sessions,
            "note": "F1's single position line (every car sits on it); world blocks: +x east, +z south",
            "source": "OpenF1 (openf1.org), CC BY-NC-SA 4.0, through the circuit's f1_frame"}, indent=1))
        done.append(f"{slug} {len(line)} m")
    print(f"{len(done)} reference lines in {OUT.relative_to(APP.parent)}: " + ", ".join(done))


if __name__ == "__main__":
    args = sys.argv[1:] or sorted(p.parent.name for p in CIRCUITS.glob("*/frame.json")
                                  if "f1_frame" in json.loads(p.read_text()))
    main(args)
