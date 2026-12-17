"""Stage 2 of the Monaco plan: does the area fit the world's height at this scale?

    PYTHONPATH=app python3 app/generators/circuit/feasibility.py <slug>

From the scan: the highest ground and the tallest top (roofs, trees) within each distance of the lap,
and how much of the area rises above the build limit (y 319). One line printed; detail in a file.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import TOP_Y, Frame, Raster, area_mask, circuit_dir, say  # noqa: E402


def main() -> None:
    slug = sys.argv[1]
    f = Frame.load(slug)
    G, S = Raster.load(f, "ground"), Raster.load(f, "surface")
    C = json.loads((circuit_dir(slug) / "track.json").read_text())["centre"]
    # distance to the lap, coarse: every 8th block against every 4th station
    pts = C[::4]
    limit_m = f.metres(TOP_Y)
    bands = {50: [0, 0], 100: [0, 0], 200: [0, 0], 300: [0, 0], 10 ** 6: [0, 0]}
    over = cells = 0
    step = 8
    for r in range(0, f.rows, step):
        for c in range(0, f.cols, step):
            g, s = G.v[r * f.cols + c], S.v[r * f.cols + c]
            if math.isnan(s):
                continue
            cells += 1
            over += s > limit_m
            x, z = f.x0 + c, f.z0 + r
            d = min((x - px) ** 2 + (z - pz) ** 2 for px, pz in pts) ** 0.5 * f.scale
            for lim in bands:
                if d <= lim:
                    bands[lim][0] = max(bands[lim][0], 0 if math.isnan(g) else g)
                    bands[lim][1] = max(bands[lim][1], s)
                    break
    detail = {"limit_m": limit_m, "share_over_limit": round(over / cells, 4),
              "by_distance_m": {("beyond" if k > 10 ** 5 else f"within {k}"): {"ground_m": round(v[0], 1), "top_m": round(v[1], 1)}
                                for k, v in bands.items()}}
    margin = float(sys.argv[2]) if len(sys.argv) > 2 else 300.0
    area = area_mask(f, margin)
    g_in = max((v for v, a in zip(G.v, area) if a and not math.isnan(v)), default=0)
    s_in = max((v for v, a in zip(S.v, area) if a and not math.isnan(v)), default=0)
    detail.update(area_margin_m=margin, area_blocks=sum(area), ground_max_in_area_m=round(g_in, 1),
                  top_max_in_area_m=round(s_in, 1),
                  decision=f"the area is the lap plus {margin:.0f} m (the plan's area); the box's corners beyond it, "
                           "up to the heights above Monte-Carlo, are left out rather than capped")
    fits = s_in <= limit_m
    say(f"{'PASS' if fits else 'FAIL'} feasibility: limit {limit_m:.1f} m above sea (y {TOP_Y}); within {margin:.0f} m "
        f"of the lap the ground reaches {g_in:.0f} m and the tops {s_in:.0f} m; {sum(area):,} columns in the area",
        slug, detail, "feasibility")


if __name__ == "__main__":
    main()
