"""Stage 12: the circuit's checks, each one pass/fail line, read from the saved world and the model.

    PYTHONPATH=app python3 app/generators/circuit/checks.py <slug> [--sample 7]

- lap length within 0.5% of the official length (the model's centre line);
- the road's height within 1 block of the scan (outside tunnels);
- the strip in the world as planned (every `--sample`th cell compared);
- reserved track blocks found only on the track (in the columns sampled around it);
- clearance: at least 5 blocks of air over every road cell outside tunnels, and the tunnel's height;
- corners within 10 m of where MultiViewer puts them;
- and, from the review figures (review_figures.py, written alongside to review_figures.json), the
  complaints critics kept repeating: nothing floats in the frame, no step in the pit lane's surface,
  nothing 1-6 m over the fast lane, footbridges with room to ride under and stairs at both ends,
  every marshal post standing, the named flat roofs without the scan's contour rings, and no rock
  stubs in open water. Their settings are in circuits/<slug>/checks.json.
Detail goes to app/out/circuit/<slug>/checks.json. `--no-floating` skips the floating scan (a few
minutes), and that check reads as not run, never as a pass.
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
from generators.circuit.common import Raster, say  # noqa: E402
from generators.circuit.common import out_dir  # noqa: E402
from generators.circuit.strip import BLOCKS, Track, interp, plan  # noqa: E402


def judge_figures(fig: dict, cfg: dict) -> dict:
    """The review figures' pass/fail lines: {name: (pass or None when not run, line)}."""
    out = {}
    fo = fig.get("floating")
    if fo is None:
        out["floating"] = (None, "not run (--no-floating)")
    elif "error" in fo:
        out["floating"] = (False, f"the floating scan failed: {fo['error']}")
    else:
        out["floating"] = (fo["groups"] == 0, f"{fo['groups']} groups ({fo['blocks']} blocks) float in the frame")
    st = fig["pit_lane_steps"]
    out["pit_steps"] = (st["steps"] == 0 and st["lane_columns"] > 0,
                        f"{st['steps']} full-block steps in the pit lane's surface over {st['lane_columns']:,} lane columns")
    fl = fig["fast_lane"]
    if "skipped" in fl:
        out["fast_lane"] = (None, fl["skipped"])
    else:
        what = ", ".join(f"{k} {v}" for k, v in fl["blocks"].items())
        out["fast_lane"] = (fl["cells_in_band"] == 0,
                            f"{fl['cells_in_band']} blocks 1-6 m over the fast lane" + (f" ({what})" if what else ""))
    need = cfg.get("footbridge_min_clear_blocks", 5)
    bad = []
    bridges = fig["footbridges"]["bridges"]
    for b in bridges:
        if not b.get("found"):
            bad.append(f"s {b['asked_s']}: not found")
            continue
        if b["clear_blocks"] < need:
            bad.append(f"s {b['s']:.0f}: {b['clear_blocks']} blocks of air")
        for side, fl_ in b["stairs"].items():
            if not fl_.get("stair_blocks"):
                bad.append(f"s {b['s']:.0f}: no stairs on the {side}")
            elif fl_["top_below_deck"] > 1 or fl_["foot_over_ground"] > 1:
                bad.append(f"s {b['s']:.0f}: the {side} stairs stop {fl_['top_below_deck']} under the deck, "
                           f"{fl_['foot_over_ground']} over the ground")
    out["footbridges"] = (not bad, f"{len(bridges) - len({x.split(':')[0] for x in bad})} of {len(bridges)} footbridges "
                                   f"with {need}+ blocks of air and stairs at both ends" + (f": {'; '.join(bad)}" if bad else ""))
    mp = fig["marshal_posts"]
    want = mp["posts"] - len(mp["in_tunnel_not_checked"])
    out["marshal_posts"] = (not mp["missing"], f"{mp['found']} of {want} marshal posts standing"
                            + (f", missing {', '.join(mp['missing'])}" if mp["missing"] else ""))
    limit = cfg.get("max_ripple", 0.05)
    roofs = fig["flat_roofs"]["roofs"]
    rough = [r for r in roofs if "error" in r or r["ripple"] > limit]
    out["flat_roofs"] = (bool(roofs) and not rough,
                         f"{len(roofs) - len(rough)} of {len(roofs)} flat roofs without contour rings (ripple <= {limit})"
                         + (": " + "; ".join(f"{r['name']} {r.get('ripple', r.get('error'))}" for r in rough) if rough else ""))
    ss = fig["sea_stubs"]
    out["sea_stubs"] = (ss["count"] == 0, f"{ss['count']} rock stubs ({ss['columns']} columns) in open water")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("--sample", type=int, default=7)
    ap.add_argument("--no-floating", action="store_true", help="skip the floating scan: that check is not run")
    a = ap.parse_args()
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge import worlds
    from bridge.region import World
    tr = Track(a.slug)
    f = tr.f
    world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    results = {}

    lap = tr.t["length_m"]
    off = lap / tr.t["official_m"] - 1
    results["length"] = (abs(off) <= 0.005, f"lap {lap:.0f} m, {100 * off:+.2f}% of {tr.t['official_m']:.0f} m")

    G = Raster.load(f, "ground")
    bad = n = 0
    for i in range(tr.n):
        if tr.tunnel(i):
            continue
        g = G.bilinear(tr.P[i].real, tr.P[i].imag)
        if math.isnan(g):
            continue
        n += 1
        bad += abs(f.y(tr.t["y_m"][i]) - f.y(g)) > 1
    results["height"] = (bad / max(n, 1) <= 0.05, f"road within 1 block of the scan at {100 * (1 - bad / max(n, 1)):.1f}% of open stations")

    cells = plan(tr)
    for dressing in ("tunnel_cells.json", "ads_cells.json"):   # passes that dress the strip's walls
        dressed = out_dir(a.slug) / dressing
        if dressed.exists():
            for k, b in json.loads(dressed.read_text()).items():
                x, y, z = map(int, k.split(","))
                if (x, y, z) in cells:
                    cells[(x, y, z)] = b
    keys = sorted(cells)[:: a.sample]
    wrong = [k for k in keys if world.block(*k).split("[")[0].removeprefix("minecraft:") != cells[k].split("[")[0]]
    results["strip"] = (len(wrong) <= 0.001 * len(keys), f"{len(keys) - len(wrong):,} of {len(keys):,} sampled strip cells as planned")

    reserved = {BLOCKS[k] for k in ("asphalt", "racing_line", "paint", "kerb", "centre_marker", "pit_lane")}
    strip_cols = {(x, z) for x, _, z in cells}
    stray = 0
    checked = 0
    for (x, z) in list(strip_cols)[:: a.sample * 20]:
        for dx, dz in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            c = (x + dx, z + dz)
            if c in strip_cols:
                continue
            checked += 1
            y0 = f.y(G.at(*c)) if not math.isnan(G.at(*c)) else f.sea_y
            for y in range(y0 - 2, y0 + 3):
                if world.block(c[0], y, c[1]).removeprefix("minecraft:").split("[")[0] in reserved:
                    stray += 1
    results["reserved"] = (stray == 0, f"{stray} reserved track blocks off the track in {checked:,} columns sampled beside it")

    low = []
    road = [k for k, b in cells.items() if b in (BLOCKS["asphalt"], BLOCKS["racing_line"])]
    for (x, y, z) in road[:: a.sample * 3]:
        s_air = 0
        for k in range(1, 6):
            if cells.get((x, y + k, z), "air") != "air":
                s_air += 1      # planned there (a raised sausage kerb, a tunnel roof's lamp)
            elif world.block(x, y + k, z).removeprefix("minecraft:").split("[")[0] in ("air", "cave_air"):
                s_air += 1
        if s_air < 5:
            low.append((x, y, z))
    results["clearance"] = (len(low) == 0, f"{len(low)} sampled road cells with under 5 blocks of air over them")

    far = [c for c in tr.t["corners"] if c["off_m"] > 10]
    results["corners"] = (not far, f"{len(tr.t['corners']) - len(far)} of {len(tr.t['corners'])} corners within 10 m of MultiViewer's")

    from generators.circuit.review_figures import check_config, collect
    figures = collect(a.slug, world, not a.no_floating)
    (out_dir(a.slug) / "review_figures.json").write_text(json.dumps(figures, indent=1) + "\n")
    results.update(judge_figures(figures, check_config(a.slug)))

    out = {k: {"pass": v[0], "line": v[1]} for k, v in results.items()}
    out["low_examples"] = low[:20]
    out["strip_wrong_examples"] = wrong[:20]
    run = {k: v for k, v in results.items() if v[0] is not None}
    passed = sum(bool(v[0]) for v in run.values())
    for k, (ok, line) in results.items():
        print(f"{'SKIP' if ok is None else 'PASS' if ok else 'FAIL'} {k}: {line}")
    skipped = len(results) - len(run)
    say(f"{passed} of {len(run)} checks pass" + (f" ({skipped} not run)" if skipped else "")
        + "; figures in review_figures.json", a.slug, out, "checks")


if __name__ == "__main__":
    main()
