"""Dress a circuit's tunnel as it is on race day: openings in the outer wall where the outside is
open (a colonnade with views out), advertising hoardings along the inner wall, and wall lights.

    PYTHONPATH=app python3 app/generators/circuit/tunnel.py <slug> plan|write [--server-stopped] [--say ...]

Reads the tunnel's walls from the strip's plan (smooth stone from the barrier to the roof), and the
world for what is outside them: at each station, walking out from the centre line at eye height, the first
smooth-stone block on each side is the wall. Everything goes into the wall's own cells, never inward,
so the road's clearance is untouched.

- Openings (outer wall, the outside of the curve): where at least OPEN_SHARE of the cells just beyond
  the wall, from 1.5 to 5.5 m over the road, are air in the world, for a run of at least RUN_M. Pillars
  of PILLAR_M every BAY_M; a 1 m parapet; a beam up to the roof.
- Hoardings (inner wall): panels PANEL_M long, from 1.5 to 3.5 m, in a cycle of plain colours with a
  lighter band, framed top and bottom in black, lit by a row of lamps over them. Generic: no brand.
- Lights: on the outer wall where there are no openings, a lamp every 6 m at 4.5 m.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import say, write_pass  # noqa: E402
from generators.circuit.strip import Track, interp  # noqa: E402

WALL = "smooth_stone"
OPEN_SHARE = 0.7
RUN_M = 10.0
BAY_M = 7.0
PILLAR_M = 1.5
PANEL_M = 6.0
PANELS = [("blue_concrete", "light_blue_concrete"), ("red_concrete", "orange_concrete"),
          ("green_concrete", "lime_concrete"), ("black_concrete", "yellow_concrete"),
          ("purple_concrete", "magenta_concrete"), ("cyan_concrete", "light_blue_concrete"),
          ("orange_concrete", "yellow_concrete"), ("gray_concrete", "light_gray_concrete")]


def world():
    here = os.getcwd()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    from bridge.region import World
    w = World(Path(region_dir()).resolve())   # absolute: the world is read after cwd changes back
    os.chdir(here)
    return w


def wall_cell(w, tr, s, side, y, limit=30):
    """The first smooth-stone column walking out from the centre on one side, at height y."""
    P, N = tr.P[int(s) % tr.n], tr.N[int(s) % tr.n]
    for k in range(2, limit):
        q = P + N * side * k
        x, z = math.floor(q.real), math.floor(q.imag)
        b = w.block(x, y, z).split("[")[0]
        if b == WALL:
            return k, x, z
        if b != "air":
            return None
    return None


def wall_cols(w, tr, s, side, y):
    """Every column of the wall's thickness at this station: where the wall runs at a slant it
    steps, so the face seen from the road is more than the first block."""
    wc = wall_cell(w, tr, s, side, y)
    if not wc:
        return []
    k = wc[0]
    P, N = tr.P[int(s) % tr.n], tr.N[int(s) % tr.n]
    out = []
    for kk in (k - 0.5, k, k + 0.5, k + 1, k + 1.5, k + 2):
        q = P + N * side * kk
        x, z = math.floor(q.real), math.floor(q.imag)
        if (x, z) not in out and w.block(x, y, z).split("[")[0] == WALL:
            out.append((x, z))
    return out


def plan(tr: Track) -> tuple[dict, dict]:
    f = tr.f
    from generators.circuit.strip import plan as strip_plan
    planned = strip_plan(tr)
    real = world()

    class Reader:   # the strip's own plan where it has a cell (so a rerun reads undressed walls), else the world
        @staticmethod
        def block(x, y, z):
            return planned.get((x, y, z)) or real.block(x, y, z)

    w = Reader()
    tunnels = tr.cfg.get("tunnels", [])
    cells: dict = {}
    fig = {"stations": 0, "open_m": 0, "panels": 0, "lights": 0}
    for tun in tunnels:
        a, b = int(tun["from"]), int(tun["to"])
        stations = [s / 4 for s in range(4 * a + 8, 4 * b - 8)]     # a quarter metre apart
        roof_h = round(tun["height"] / f.vscale)
        # which side is outside the curve
        turn = 0.0
        for s in range(a + 1, b):
            d1, d2 = tr.P[s] - tr.P[s - 1], tr.P[s + 1] - tr.P[s]
            turn += math.atan2((d2 / d1).imag, (d2 / d1).real)
        outer = 1 if turn > 0 else -1          # a right turn (clockwise, z south): outside is left (+N)
        lo, hi = round(1.5 / f.vscale), round(5.5 / f.vscale)
        # open stations, per metre
        open_at = {}
        for s in range(a + 2, b - 1):
            y0 = f.y(interp(tr.t["y_m"], s))
            wc = wall_cell(w, tr, s, outer, y0 + lo + 2)
            if not wc:
                continue
            k = wc[0]
            n = air = 0
            for dk in range(1, 5):
                q = tr.P[s] + tr.N[s] * outer * (k + dk)
                x, z = math.floor(q.real), math.floor(q.imag)
                for y in range(y0 + lo, y0 + hi + 1):
                    n += 1
                    air += w.block(x, y, z) == "air"
            open_at[s] = air / n >= OPEN_SHARE
        # keep runs of at least RUN_M
        runs, cur = [], []
        for s in range(a + 2, b - 1):
            if open_at.get(s):
                cur.append(s)
            else:
                if len(cur) >= RUN_M:
                    runs.append((cur[0], cur[-1]))
                cur = []
        if len(cur) >= RUN_M:
            runs.append((cur[0], cur[-1]))
        merged = []
        for r in runs:                         # a short wall between two runs is one more pillar
            if merged and r[0] - merged[-1][1] < 8:
                merged[-1] = (merged[-1][0], r[1])
            else:
                merged.append(r)
        runs = merged
        fig.setdefault("runs", []).extend(runs)
        fig["open_m"] += sum(r[1] - r[0] for r in runs)

        def in_run(s):
            return any(r0 <= s <= r1 for r0, r1 in runs)

        # every wall column of this tunnel, as the strip plans it, with its station and side
        walls = []
        ys = {}
        for (x, y, z), blk in planned.items():
            if blk == WALL:
                ys.setdefault((x, z), []).append(y)
        for (x, z), yl in ys.items():
            c = complex(x + 0.5, z + 0.5)
            k = min(range(a - 2, b + 3), key=lambda i: abs(tr.P[i % tr.n] - c))
            if not a + 2 <= k <= b - 2:
                continue
            # the fraction of a metre along: project on the direction of travel
            d = tr.P[(k + 1) % tr.n] - tr.P[k]
            frac = max(-0.5, min(0.5, ((c - tr.P[k]) * d.conjugate()).real / abs(d) ** 2))
            off = ((c - tr.P[k]) * tr.N[k].conjugate()).real
            y0 = f.y(interp(tr.t["y_m"], k))
            if min(yl) > y0 + lo or max(yl) < y0 + hi:
                continue          # not a full-height wall here (a roof cell, a portal)
            walls.append((k + frac, 1 if off > 0 else -1, x, z, y0))
        for s, side, x, z, y0 in walls:
            fig["stations"] += 1
            if side == outer:
                if in_run(s):
                    pos = (s - a) % BAY_M
                    if pos >= PILLAR_M:
                        for y in range(y0 + round(1.0 / f.vscale) + 1, y0 + hi + 1):
                            cells[(x, y, z)] = "air"
                        cells[(x, y0 + round(1.0 / f.vscale), z)] = "smooth_quartz"
                    else:
                        for y in range(y0 + 1, y0 + roof_h):
                            cells.setdefault((x, y, z), "polished_andesite")
                    cells[(x, y0 + hi + 1, z)] = "smooth_quartz"      # the beam over the openings
                elif abs(((s + 3) % 6.0) - 3) < 0.4:
                    cells[(x, y0 + round(4.5 / f.vscale), z)] = "sea_lantern"
            else:
                i = int((s - a) // PANEL_M)
                pos = (s - a) % PANEL_M
                bg, band = PANELS[i % len(PANELS)]
                bottom, top = y0 + round(1.5 / f.vscale), y0 + round(3.5 / f.vscale)
                cells[(x, bottom - 1, z)] = "black_concrete"
                cells[(x, top + 1, z)] = "black_concrete"
                edge = pos < 0.35 or pos > PANEL_M - 0.35
                for y in range(bottom, top + 1):
                    mid = (top + bottom) / 2
                    logo = abs(y - mid) <= 0.6 and 1.2 < pos < PANEL_M - 1.2
                    cells[(x, y, z)] = "black_concrete" if edge else (band if logo else bg)
                if min(abs(pos - PANEL_M / 2), abs(pos - 1.0), abs(pos - PANEL_M + 1.0)) < 0.4:
                    cells[(x, top + 2, z)] = "sea_lantern"
        fig["panels"] += int((b - a) // PANEL_M)
        fig["wall_columns"] = len(walls)
    return cells, fig


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("action", choices=["plan", "write"])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", default="the tunnel: openings, hoardings and lights")
    a = ap.parse_args()
    tr = Track(a.slug)
    cells, fig = plan(tr)
    fig["cells"] = len(cells)
    if a.action == "write":    # for checks.py: these strip wall cells are meant to differ from the strip's plan
        from generators.circuit.common import out_dir
        (out_dir(a.slug) / "tunnel_cells.json").write_text(json.dumps({f"{x},{y},{z}": b for (x, y, z), b in cells.items()}))
    if a.action == "plan":
        say(f"tunnel: {fig['open_m']} m of openings in runs {fig.get('runs')}, {fig['panels']} hoardings, "
            f"{fig['lights']} lights, {len(cells):,} cells", a.slug, fig, "tunnel_plan")
        return
    xs = [c[0] for c in cells]
    zs = [c[2] for c in cells]
    box = (min(xs), min(zs), max(xs), max(zs))

    def cells_for(b):
        x1, z1, x2, z2 = b
        return {c: v for c, v in cells.items() if x1 <= c[0] <= x2 and z1 <= c[2] <= z2}

    r = write_pass(a.slug, f"{a.slug}-tunnel", a.say, "claude", cells_for, box,
                   skills=["f1-circuit-from-map", "aerial-reference"],
                   sources=["IGN LiDAR HD (Etalab Open Licence 2.0)", "race-day knowledge"],
                   server_stopped=a.server_stopped)
    say(f"tunnel written: {r['cells']:,} cells", a.slug, r, "tunnel_write")


if __name__ == "__main__":
    main()
