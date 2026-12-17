"""Shared pieces for building a circuit at any scale: its frame, its height rasters and the
region-by-region writer.

A circuit lives in `app/generators/circuits/<slug>/` (frame.json, track.json, configs) and writes its
working files to `app/out/circuit/<slug>/`. Every stage script takes the slug.

The frame lines the world's blocks up with the laser-scan raster one to one: block (x, z) is the
raster's column x - x0 and row z - z0 (row 0 is the north edge), and `scale` metres a block both ways.
Heights: y = sea_y + round(metres / vscale).
"""
from __future__ import annotations

import json
import math
import os
import time
from array import array
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
CIRCUITS = APP / "generators" / "circuits"
OUT_ROOT = APP / "out" / "circuit"
GEO = APP / "out" / "geo"
M_PER_DEG = 111_320.0
TOP_Y, BOTTOM_Y = 319, -64


def circuit_dir(slug: str) -> Path:
    return CIRCUITS / slug


def out_dir(slug: str) -> Path:
    d = OUT_ROOT / slug
    d.mkdir(parents=True, exist_ok=True)
    return d


def say(line: str, slug: str | None = None, detail: dict | None = None, name: str | None = None) -> None:
    """One line printed; the detail, if any, to a file beside it."""
    if detail is not None and slug and name:
        p = out_dir(slug) / f"{name}.json"
        p.write_text(json.dumps(detail, indent=1))
        line += f" (detail: {p.relative_to(APP)})"
    print(line)


class Frame:
    """Blocks, metres and latitude/longitude for one circuit. Loaded from frame.json."""

    def __init__(self, d: dict):
        self.d = d
        self.slug = d["slug"]
        self.scale = d["scale"]            # metres a block, across
        self.vscale = d.get("vscale", self.scale)
        self.x0, self.z0 = d["x0"], d["z0"]  # the area's north-west block
        self.cols, self.rows = d["cols"], d["rows"]
        self.s, self.w, self.n, self.e = d["bbox"]
        self.sea_y = d["sea_y"]

    @classmethod
    def load(cls, slug: str) -> "Frame":
        return cls(json.loads((circuit_dir(slug) / "frame.json").read_text()))

    # blocks <-> lat/lon (block centres)
    def latlon(self, x: float, z: float) -> tuple[float, float]:
        return (self.n - (z - self.z0 + 0.5) / self.rows * (self.n - self.s),
                self.w + (x - self.x0 + 0.5) / self.cols * (self.e - self.w))

    def xz(self, lat: float, lon: float) -> tuple[float, float]:
        """Continuous block coordinates (a block's centre is at .5)."""
        return (self.x0 + (lon - self.w) / (self.e - self.w) * self.cols,
                self.z0 + (self.n - lat) / (self.n - self.s) * self.rows)

    def y(self, metres: float) -> int:
        return max(BOTTOM_Y + 1, min(TOP_Y, self.sea_y + round(metres / self.vscale)))

    def metres(self, y: float) -> float:
        return (y - self.sea_y) * self.vscale

    def blocks(self, metres: float) -> float:
        return metres / self.scale

    @property
    def box(self) -> tuple[int, int, int, int]:
        """x1, z1, x2, z2 inclusive."""
        return self.x0, self.z0, self.x0 + self.cols - 1, self.z0 + self.rows - 1


class Raster:
    """A height raster on the frame's blocks: one float a block, None-free (NaN for no data)."""

    def __init__(self, frame: Frame, values: array):
        self.f, self.v = frame, values
        assert len(values) == frame.cols * frame.rows

    @classmethod
    def load(cls, frame: Frame, kind: str) -> "Raster":
        v = array("f")
        with open(out_dir(frame.slug) / f"{kind}.f32", "rb") as fh:
            v.frombytes(fh.read())
        return cls(frame, v)

    def save(self, kind: str) -> None:
        with open(out_dir(self.f.slug) / f"{kind}.f32", "wb") as fh:
            self.v.tofile(fh)

    def at(self, x: int, z: int) -> float:
        c, r = x - self.f.x0, z - self.f.z0
        if 0 <= c < self.f.cols and 0 <= r < self.f.rows:
            return self.v[r * self.f.cols + c]
        return math.nan

    def bilinear(self, x: float, z: float) -> float:
        """At continuous block coordinates (centres at .5)."""
        cx, cz = x - 0.5, z - 0.5
        x1, z1 = math.floor(cx), math.floor(cz)
        u, t = cx - x1, cz - z1
        a, b = self.at(x1, z1), self.at(x1 + 1, z1)
        c, d = self.at(x1, z1 + 1), self.at(x1 + 1, z1 + 1)
        vals = [(a, (1 - u) * (1 - t)), (b, u * (1 - t)), (c, (1 - u) * t), (d, u * t)]
        good = [(v, w) for v, w in vals if not math.isnan(v)]
        if not good:
            return math.nan
        return sum(v * w for v, w in good) / (sum(w for _, w in good) or 1)


def regions(box, size: int = 256) -> list[tuple[int, int, int, int]]:
    """Boxes of `size` blocks (a power of two dividing the 512 of a region file, inclusive) covering an
    x1, z1, x2, z2 box, clipped to it, region file by region file."""
    x1, z1, x2, z2 = box
    sh = size.bit_length() - 1
    out = []
    for rx in range(x1 >> sh, (x2 >> sh) + 1):
        for rz in range(z1 >> sh, (z2 >> sh) + 1):
            out.append((max(x1, rx * size), max(z1, rz * size), min(x2, rx * size + size - 1), min(z2, rz * size + size - 1)))
    return sorted(out, key=lambda b: (b[0] >> 9, b[1] >> 9, b[0], b[1]))


def write_pass(slug: str, name: str, say_words: str, by: str, cells_for, box, *, skills=(), sources=(),
               server_stopped: bool = False, dry_run: bool = False) -> dict:
    """Write one pass of a circuit into the region files, region by region: `cells_for(box)` gives
    {(x, y, z): block} for an x1, z1, x2, z2 box. No undo snapshot (passes are tens of millions of
    cells: the world backup taken first is the undo). Enters one build in the list, credits `by`,
    logs the blocks with skills and sources. Returns the figures."""
    os.chdir(APP)  # the bridge works inside app/: server/, builds/, out/ and logs/ are there
    from bridge.common import load_env
    load_env()  # which world is active (LEVEL), read by the bridge itself; nothing is printed
    from bridge import anvil, ledger, stats
    from bridge.offline import region_dir, writing
    from bridge.placing import credit
    rdir = Path(os.environ.get("WORLD_REGION_DIR") or region_dir())
    if not dry_run:
        anvil.guard(rdir, server_stopped=server_stopped)
    began = time.time()
    kinds: Counter = Counter()
    total = chunks = created = 0
    lo = [10 ** 9] * 3
    hi = [-10 ** 9] * 3
    with writing():
        for rbox in regions(box):
            cells = cells_for(rbox)
            if not cells:
                continue
            total += len(cells)
            kinds.update(b.split("[")[0] for b in cells.values())
            xs =[k[0] for k in cells]; ys = [k[1] for k in cells]; zs = [k[2] for k in cells]
            lo = [min(lo[0], min(xs)), min(lo[1], min(ys)), min(lo[2], min(zs))]
            hi = [max(hi[0], max(xs)), max(hi[1], max(ys)), max(hi[2], max(zs))]
            del xs, ys, zs
            if dry_run:
                continue
            w = anvil.Writer(rdir, relight_neighbours=True)
            w.write(cells, keep_before=False)
            created += w.created
            chunks += w.save()
            del cells, w
    seconds = time.time() - began
    fig = {"name": name, "cells": total, "chunks": chunks, "created": created, "seconds": round(seconds, 1),
           "kinds": dict(kinds.most_common()), "box": [lo, hi]}
    if dry_run or not total:
        return fig
    entry = ledger.record((tuple(lo), tuple(hi)), None, name=say_words, say=say_words)
    credit(entry["id"], by, {})
    stats.log_event("blocks", label=name, transport="region", commands=0, calls=0, errors=0, error_examples=[],
                    seconds=round(seconds, 3), pace=0, cells=dict(kinds), cell_count=total, say=say_words,
                    request=say_words, entry=entry["id"], by=by, skills=list(skills), sources=list(sources),
                    circuit=slug)
    fig["entry"] = entry["id"]
    return fig


def area_mask(frame: Frame, margin_m: float) -> array:
    """1 for every block within `margin_m` of the lap's centre line, else 0 (cached): the circuit's area.
    A two-pass chamfer distance (3-4), so within about 4% of the straight-line distance."""
    path = out_dir(frame.slug) / f"area_{int(margin_m)}.u8"
    if path.exists():
        a = array("B")
        a.frombytes(path.read_bytes())
        if len(a) == frame.cols * frame.rows:
            return a
    C = json.loads((circuit_dir(frame.slug) / "track.json").read_text())["centre"]
    cols, rows = frame.cols, frame.rows
    INF = 1 << 30
    d = array("i", [INF]) * (cols * rows)
    for x, z in C:
        c, r = int(x) - frame.x0, int(z) - frame.z0
        if 0 <= c < cols and 0 <= r < rows:
            d[r * cols + c] = 0
    for r in range(rows):
        base = r * cols
        for c in range(cols):
            j = base + c
            v = d[j]
            if c and d[j - 1] + 3 < v: v = d[j - 1] + 3
            if r:
                k = j - cols
                if d[k] + 3 < v: v = d[k] + 3
                if c and d[k - 1] + 4 < v: v = d[k - 1] + 4
                if c < cols - 1 and d[k + 1] + 4 < v: v = d[k + 1] + 4
            d[j] = v
    for r in range(rows - 1, -1, -1):
        base = r * cols
        for c in range(cols - 1, -1, -1):
            j = base + c
            v = d[j]
            if c < cols - 1 and d[j + 1] + 3 < v: v = d[j + 1] + 3
            if r < rows - 1:
                k = j + cols
                if d[k] + 3 < v: v = d[k] + 3
                if c < cols - 1 and d[k + 1] + 4 < v: v = d[k + 1] + 4
                if c and d[k - 1] + 4 < v: v = d[k - 1] + 4
            d[j] = v
    lim = 3 * margin_m / frame.scale
    a = array("B", (1 if v <= lim else 0 for v in d))
    path.write_bytes(a.tobytes())
    return a
