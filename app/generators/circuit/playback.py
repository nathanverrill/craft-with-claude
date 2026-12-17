"""A real lap played on the built circuit: the car where the real car was, at the real speed,
crossing each sector line at its real time (docs/monaco-circuit-plan.md, "Race telemetry").

    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> build --car <car_data.json> \
        --loc <location.json> --laps <laps.json> --driver 12 [--lap N]
    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> check      # collisions, from the saved world
    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> play [--player NAME] [--view onboard|chase]
        [--speed 1.0] [--from S] [--seconds N]

build: distance along the lap is the speed summed over time, pinned so the car is at each sector line
(where the car's own position was at the sector time) at the exact sector time and back at the line
at the lap time. Across the road: OpenF1's positions mapped by the circuit's F1 registration, their
sideways offset from the centre line smoothed and kept inside the built edges less half the car (in
a tunnel, where the positions have no satellite fix, the racing line). Height from the built road.
Rows at 20 a second -> out/circuit/<slug>/playback.json.

check: every row's car (2 m wide, 1 m tall, eye at 0.9 m) against the world's blocks: what stands
in it, a ceiling lower than 2.5 m, and road under it (one block up or down: the road climbs in steps). Detail in playback_check.json.

play: the player in spectator mode, moved every tick (no blocks or entities placed); the action bar
shows speed, gear, throttle, brake and the lap time. Without a player online it runs the same commands
at the same rate against no one, to test the server keeps up.
Credit: OpenF1 (openf1.org, CC BY-NC-SA 4.0): session and driver in the file.
"""
from __future__ import annotations

import argparse
import bisect
import glob
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(APP), str(APP / "generators")]
from generators.circuit.common import out_dir, say  # noqa: E402
from generators.circuit.f1fit import to_blocks  # noqa: E402
from generators.circuit.strip import Track, interp, interp_c, smooth  # noqa: E402

HZ = 20
CAR_HALF_M = 1.0
EYE_M = 0.9
ROAD = {"smooth_basalt", "polished_basalt", "white_concrete", "nether_wart_block", "yellow_concrete",
        "red_concrete", "white_terracotta", "chiseled_tuff", "black_concrete"}


def ts(d: str) -> float:
    return datetime.fromisoformat(d).timestamp()


def one(pattern: str):
    return json.loads(Path(glob.glob(pattern)[0]).read_text())


def pin(times, dist, marks):
    """Scale integrated distance piecewise so it passes through every (time, station) mark."""
    out = list(dist)
    for (t0, s0), (t1, s1) in zip(marks, marks[1:]):
        d0 = interp_t(times, dist, t0)
        d1 = interp_t(times, dist, t1)
        k = (s1 - s0) / (d1 - d0) if d1 > d0 else 1.0
        for i, t in enumerate(times):
            if t0 <= t <= t1:
                out[i] = s0 + (dist[i] - d0) * k
    return out


def interp_t(xs, ys, x):
    i = bisect.bisect_left(xs, x)
    if i <= 0:
        return ys[0]
    if i >= len(xs):
        return ys[-1]
    a = (x - xs[i - 1]) / (xs[i] - xs[i - 1]) if xs[i] > xs[i - 1] else 0
    return ys[i - 1] + (ys[i] - ys[i - 1]) * a


def nearest_station(tr: Track, p: complex, guess: float, window: int = 60) -> int:
    g = int(round(guess))
    return min((k % tr.n for k in range(g - window, g + window + 1)), key=lambda k: abs(tr.P[k] - p))


def build(tr: Track, a) -> dict:
    f = tr.f
    reg = f.d["f1"]
    laps = [x for x in json.loads(Path(a.laps).read_text()) if x["driver_number"] == a.driver and x.get("lap_duration")]
    lap = min(laps, key=lambda x: x["lap_duration"]) if a.lap is None else next(x for x in laps if x["lap_number"] == a.lap)
    t0, T = ts(lap["date_start"]), lap["lap_duration"]
    s1, s2 = lap["duration_sector_1"], lap["duration_sector_2"]
    car = sorted(one(a.car), key=lambda r: r["date"])
    loc = sorted(one(a.loc), key=lambda r: r["date"])
    ct = [ts(r["date"]) - t0 for r in car]
    lt = [ts(r["date"]) - t0 for r in loc]
    # distance from speed (trapezoid), metres
    dist = [0.0]
    for i in range(1, len(car)):
        dist.append(dist[-1] + (car[i]["speed"] + car[i - 1]["speed"]) / 2 / 3.6 * (ct[i] - ct[i - 1]))
    d0 = interp_t(ct, dist, 0.0)
    dist = [d - d0 for d in dist]
    P = [to_blocks(reg, r["x"], r["y"]) for r in loc]
    px = [p.real for p in P]
    pz = [p.imag for p in P]

    def pos_at(t):
        return complex(interp_t(lt, px, t), interp_t(lt, pz, t))

    raw_s = [d * tr.L / max(dist[-1], 1) for d in dist]
    S1 = nearest_station(tr, pos_at(s1), interp_t(ct, raw_s, s1), 150)
    S2 = nearest_station(tr, pos_at(s1 + s2), interp_t(ct, raw_s, s1 + s2), 150)
    sd = pin(ct, dist, [(0.0, 0.0), (s1, float(S1)), (s1 + s2, float(S2)), (T, tr.L)])
    # sideways offsets, metres, + left
    offs_t, offs = [], []
    for t, p in zip(lt, P):
        if not 0 <= t <= T:
            continue
        s = interp_t(ct, sd, t) % tr.n
        k = nearest_station(tr, p, s, 25)
        offs_t.append(t)
        offs.append(((p - tr.P[k]) * tr.N[k].conjugate()).real * f.scale)
    offs = smooth(offs, 3, closed=False)
    A = tr.t.get("racing")
    rows = []
    n = int(T * HZ) + 1
    for j in range(n):
        t = j / HZ
        s = interp_t(ct, sd, t) % tr.n
        lw, rw = tr.widths(s)
        tun = tr.tunnel(s)
        o = interp(A, s) if (tun and A) else interp_t(offs_t, offs, t)
        o = max(-rw + CAR_HALF_M, min(lw - CAR_HALF_M, o))
        c = interp_c(tr.P, s) + interp_c(tr.N, s) * f.blocks(o)
        y = f.y(interp(tr.t["y_m"], s))
        cd = car[min(len(car) - 1, bisect.bisect_left(ct, t))]
        rows.append([round(t, 2), round(s, 2), round(o, 2), round(c.real, 2), y, round(c.imag, 2), cd["speed"],
                     cd["n_gear"], cd["throttle"], cd["brake"]])
    for j in range(n):  # heading from the path itself
        p, q = rows[max(0, j - 2)], rows[min(n - 1, j + 2)]
        rows[j].append(round(math.degrees(math.atan2(-(q[3] - p[3]), q[5] - p[5])), 1))
    drv = next((d for d in json.loads(Path(a.laps).with_name(f"drivers_session_key-{lap['session_key']}.json").read_text())
                if d["driver_number"] == a.driver), {}) if Path(a.laps).with_name(
                f"drivers_session_key-{lap['session_key']}.json").exists() else {}
    doc = {"source": "OpenF1 (openf1.org), CC BY-NC-SA 4.0", "session_key": lap["session_key"],
           "driver_number": a.driver, "driver": drv.get("full_name"), "team": drv.get("team_name"),
           "lap_number": lap["lap_number"], "lap_time_s": T, "sectors_s": [s1, s2, lap["duration_sector_3"]],
           "sector_stations": [S1, S2], "hz": HZ, "built_from": "track.json (as written; strip checked in the world)",
           "columns": ["t", "s", "offset_m", "x", "y_road", "z", "speed", "gear", "throttle", "brake", "yaw"],
           "rows": rows}
    (out_dir(tr.slug) / "playback.json").write_text(json.dumps(doc, separators=(",", ":")))
    top = max(r[6] for r in rows)
    return {"lap": lap["lap_number"], "lap_time_s": T, "rows": n, "sector_stations": [S1, S2], "top_kmh": top,
            "speed_distance_m": round(dist[min(len(dist) - 1, bisect.bisect_left(ct, T))], 1), "lap_m": tr.L,
            "driver": drv.get("full_name")}


def world():
    os.chdir(APP)
    from bridge.common import load_env
    load_env()
    from bridge.offline import region_dir
    from bridge.region import World
    return World(region_dir())


def check(tr: Track) -> dict:
    doc = json.loads((out_dir(tr.slug) / "playback.json").read_text())
    f = tr.f
    w = world()
    hits, low, offroad = {}, {}, {}
    car_h = round(1.0 / f.vscale)
    head = round(2.5 / f.vscale)
    seen = set()
    for r in doc["rows"]:
        t, s, o, x, y, z = r[:6]
        N = interp_c(tr.N, s)
        for k in range(-round(f.blocks(CAR_HALF_M)), round(f.blocks(CAR_HALF_M)) + 1):
            c = complex(x, z) + N * k
            bx, bz = math.floor(c.real), math.floor(c.imag)
            if (bx, bz) in seen:
                continue
            seen.add((bx, bz))
            # the road climbs in whole blocks: its surface here may be one up or one down
            surf = next((yy for yy in (y + 1, y, y - 1) if w.block(bx, yy, bz).split("[")[0] in ROAD), None)
            if surf is None:
                if k == 0:
                    offroad.setdefault(int(s), w.block(bx, y, bz).split("[")[0])
                surf = y
            for dy in range(1, head + 1):
                b = w.block(bx, surf + dy, bz).split("[")[0]
                if b != "air":
                    (hits if dy <= car_h else low).setdefault(int(s), (b, bx, surf + dy, bz))
                    break
    out = {"rows": len(doc["rows"]), "cells": len(seen), "blocked_stations": len(hits), "low_ceiling_stations": len(low),
           "offroad_stations": len(offroad), "blocked": dict(list(sorted(hits.items()))[:200]),
           "low": dict(list(sorted(low.items()))[:200]), "offroad": dict(list(sorted(offroad.items()))[:200])}
    return out


def play(tr: Track, a) -> dict:
    doc = json.loads((out_dir(tr.slug) / "playback.json").read_text())
    os.chdir(APP)
    from bridge.common import connect, load_env
    load_env()
    rc = connect()
    player = a.player
    if not player:
        names = rc.command("list").split(":", 1)[-1].strip()
        player = names.split(",")[0].strip() if names else ""
    target = player or "nobody_test_playback"
    if player:
        rc.command(f"gamemode spectator {player}")
    rows = [r for r in doc["rows"] if r[1] >= (a.start or 0) or a.start is None]
    if a.seconds:
        rows = rows[: int(a.seconds * HZ)]
    f = tr.f
    eye = f.blocks(EYE_M) - 1.62 + 1   # feet so the eye sits at the driver's
    late, t_start = 0, time.perf_counter()
    for j, r in enumerate(rows):
        t, s, o, x, y, z, v, g, thr, brk, yaw = r
        if a.view == "chase":
            back = f.blocks(12)
            x, z, yy = x + math.sin(math.radians(yaw)) * back, z - math.cos(math.radians(yaw)) * back, y + f.blocks(5)
            pitch = 12
        else:
            yy, pitch = y + eye, 4
        rc.command(f"tp {target} {x:.2f} {yy:.2f} {z:.2f} {yaw:.1f} {pitch}")
        if j % 5 == 0 and player:
            bar = ("|" * (thr // 10)).ljust(10, ".")
            rc.command(f'title {player} actionbar {{"text":"{v} km/h  gear {g}  throttle {bar}  '
                       f'{"BRAKE  " if brk else ""}{int(t // 60)}:{t % 60:06.3f}","color":"yellow"}}')
        due = t_start + (j + 1) / HZ / a.speed
        wait = due - time.perf_counter()
        if wait > 0:
            time.sleep(wait)
        else:
            late += 1
    took = time.perf_counter() - t_start
    if player:
        rc.command(f"title {player} actionbar {{\"text\":\"Lap {doc['lap_time_s']:.3f} - {doc.get('driver') or ''}\"}}")
    return {"player": player or None, "rows": len(rows), "seconds": round(took, 2),
            "planned_s": round(len(rows) / HZ / a.speed, 2), "late_ticks": late}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("slug")
    ap.add_argument("action", choices=["build", "check", "play"])
    ap.add_argument("--car")
    ap.add_argument("--loc")
    ap.add_argument("--laps")
    ap.add_argument("--driver", type=int, default=12)
    ap.add_argument("--lap", type=int)
    ap.add_argument("--player")
    ap.add_argument("--view", default="onboard", choices=["onboard", "chase"])
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--start", type=float)
    ap.add_argument("--seconds", type=float)
    a = ap.parse_args()
    tr = Track(a.slug)
    if a.action == "build":
        r = build(tr, a)
        say(f"playback: lap {r['lap']} ({r['driver']}), {r['lap_time_s']} s, {r['rows']} rows, sectors at s "
            f"{r['sector_stations']}, speed sums to {r['speed_distance_m']} m of {r['lap_m']:.0f}", tr.slug, r, "playback_build")
    elif a.action == "check":
        r = check(tr)
        say(f"playback check: {r['blocked_stations']} stations blocked, {r['low_ceiling_stations']} with a ceiling under 2.5 m, "
            f"{r['offroad_stations']} off the road ({r['cells']:,} cells)", tr.slug, r, "playback_check")
    else:
        r = play(tr, a)
        say(f"played {r['rows']} rows in {r['seconds']} s (planned {r['planned_s']} s), {r['late_ticks']} late ticks, "
            f"player {r['player']}", tr.slug, r, "playback_play")


if __name__ == "__main__":
    main()
