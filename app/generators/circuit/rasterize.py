"""Map features onto a circuit's blocks: polygons filled by scanline, lines widened to a band.
Shared by the ground, building and check stages, at any scale."""
from __future__ import annotations

import json
import math
from pathlib import Path

from generators.circuit.common import Frame


def ring_xz(f: Frame, pts) -> list[tuple[float, float]]:
    return [f.xz(lat, lon) for lat, lon in pts]


def fill(rings_xz: list[list[tuple[float, float]]], clip=None) -> set[tuple[int, int]]:
    """Cells whose centres are inside the rings (even-odd: holes come out by themselves)."""
    out: set[tuple[int, int]] = set()
    pts = [p for r in rings_xz for p in r]
    if not pts:
        return out
    z1 = math.floor(min(p[1] for p in pts))
    z2 = math.ceil(max(p[1] for p in pts))
    if clip:
        z1, z2 = max(z1, clip[1]), min(z2, clip[3])
    edges = []
    for r in rings_xz:
        for (xa, za), (xb, zb) in zip(r, r[1:] + r[:1]):
            if za != zb:
                edges.append((xa, za, xb, zb))
    for z in range(z1, z2 + 1):
        zc = z + 0.5
        xs = sorted(xa + (zc - za) * (xb - xa) / (zb - za) for xa, za, xb, zb in edges if (za > zc) != (zb > zc))
        for a, b in zip(xs[::2], xs[1::2]):
            lo, hi = math.ceil(a - 0.5), math.floor(b - 0.5)
            if clip:
                lo, hi = max(lo, clip[0]), min(hi, clip[2])
            for x in range(lo, hi + 1):
                out.add((x, z))
    return out


def band(line_xz: list[tuple[float, float]], half: float) -> set[tuple[int, int]]:
    """Cells within `half` blocks of a polyline."""
    out: set[tuple[int, int]] = set()
    for (xa, za), (xb, zb) in zip(line_xz, line_xz[1:]):
        x1, x2 = math.floor(min(xa, xb) - half), math.ceil(max(xa, xb) + half)
        z1, z2 = math.floor(min(za, zb) - half), math.ceil(max(za, zb) + half)
        dx, dz = xb - xa, zb - za
        L2 = dx * dx + dz * dz or 1e-9
        for x in range(x1, x2 + 1):
            for z in range(z1, z2 + 1):
                px, pz = x + 0.5 - xa, z + 0.5 - za
                u = max(0.0, min(1.0, (px * dx + pz * dz) / L2))
                if (px - u * dx) ** 2 + (pz - u * dz) ** 2 <= half * half:
                    out.add((x, z))
    return out


def features(path: Path) -> list[dict]:
    return json.loads(Path(path).read_text())["features"]


def rings_of(feat: dict) -> list[list]:
    if feat["kind"] == "way":
        pts = feat["points"]
        return [pts] if len(pts) > 2 and pts[0] == pts[-1] else []
    if feat["kind"] == "relation":
        return feat.get("rings", [])
    return []
