"""Water the laser scan calls ground: moored boats in a harbour.

A bare-earth model is made by classifying the scan's points, and where boats lie tightly moored the
classifier keeps their decks as ground. Inside each OpenStreetMap marina, the sea is flooded out
from the cells the scan has at sea level, held back by the coastline, piers (widened to a pontoon's
width), breakwaters, buildings and roads. A flooded cell whose ground stands over the water is such a
false island; above FALSE_MAX_M it is real land the flood leaked onto, and is left as land.

    false_land(frame, osm) -> bytearray, 1 for each false-land cell (cached in out/circuit/<slug>/)
"""
from __future__ import annotations

import math
from collections import deque

from generators.circuit.common import GEO, Frame, Raster, out_dir
from generators.circuit.rasterize import features, fill, ring_xz, rings_of

SEA_AT_M = 0.3
FALSE_MAX_M = 3.0
PIER_HALF_M = 1.0      # a pontoon mapped as a line is about 2 m wide
LINE_HALF_M = 0.5      # coastline, roads


def thick_line(pts, half_blocks: float) -> set:
    """Cells within half_blocks of a polyline in block coordinates."""
    out = set()
    hb = int(math.ceil(half_blocks))
    for (x1, z1), (x2, z2) in zip(pts, pts[1:]):
        k = int(max(abs(x2 - x1), abs(z2 - z1)) * 2) + 1
        for i in range(k + 1):
            x, z = x1 + (x2 - x1) * i / k, z1 + (z2 - z1) * i / k
            for dx in range(-hb, hb + 1):
                for dz in range(-hb, hb + 1):
                    if dx * dx + dz * dz <= half_blocks * half_blocks + 0.5:
                        out.add((int(x) + dx, int(z) + dz))
    return out


def flood(inside, wall, G, cols: int) -> bytearray:
    """From every cell inside, not a wall, with ground at or under sea level, flood through inside cells
    that are not walls. Returns the flooded cells."""
    n = len(G)
    sea = bytearray(n)
    q = deque()
    for j in range(n):
        if inside[j] and not wall[j] and G[j] == G[j] and G[j] <= SEA_AT_M:
            sea[j] = 1
            q.append(j)
    while q:
        j = q.popleft()
        c = j % cols
        for d in ((-1 if c else 0), (1 if c < cols - 1 else 0), -cols, cols):
            k = j + d
            if d and 0 <= k < n and inside[k] and not sea[k] and not wall[k]:
                sea[k] = 1
                q.append(k)
    return sea


def false_land(f: Frame, osm: str) -> bytearray:
    path = out_dir(f.slug) / "false_land.u8"
    n = f.cols * f.rows
    if path.exists() and path.stat().st_size == n:
        return bytearray(path.read_bytes())
    G = Raster.load(f, "ground").v
    cols, rows = f.cols, f.rows
    inside, wall = bytearray(n), bytearray(n)

    def put(arr, cells):
        for x, z in cells:
            c, r = x - f.x0, z - f.z0
            if 0 <= c < cols and 0 <= r < rows:
                arr[r * cols + c] = 1

    feats = features(GEO / osm)
    for ft in feats:
        if ft.get("tags", {}).get("leisure") == "marina" and rings_of(ft):
            put(inside, fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box))
    for ft in feats:
        t = ft.get("tags", {})
        pier = t.get("man_made") in ("pier", "breakwater", "quay")
        if not (pier or t.get("natural") == "coastline" or "building" in t or (t.get("highway") and ft["kind"] == "way")):
            continue
        closed = ft["kind"] != "way" or (ft.get("points") and ft["points"][0] == ft["points"][-1])
        if closed and rings_of(ft) and (pier or "building" in t):
            put(wall, fill([ring_xz(f, r) for r in rings_of(ft)], clip=f.box))
        if ft["kind"] == "way" and ft.get("points"):
            put(wall, thick_line(ring_xz(f, ft["points"]), f.blocks(PIER_HALF_M if pier else LINE_HALF_M)))
    sea = flood(inside, wall, G, cols)
    out = bytearray(n)
    for j in range(n):
        if sea[j] and G[j] == G[j] and SEA_AT_M < G[j] < FALSE_MAX_M:
            out[j] = 1
    path.write_bytes(bytes(out))
    return out
