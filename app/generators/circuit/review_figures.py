"""The review figures: measurements read from the saved world, for critics to read instead of scanning.

    PYTHONPATH=app python3 app/generators/circuit/review_figures.py <slug> [--no-floating]

Flush the world first (`bridge cmd "save-all flush"`). Writes app/out/circuit/<slug>/review_figures.json
and prints one line. Figures, not verdicts: `checks.py` turns them into pass/fail lines.

- pit_lane_steps: the lane's own surface (`pit.json`'s centre line, inside its half-width less a
  block at each edge), one height a column, a bottom slab counting half; every pair of neighbouring
  columns whose heights differ by a whole block or more is a step.
- fast_lane: every block from 1 m to 6 m over the fast lane's surface (`pit.lanes.fast_m` wide: by the
  track inside `pit.mirror`, by the pit wall outside it, the mirror's ramps left out).
- footbridges: for each bridge in `raceday.json`, found within 32 m of its station: the deck's height,
  the air under it over the road (metres), and on each side of the track the stair flight's top and
  foot against the deck and the ground.
- floating: `generators/floating.py` over the circuit's frame, its group counts and the largest groups.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import Raster, circuit_dir, out_dir, say  # noqa: E402
from generators.circuit.strip import BLOCKS, Track, in_range, interp, interp_c  # noqa: E402

LANE_SKIN = {BLOCKS["paint"], BLOCKS["racing_line"], BLOCKS["asphalt"]}
SEE_THROUGH = {"air", "cave_air", "void_air", "light", "structure_void"}


def name_of(block: str) -> str:
    return block.removeprefix("minecraft:")


def top_height(block: str, y: int) -> float:
    """The height of a block's top: a bottom slab is half a block, anything else whole. A slab saved
    with no properties is in its default state, the bottom half (26.x saves store those as a bare name)."""
    b = name_of(block)
    if "_slab" in b and "type=top" not in b and "type=double" not in b:
        return y + 0.5
    return y + 1.0


class Lane:
    """The pit lane's centre line from pit.json: centre, unit normal away from the track, road y."""

    def __init__(self, tr: Track, pit: dict):
        self.tr, self.pit = tr, pit
        self.C = [complex(*c) for c in pit["centre"]]
        self.sign = 1 if pit["side"] == "left" else -1
        self.hw = pit["half_width_m"]

    def at(self, u: int):
        C = self.C
        dirn = C[min(len(C) - 1, u + 1)] - C[max(0, u - 1)]
        dirn = dirn / abs(dirn)
        nl = dirn * -1j if self.sign > 0 else dirn * 1j
        return C[u], nl, self.tr.f.y(self.pit["y_m"][u])


def lane_cells(tr: Track, lane: Lane, d_range):
    """{(x, z): (lane station, y)} for the columns between d_range(s) = (lo, hi) metres along the normal."""
    f = tr.f
    cells = {}
    for u, s in enumerate(lane.pit["s"]):
        rng = d_range(s)
        if rng is None:
            continue
        c, nl, y = lane.at(u)
        d = rng[0]
        while d <= rng[1] + 1e-9:
            q = c + nl * f.blocks(d)
            cells.setdefault((math.floor(q.real), math.floor(q.imag)), (s, y))
            d += f.scale / 2
    return cells


def lane_top(world, x: int, z: int, y0: int, marker: str):
    """The pit lane's surface in a column, found by the strip's own marker (chiseled tuff under every
    lane cell): (height of the top, top block, the first block standing on it within 1 m or None), or
    None where the column is not lane. The surface is the road block over the marker, with a slab or
    track paint on it; anything else solid over the road stands on the lane."""
    for ym in range(y0 + 4, y0 - 9, -1):
        if name_of(world.block(x, ym, z)).split("[")[0] == marker:
            break
    else:
        return None
    top_y = ym
    for k, yy in enumerate((ym + 1, ym + 2)):
        b = name_of(world.block(x, yy, z)).split("[")[0]
        if b in SEE_THROUGH or (k == 1 and "_slab" not in b and b not in LANE_SKIN):
            break   # over the road block only a slab (a ramp) or track paint is surface
        top_y = yy
    top_b = name_of(world.block(x, top_y, z))
    standing = None
    for yy in (top_y + 1, top_y + 2):
        b = name_of(world.block(x, yy, z))
        if b.split("[")[0] not in SEE_THROUGH:
            standing = b
            break
    return top_height(top_b, top_y), top_b, standing


def lane_tops(tr: Track, lane: Lane, world, d_range) -> dict:
    marker = BLOCKS["pit_lane"]
    cells = lane_cells(tr, lane, d_range)
    tops = {}
    for (x, z), (s, y) in cells.items():
        t = lane_top(world, x, z, y, marker)
        if t:
            tops[(x, z)] = (s, *t)
    return tops


def find_steps(tops: dict) -> list:
    """Neighbouring lane columns whose surfaces differ by a whole block or more."""
    steps = []
    for (x, z), t in tops.items():
        for nx, nz in ((x + 1, z), (x, z + 1)):
            o = tops.get((nx, nz))
            if o is None or abs(o[1] - t[1]) < 1.0:
                continue
            lo, hi = ((x, z), t), ((nx, nz), o)
            if o[1] < t[1]:
                lo, hi = hi, lo
            steps.append({"s": t[0], "low": [lo[0][0], math.floor(lo[1][1] - 0.5), lo[0][1]],
                          "high": [hi[0][0], math.floor(hi[1][1] - 0.5), hi[0][1]],
                          "rise_blocks": hi[1][1] - lo[1][1], "high_block": hi[1][2]})
    return steps


def pit_lane_steps(tr: Track, lane: Lane, world) -> dict:
    tops = lane_tops(tr, lane, world, lambda s: (-lane.hw - 0.5, lane.hw + 0.5))
    steps = find_steps(tops)
    order = lambda s: (s - lane.pit["from"]) % tr.n
    steps.sort(key=lambda st: (order(st["s"]), st["low"]))
    standing = sorted(({"s": t[0], "at": [x, math.floor(t[1] + 0.5), z], "block": t[3]}
                       for (x, z), t in tops.items() if t[3]), key=lambda h: (order(h["s"]), h["at"]))
    blocks = {}
    for h in standing:
        k = h["block"].split("[")[0]
        blocks[k] = blocks.get(k, 0) + 1
    return {"lane_columns": len(tops), "steps": len(steps), "standing_in_lane": len(standing),
            "about": "lane columns: those with the strip's pit-lane marker under them; steps: neighbouring "
                     "lane surfaces a whole block or more apart; standing_in_lane: columns with something "
                     "solid within 1 m over the lane's surface (walls, posts, lights on lane cells)",
            "where": steps, "standing_blocks": dict(sorted(blocks.items(), key=lambda kv: -kv[1])),
            "standing_where": standing[:200]}


def fast_lane(tr: Track, lane: Lane, world) -> dict:
    pit = tr.cfg["pit"]
    fast = (pit.get("lanes") or {}).get("fast_m")
    if not fast:
        return {"skipped": "no fast lane in the pit config"}
    mir = pit.get("mirror")
    hw, f = lane.hw, tr.f

    def band(s):
        if mir:
            r = mir.get("ramp", 10.0)
            if in_range(s, mir["from"] - r, mir["from"] + r, tr.n) or in_range(s, mir["to"] - r, mir["to"] + r, tr.n):
                return None  # the divider crosses over here
            if in_range(s, mir["from"], mir["to"], tr.n):
                return (hw - fast, hw - f.scale)    # away from the track: the harbour half
        return (-hw + f.scale, -hw + fast)          # by the track

    tops = lane_tops(tr, lane, world, band)
    lo, hi = round(1.0 / f.vscale), round(6.0 / f.vscale)
    hits, blocks = [], {}
    for (x, z), (s, top, _, _) in tops.items():
        base = math.floor(top)    # the first block of air over the surface
        for yy in range(base + lo - 1, base + hi):
            b = name_of(world.block(x, yy, z))
            if b.split("[")[0] in SEE_THROUGH:
                continue
            hits.append({"s": s, "at": [x, yy, z], "m_up": round((yy - base + 1) * f.vscale, 1), "block": b})
            k = b.split("[")[0]
            blocks[k] = blocks.get(k, 0) + 1
    hits.sort(key=lambda h: ((h["s"] - lane.pit["from"]) % tr.n, h["at"]))
    return {"lane_columns": len(tops), "band_m": [1.0, 6.0], "cells_in_band": len(hits),
            "blocks": dict(sorted(blocks.items(), key=lambda kv: -kv[1])), "where": hits[:200]}


def ripple_share(h: dict, run: int = 3, small: float = 1.5) -> float:
    """The share of a roof's columns ({(x, z): top height}) in ripples: a level run of `run` columns
    or fewer, along x or z, with a step of `small` blocks or less on both ends going the same way.
    The scan's contour rings are ripples everywhere; a flat roof, a dome or a pitched roof has them
    only along a ridge or a parapet."""
    bad = set()
    for dx, dz in ((1, 0), (0, 1)):
        for c in h:
            p = (c[0] - dx, c[1] - dz)
            if p in h and h[p] == h[c]:
                continue   # not the start of a level run
            cells, n = [c], (c[0] + dx, c[1] + dz)
            while n in h and h[n] == h[c]:
                cells.append(n)
                n = (n[0] + dx, n[1] + dz)
            if len(cells) > run or p not in h or n not in h:
                continue
            a, b = h[p] - h[c], h[n] - h[c]
            if a * b > 0 and abs(a) <= small and abs(b) <= small:
                bad.update(cells)
    return len(bad) / len(h) if h else 0.0


def roof_tops(world, scan: dict) -> dict:
    """{(x, z): top height} of the world over a landmark scan's footprint, where the scan saw a roof
    (surface 2 m or more over the ground)."""
    x1, z1, fp, S, G = scan["x1"], scan["z1"], scan["footprint"], scan["surface_y"], scan["ground_y"]
    tops = {}
    for r, row in enumerate(fp):
        for c, v in enumerate(row):
            if not v or S[r][c] is None or G[r][c] is None or S[r][c] - G[r][c] < 4:
                continue
            x, z = x1 + c, z1 + r
            for y in range(S[r][c] + 40, G[r][c], -1):
                b = world.block(x, y, z)
                if name_of(b).split("[")[0] not in SEE_THROUGH and "water" not in b:
                    tops[(x, z)] = top_height(b, y)
                    break
    return tops


def flat_roofs(world, slug: str, cfg: dict) -> dict:
    out = []
    for r in cfg.get("flat_roofs", []):
        path = out_dir(slug) / r["scan"]
        if not path.is_file():
            out.append({"name": r["name"], "error": f"no {r['scan']} (run the landmark's scan)"})
            continue
        tops = roof_tops(world, json.loads(path.read_text()))
        out.append({"name": r["name"], "columns": len(tops), "ripple": round(ripple_share(tops), 3)})
    return {"about": "the share of each named flat roof in ripples (contour rings from the scan); the raw "
                     "scan scores 0.12-0.16 on these roofs", "roofs": out}


def sea_stubs(world, f, box, rubble: set, max_cells: int = 40, ground=None, land_m: float = 3.0,
              skip_piles: bool = True) -> list:
    """Groups of bare rock at sea level in open water: connected columns of `rubble` at the sea's
    level, every neighbour water (none touches a shore), `max_cells` columns or fewer, with nothing
    standing over the water beside them (piles under a deck are not stubs). With `ground`
    (the scan's ground raster), a chunk whose ground is all over `land_m` metres is land and is not read."""
    x1, z1, x2, z2 = box
    sy = f.sea_y
    b = lambda x, z: name_of(world.block(x, sy, z)).split("[")[0]
    rub = set()
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            xs = range(max(x1, cx * 16), min(x2, cx * 16 + 15) + 1)
            zs = range(max(z1, cz * 16), min(z2, cz * 16 + 15) + 1)
            if ground is not None and all(ground.at(x, z) > land_m for x in xs[::3] for z in zs[::3]):
                continue
            rub |= {(x, z) for x in xs for z in zs if b(x, z) in rubble}
    seen, stubs = set(), []
    for start in rub:
        if start in seen:
            continue
        comp, i, shore = [start], 0, False
        seen.add(start)
        while i < len(comp):
            x, z = comp[i]
            i += 1
            for o in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
                if o in rub:
                    if o not in seen:
                        seen.add(o)
                        comp.append(o)
                elif b(*o) != "water":
                    shore = True
        if not shore and len(comp) <= max_cells and not (skip_piles and holds_up(world, comp, sy)):
            stubs.append({"columns": len(comp), "at": [comp[0][0], sy, comp[0][1]], "cols": comp})
    return stubs


def holds_up(world, comp: list, sy: int, high: int = 20) -> bool:
    """True when something solid stands over the water beside a group of columns (a platform, a
    jetty or a pool deck on piles): then the group is its piles, not a stub."""
    own = set(comp)
    for x, z in comp:
        for o in ((x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)):
            if o in own:
                continue
            for y in range(sy + 1, sy + high + 1):
                if name_of(world.block(o[0], y, o[1])).split("[")[0] not in SEE_THROUGH:
                    return True
    return False


def marshal_posts(tr: Track, world, slug: str) -> dict:
    """Each marshal post in raceday.json, looked for in the world: a hut's window (black stained glass
    with orange terracotta over or under it) within the post's search distance along the lap, on
    either side, up to 14 m past the track's edge. Posts in a tunnel are not the kit's to build."""
    cfg = json.loads((circuit_dir(slug) / "raceday.json").read_text())
    f, Y, n = tr.f, tr.t["y_m"], tr.n

    def at_lat(s, d):
        p, nn = interp_c(tr.P, s % n), interp_c(tr.N, s % n)
        q = p + nn / abs(nn) * f.blocks(d)
        return math.floor(q.real), math.floor(q.imag)

    G = Raster.load(f, "ground")
    found, missing, skipped = [], [], []
    for post in cfg.get("marshal_posts", []):
        if post.get("tunnel"):
            skipped.append(post["post"])
            continue
        far = post.get("search_m", 40) + 3.0
        hit = None
        cols = {}
        s = post["s"] - far
        while s <= post["s"] + far:
            l, r = tr.widths(s)
            for sg, half in ((1, l), (-1, r)):
                d = half
                while d <= half + 14.0:
                    cols.setdefault(at_lat(s, sg * d), (s, f.y(interp(Y, s % n))))
                    d += f.scale / 2
            s += f.scale / 2
        for (x, z), (s, y) in sorted(cols.items(), key=lambda kv: abs(kv[1][0] - post["s"])):
            g = G.at(x, z)
            ys = set(range(y - 6, y + 12))
            if g == g:
                ys |= set(range(f.y(g) - 2, f.y(g) + 10))   # a hut on the bank or the hill beside the road
            for yy in sorted(ys):
                if name_of(world.block(x, yy, z)).split("[")[0] != "black_stained_glass":
                    continue
                if "orange_terracotta" in world.block(x, yy + 1, z) or "orange_terracotta" in world.block(x, yy - 1, z):
                    hit = {"post": post["post"], "s": post["s"], "found_s": round(s, 1), "at": [x, yy, z]}
                    break
            if hit:
                break
        (found if hit else missing).append(hit or post["post"])
    return {"posts": len(cfg.get("marshal_posts", [])), "found": len(found), "missing": missing,
            "in_tunnel_not_checked": skipped, "where": found}


def footbridges(tr: Track, world, slug: str) -> dict:
    cfg = json.loads((circuit_dir(slug) / "raceday.json").read_text())
    f, Y, n = tr.f, tr.t["y_m"], tr.n
    G = Raster.load(f, "ground")

    def at_lat(s, d):
        p, nn = interp_c(tr.P, s % n), interp_c(tr.N, s % n)
        q = p + nn / abs(nn) * f.blocks(d)
        return math.floor(q.real), math.floor(q.imag)

    def deck_over(s):
        x, z = at_lat(s, 0.0)
        y = f.y(interp(Y, s % n))
        for yy in range(y + 2, y + 40):
            if name_of(world.block(x, yy, z)).split("[")[0] not in SEE_THROUGH:
                return yy, y
        return None

    out = []
    for b in cfg.get("footbridges", []):
        found = []
        s = b["s"] - 32.0
        while s <= b["s"] + 32.0:
            got = deck_over(s)
            if got:
                found.append((s, *got))
            s += f.scale / 2
        if not found:
            out.append({"asked_s": b["s"], "found": False})
            continue
        mid = found[len(found) // 2]
        s0, deck, road = mid
        flights = {}
        width = cfg.get("footbridge", {}).get("width_m", 3.0)
        for side, sg in (("left", 1), ("right", -1)):
            d = 0.0      # the deck's end on this side: walk out along it
            while d < 60 and name_of(world.block(*at_lat_y(at_lat, s0, sg * (d + f.scale / 2), deck))).split("[")[0] not in SEE_THROUGH:
                d += f.scale / 2
            x, z = at_lat(s0, sg * d)
            g = G.at(x, z)
            drop_m = (deck - (f.y(g) if g == g else f.sea_y)) * f.vscale
            reach = drop_m * f.vscale / f.scale + 3.0     # a flight runs a block out for each block down
            stairs = []
            a = -(width / 2 + reach)
            while a <= width / 2 + reach:
                dd = d - 3.0
                while dd <= d + reach:
                    x, z = at_lat(s0 + a, sg * dd)
                    for yy in range(deck - 40, deck + 1):
                        if "_stairs" in world.block(x, yy, z):
                            g = G.at(x, z)
                            stairs.append((yy, f.y(g) if g == g else f.sea_y))
                    dd += f.scale / 2
                a += f.scale / 2
            flights[side] = {"deck_end_m": round(d, 1)}
            if stairs:
                top = max(y for y, _ in stairs)
                foot, ground = min(stairs)
                flights[side].update({"stair_blocks": len(set(stairs)), "top_below_deck": deck - top,
                                      "foot_over_ground": foot - ground})
            else:
                flights[side]["stair_blocks"] = 0
        out.append({"asked_s": b["s"], "found": True, "s": round(s0, 1), "deck_y": deck,
                    "clear_blocks": deck - road - 1, "clear_m": round((deck - road - 1) * f.vscale, 1), "stairs": flights})
    return {"bridges": out}


def at_lat_y(at_lat, s, d, y):
    x, z = at_lat(s, d)
    return x, y, z


def floating(slug: str) -> dict:
    fr = json.loads((circuit_dir(slug) / "frame.json").read_text())
    box = [fr["x0"], fr["z0"], fr["x0"] + fr["cols"] - 1, fr["z0"] + fr["rows"] - 1]
    run = subprocess.run([sys.executable, str(APP / "generators" / "floating.py"), "--box", *map(str, box)],
                         cwd=APP, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(APP)})
    from bridge import worlds
    path = APP / "out" / "floating" / f"{worlds.level()}_box.json"
    if run.returncode not in (0, 1) or not path.is_file():
        return {"error": (run.stderr or run.stdout).strip().splitlines()[-1:]}
    d = json.loads(path.read_text())
    groups = d["groups"]
    return {"box": box, "groups": len(groups), "blocks": sum(g["blocks"] for g in groups),
            "leaves_only": len(d["leaves_only"]), "afloat_on_water": len(d["afloat"]),
            "largest": groups[:20], "detail": str(path.relative_to(APP.parent))}


def check_config(slug: str) -> dict:
    path = circuit_dir(slug) / "checks.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def collect(slug: str, world, with_floating: bool = True) -> dict:
    """Every figure, read from the saved world: what review_figures.json holds and checks.py judges."""
    from bridge import worlds
    from generators.circuit.seaclean import RUBBLE
    tr = Track(slug)
    cfg = check_config(slug)
    lane = Lane(tr, json.loads((out_dir(slug) / "pit.json").read_text()))
    fr = json.loads((circuit_dir(slug) / "frame.json").read_text())
    frame_box = [fr["x0"], fr["z0"], fr["x0"] + fr["cols"] - 1, fr["z0"] + fr["rows"] - 1]
    sc = cfg.get("sea_stubs", {})
    stubs = []
    for box in sc.get("boxes") or [frame_box]:
        stubs += sea_stubs(world, tr.f, box, RUBBLE, sc.get("max_columns", 40), Raster.load(tr.f, "ground"))
    figures = {"slug": slug, "world": worlds.level(),
               "read_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "pit_lane_steps": pit_lane_steps(tr, lane, world),
               "fast_lane": fast_lane(tr, lane, world),
               "footbridges": footbridges(tr, world, slug),
               "marshal_posts": marshal_posts(tr, world, slug),
               "flat_roofs": flat_roofs(world, slug, cfg),
               "sea_stubs": {"count": len(stubs), "columns": sum(x["columns"] for x in stubs),
                             "where": [{k: v for k, v in x.items() if k != "cols"} for x in stubs[:100]]}}
    if with_floating:
        figures["floating"] = floating(slug)
    return figures


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--no-floating", action="store_true", help="skip the whole-frame floating scan (a minute or two)")
    a = ap.parse_args()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge import worlds
    from bridge.region import World
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    figures = collect(a.slug, world, not a.no_floating)
    path = out_dir(a.slug) / "review_figures.json"
    path.write_text(json.dumps(figures, indent=1) + "\n")
    say(f"review figures: {summary(figures)}; detail {path.relative_to(APP.parent)}")


def summary(figures: dict) -> str:
    st, fl, mp = figures["pit_lane_steps"], figures["fast_lane"], figures["marshal_posts"]
    fb = figures["footbridges"]["bridges"]
    stairs_ok = sum(1 for b in fb if b.get("found") and all(v.get("stair_blocks") for v in b["stairs"].values()))
    fo = figures.get("floating", {})
    roofs = ", ".join(f"{r['name']} {r.get('ripple', '?')}" for r in figures["flat_roofs"]["roofs"])
    return (f"{st['steps']} pit-lane steps, {st['standing_in_lane']} columns with something standing on the lane "
            f"({st['lane_columns']} lane columns); {fl.get('cells_in_band', '-')} blocks 1-6 m over the fast lane; "
            f"{stairs_ok}/{len(fb)} footbridges with stairs both sides, clearance "
            f"{', '.join(str(b.get('clear_m', '?')) for b in fb)} m; marshal posts {mp['found']}/{mp['posts'] - len(mp['in_tunnel_not_checked'])} found; "
            f"roof ripple {roofs}; {figures['sea_stubs']['count']} rock stubs in open water"
            + (f"; {fo.get('groups', '?')} floating groups ({fo.get('blocks', '?')} blocks)" if fo else ""))


if __name__ == "__main__":
    main()
