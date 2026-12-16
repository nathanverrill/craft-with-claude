"""A simulation pack for each circuit: everything known about the lap, on our built line.

Distances (s) are metres along our built centre line in the race direction, from F1's control
(finish) line, so s matches F1's own timing. Read it with bridge/simtrack.py.

    app/out/sim/<slug>/track.csv    every metre: s, x, z, y (world blocks; y is the race surface
                                    read from the saved world), heading, curvature, widths (TUMFTM,
                                    where it covers the circuit), F1's line offset, and from the
                                    fastest laps: speed, throttle, brake, gear, rpm (median of cars)
    app/out/sim/<slug>/track.json   the lap's facts: corners (numbers, from MultiViewer), marshal
                                    light panels and sectors, timing lines, pit lane path, entry,
                                    exit and pit loss, the FIA figures (official length, sector
                                    lengths, speed trap, overtake and straight-mode zones), and
                                    every source with its licence

Sources: our build (generators/circuits, the world), OpenF1 (CC BY-NC-SA 4.0), MultiViewer's
circuit data (unofficial), TUMFTM racetrack-database (LGPL-3.0), FIA circuit maps (read for
figures only). The pack is gitignored, for non-commercial use.

Run from the repo root: PYTHONPATH=app python3 app/generators/sim_pack.py [slug ...]
"""
from __future__ import annotations

import bisect
import csv
import json
import math
import os
import re
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

from bridge.f1frame import F1Frame  # noqa: E402
from f1_timing_lines import built_line  # noqa: E402
from openf1_align import CIRCUITS, OUT as F1OUT, Grid, load_traces  # noqa: E402
import track_sources as TS  # noqa: E402

SIM = APP / "out" / "sim"
SRC = APP / "out" / "sources"
REF = F1OUT / "reference"
Y_EVERY = 4            # metres between world height reads
OPEN = {"air", "cave_air", "void_air", "water", "lava", "short_grass", "tall_grass", "iron_bars", "light", "snow",
        "vine", "torch", "lantern", "chain", "ladder"}
OPEN_END = ("_wall", "_fence", "_pane", "_carpet", "_button", "_torch", "_lantern", "_sign", "rail", "_banner",
            "_flower", "_sapling", "_bars")


def is_open(block):
    name = block.split("[")[0]
    return name in OPEN or name.endswith(OPEN_END)


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def surfaces(col_line):
    """Tops of solid runs in a `bridge column` line: candidate race-surface heights."""
    out, above_open = [], True
    for part in col_line.split(": ", 1)[1].split("; "):
        m = re.match(r"^(-?\d+)(?:-(-?\d+))? (.+)$", part)
        if not m:
            continue
        hi, block = int(m.group(1)), m.group(3)
        lo = int(m.group(2)) if m.group(2) else hi
        open_ = is_open(block)
        if not open_ and above_open:
            out.append(hi)
        above_open = open_
        _ = lo
    return out


def world_heights(pts, expect):
    """Race surface y at each point: of the solid tops in each column, the one nearest the last
    chosen (the track is continuous), the first chosen nearest F1's height; columns read in batches."""
    cands = []
    for k in range(0, len(pts), 150):
        batch = pts[k:k + 150]
        args = [str(v) for p in batch for v in (math.floor(p.real), math.floor(p.imag))]
        r = subprocess.run([sys.executable, "-m", "bridge", "column", *args, "--top", "330", "--bottom", "-60"],
                           cwd=APP.parent, capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(APP)})
        cands += [surfaces(ln) for ln in r.stdout.splitlines() if re.match(r"^-?\d+ -?\d+: ", ln)]
    start = next((i for i, c in enumerate(cands) if c), None)
    if start is None:
        return [None] * len(pts)
    e0 = expect[start]
    prev = min(cands[start], key=lambda y: abs(y - e0)) if e0 is not None else cands[start][0]
    ys = [None] * len(pts)
    for step in range(len(pts)):                     # once round the lap from the first known column
        i = (start + step) % len(pts)
        if cands[i]:
            e = expect[i]
            prev = min(cands[i], key=lambda y: abs(y - prev) + (0.2 * abs(y - e) if e is not None else 0))
            ys[i] = prev
    return ys


def interp_series(n, known):
    """Fill a per-metre series from {s: value} by linear interpolation round the lap."""
    ks = sorted(known)
    if not ks:
        return [None] * n
    out = []
    for s in range(n):
        j = bisect.bisect_left(ks, s)
        a = ks[j - 1] if j > 0 else ks[-1] - n
        b = ks[j] if j < len(ks) else ks[0] + n
        va, vb = known[a % n], known[b % n]
        u = (s - a) / (b - a) if b != a else 0
        out.append(va + (vb - va) * u)
    return out


def car_profile(slug, ff, line, g, zero):
    """Median speed, throttle, brake, gear and rpm per metre from the newest race's cached laps."""
    f = json.loads((CIRCUITS / slug / "frame.json").read_text())
    sessions = sorted(f["f1_frame"]["fitted_from_sessions"], reverse=True)
    n = len(line)
    bins = {k: {} for k in ("speed", "throttle", "brake", "n_gear", "rpm")}
    cars = 0
    for s in sessions:
        cds = list(F1OUT.glob(f"car_data_*session_key-{s}.json"))
        if not cds:
            continue
        locs = {}
        for _, d, rows in load_traces([s]):
            locs[d] = rows
        for fp in cds:
            data = json.loads(fp.read_text())
            if len(data) < 50:
                continue
            d = data[0]["driver_number"]
            rows = locs.get(d)
            if not rows:
                continue
            lt = [ts(r["date"]) for r in rows]
            cars += 1
            for c in data:
                t = ts(c["date"])
                j = bisect.bisect_left(lt, t)
                if j <= 0 or j >= len(rows):
                    continue
                a, b = rows[j - 1], rows[j]
                u = (t - lt[j - 1]).total_seconds() / max(1e-6, (lt[j] - lt[j - 1]).total_seconds())
                x, _, z = ff.to_world(a["x"] + (b["x"] - a["x"]) * u, a["y"] + (b["y"] - a["y"]) * u)
                dist, i = g.nearest(complex(x, z))
                if dist > 25:
                    continue
                si = (i - zero) % n
                for k in bins:
                    if c.get(k) is not None:
                        bins[k].setdefault(si, []).append(c[k])
        if len(bins["speed"]) > n // 2:
            break                                         # enough from the newest race
    out = {}
    for k, b in bins.items():
        known = {s: statistics.median(v) for s, v in b.items()}
        out[k] = interp_series(n, known) if len(known) > n // 20 else [None] * n
    return out, cars


def place(points, g, zero, n):
    return [((g.nearest(p)[1] - zero) % n, g.nearest(p)[0]) for p in points]


def main(slugs):
    fia = json.loads((SRC / "fia" / "circuit_data.json").read_text()) if (SRC / "fia" / "circuit_data.json").exists() else {}
    done = []
    for slug in slugs:
        frame = json.loads((CIRCUITS / slug / "frame.json").read_text())
        ff = F1Frame.from_dict(frame["f1_frame"]) if "f1_frame" in frame else None
        line = built_line(slug)
        n = len(line)
        g = Grid(line)
        timing = json.loads((REF / f"{slug}.timing.json").read_text()) if (REF / f"{slug}.timing.json").exists() else {}
        zero = timing.get("control", {}).get("lap_m_on_ours", 0)
        L = [line[(zero + s) % n] for s in range(n)]              # s = 0 at F1's control line
        gl = Grid(L)
        head = [math.degrees(math.atan2((L[(s + 1) % n] - L[s - 1]).imag, (L[(s + 1) % n] - L[s - 1]).real)) for s in range(n)]
        curv = []
        for s in range(n):
            d = (head[(s + 2) % n] - head[s - 2] + 180) % 360 - 180
            curv.append(round(math.radians(d) / 4, 5))          # 1/m, + turning right on the map (x east, z south)
        # expected heights from F1's line (keeps bridges and tunnels apart), then the world's surface
        expect = [None] * n
        refcsv = REF / f"{slug}.line.csv"
        if refcsv.exists():
            rl = [(complex(float(r["x"]), float(r["z"])), float(r["y"])) for r in csv.DictReader(open(refcsv))]
            gr = Grid([p for p, _ in rl])
            expect = [rl[gr.nearest(p)[1]][1] for p in L]
        idx = list(range(0, n, Y_EVERY))
        ys = world_heights([L[s] for s in idx], [expect[s] for s in idx])
        y = interp_series(n, {s: v for s, v in zip(idx, ys) if v is not None})
        # widths from TUMFTM where it covers the circuit
        wl = wr = [None] * n
        tum, extra = TS.src_tum(slug, line, g)
        if tum:
            gt = Grid(tum)
            wl, wr = [], []
            for p in L:
                d, j = gt.nearest(p)
                w = extra["widths_m"][j]
                ok = d < 6
                wr.append(round(w[0], 2) if ok else None)
                wl.append(round(w[1], 2) if ok else None)
        comp = SRC / "compare" / f"{slug}.json"
        f1off = [None] * n
        if comp.exists():
            o = json.loads(comp.read_text())["offsets"].get("f1")
            if o and len(o) == n:
                f1off = [o[(zero + s) % n] for s in range(n)]
        prof, cars = car_profile(slug, ff, line, g, zero) if ff else ({}, 0)
        out = SIM / slug
        out.mkdir(parents=True, exist_ok=True)
        cols = ["s", "x", "z", "y", "heading_deg", "curvature", "width_left_m", "width_right_m", "f1_line_offset_m",
                "speed_kmh", "throttle", "brake", "gear", "rpm"]
        with open(out / "track.csv", "w") as fh:
            fh.write(",".join(cols) + "\n")
            for s in range(n):
                row = [s, round(L[s].real, 2), round(L[s].imag, 2), None if y[s] is None else round(y[s], 1),
                       round(head[s], 2), curv[s], wl[s], wr[s], f1off[s]]
                for k in ("speed", "throttle", "brake", "n_gear", "rpm"):
                    v = (prof.get(k) or [None] * n)[s]
                    row.append(None if v is None else round(v, 1))
                fh.write(",".join("" if v is None else str(v) for v in row) + "\n")
        facts = {"slug": slug, "lap_m": n, "s_origin": "F1 control (finish) line" if timing else "our lap's first point",
                 "units": "world blocks (1 block = 1 m); +x east, +z south; y = block height",
                 "fastest_laps_cars": cars}
        mv = SRC / "multiviewer" / f"{slug}.json"
        if mv.exists() and ff:
            d = json.loads(mv.read_text())
            for key, name in (("corners", "corners"), ("marshalLights", "marshal_lights"), ("marshalSectors", "marshal_sectors")):
                items = []
                for c in d.get(key, []):
                    x, _, z = ff.to_world(c["trackPosition"]["x"], c["trackPosition"]["y"])
                    s, dist = place([complex(x, z)], gl, 0, n)[0]
                    items.append({"number": c.get("number"), "letter": c.get("letter") or None, "s": s,
                                  "xz": [round(x, 1), round(z, 1)], "off_line_m": round(dist, 1)})
                facts[name] = sorted(items, key=lambda c: c["s"])
            facts["pit_loss_s"] = d.get("pitLoss")
        if timing:
            facts["timing_lines"] = {k: {"s": (v["lap_m_on_ours"] - zero) % n, "xz": v["world_xz"], "cars": v["cars"],
                                         "spread_m": v["spread_m"]} for k, v in timing.items() if k in ("control", "sector1", "sector2")}
        pit = REF / f"{slug}.pit.json"
        if pit.exists():
            p = json.loads(pit.read_text())
            facts["pit_lane"] = {"entry_s": (p["leaves_lap_at_our_m"] - zero) % n, "exit_s": (p["rejoins_lap_at_our_m"] - zero) % n,
                                 "length_m": p["length_m"], "path_xz": p["path_xz"], "cars": p["cars"],
                                 "our_pit_lane_offset_m": p.get("our_pit_offset_m")}
        if slug in fia:
            facts["fia"] = fia[slug]
        facts["sources"] = {
            "centre_line": "our build (OpenStreetMap, corrected where noted in app/builds/<slug>/reroute.json)",
            "heights": "the saved world, read with bridge column",
            "f1_positions_and_car_data": "OpenF1, openf1.org, CC BY-NC-SA 4.0",
            "corners_marshals_pit_loss": "MultiViewer circuit data (api.multiviewer.app), unofficial",
            "widths": "TUMFTM racetrack-database, LGPL-3.0" if tum else None,
            "fia": "FIA circuit maps (fia.com documents), figures only"}
        (out / "track.json").write_text(json.dumps(facts, indent=1))
        done.append(f"{slug} {n} m" + (f", {cars} cars" if cars else "") + (", widths" if tum else ""))
    print(f"{len(done)} sim packs in app/out/sim: " + "; ".join(done))


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(p.parent.name for p in CIRCUITS.glob("*/frame.json")))
