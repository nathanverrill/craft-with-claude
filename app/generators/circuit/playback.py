"""A real lap played on the built circuit: the car where the real car was, at the real speed,
crossing each sector line at its real time (docs/monaco-circuit-plan.md, "Race telemetry").

    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> build --car <car_data.json> \
        --loc <location.json> --laps <laps.json> --driver 12 [--lap N]
    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> check      # collisions, from the saved world
    PYTHONPATH=app python3 app/generators/circuit/playback.py <slug> play [--player NAME] [--view onboard|chase]
        [--speed 1.0] [--start S] [--seconds N] [--entity item_display|armor_stand]

build: distance along the lap is the speed summed over time, pinned so the car is at each sector line
(where the car's own position was at the sector time) at the exact sector time and back at the line
at the lap time. Across the road: OpenF1's positions mapped by the circuit's F1 registration, their
sideways offset from the centre line smoothed and kept inside the built edges less half the car (in
a tunnel, where the positions have no satellite fix, the racing line). Height from the built road.
Rows at 20 a second -> out/circuit/<slug>/playback.json.

check: every row's car (2 m wide, 1 m tall, eye at 0.9 m) against the world's blocks: what stands
in it, a ceiling lower than 2.5 m, and road under it (one block up or down: the road climbs in steps). Detail in playback_check.json.

play: the lap written as a temporary datapack, one function per server tick, so the server keeps the
time and not the network. The player, in spectator mode, spectates an invisible display entity that is
moved every tick (teleport_duration makes the game glide between poses). The chunks along the path are
force-loaded first and released after; the pack, the entity and the force-loads are removed at the end
and the player's game mode put back. The action bar shows speed, gear, throttle, brake and the lap time.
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


def camera_ticks(rows: list, f, view: str, speed: float = 1.0) -> list:
    """One camera pose per server tick: (x, y, z, yaw, pitch, row). Rows are 20 a second of lap time;
    a slower speed spreads them over more ticks, interpolated so slow motion still glides."""
    eye = 1 + f.blocks(EYE_M)       # the road's top face is y + 1; the camera sits at the driver's eye
    back, up = f.blocks(12), f.blocks(5)
    n = max(1, int(round((len(rows) - 1) / speed)) + 1)
    out = []
    for k in range(n):
        u = min(k * speed, len(rows) - 1)
        i = min(int(u), len(rows) - 2) if len(rows) > 1 else 0
        a = u - i
        r0, r1 = rows[i], rows[min(i + 1, len(rows) - 1)]
        x, y, z = (r0[c] + (r1[c] - r0[c]) * a for c in (3, 4, 5))
        dy = (r1[10] - r0[10] + 180) % 360 - 180
        yaw = r0[10] + dy * a
        if view == "chase":
            x, z = x + math.sin(math.radians(yaw)) * back, z - math.cos(math.radians(yaw)) * back
            y, pitch = y + eye + up, 12
        else:
            y, pitch = y + eye, 4
        out.append((x, y, z, yaw, pitch, r0 if a < 0.5 else r1))
    return out


def path_chunks(ticks: list, radius: int = 1) -> list:
    """The chunks the camera passes through, and those within `radius` chunks of them, in lap order."""
    seen, out = set(), []
    for x, _, z, *_ in ticks:
        cx, cz = math.floor(x) >> 4, math.floor(z) >> 4
        for dx in range(-radius, radius + 1):
            for dz in range(-radius, radius + 1):
                c = (cx + dx, cz + dz)
                if c not in seen:
                    seen.add(c)
                    out.append(c)
    return out


def lap_pack(ticks: list, player: str, tag: str = "pb_cam", entity: str = "item_display") -> dict:
    """The lap as a datapack: {path inside the pack: text}. playback:start summons the camera and
    starts tick 0; each tick moves it and schedules the next one tick later, so the server, not the
    network, keeps the time. playback:load / unload force-load the chunks along the path."""
    sel = f"@e[type={entity},tag={tag}]"
    one = f"@e[type={entity},tag={tag},limit=1]"   # spectate takes a single entity
    fn = "data/playback/function/"
    files = {"pack.mcmeta": '{"pack":{"pack_format":99,"description":"temporary lap playback"}}'}
    x0, y0, z0, yaw0, p0, _ = ticks[0]
    extra = "teleport_duration:2" if entity.endswith("_display") else "Invisible:1b,Marker:1b"
    files[fn + "start.mcfunction"] = "\n".join([
        f"kill {sel}",
        f"summon {entity} {x0:.2f} {y0:.2f} {z0:.2f} {{Tags:[\"{tag}\"],NoGravity:1b,{extra}}}",
        f"tp {sel} {x0:.2f} {y0:.2f} {z0:.2f} {yaw0:.1f} {p0}",
        f"gamemode spectator {player}",
        f"tp {player} {x0:.2f} {y0:.2f} {z0:.2f} {yaw0:.1f} {p0}",
        f"spectate {one} {player}",
        "execute store result storage playback:lap start long 1 run time query gametime",
        "schedule function playback:t/0 1t",
    ]) + "\n"
    for k, (x, y, z, yaw, pitch, r) in enumerate(ticks):
        lines = [f"tp {sel} {x:.2f} {y:.2f} {z:.2f} {yaw:.1f} {pitch}"]
        if k % 5 == 0:
            t, v, g, thr, brk = r[0], r[6], r[7], r[8], r[9]
            bar = ("|" * (thr // 10)).ljust(10, ".")
            lines.append(f'title {player} actionbar {{"text":"{v} km/h  gear {g}  throttle {bar}  '
                         f'{"BRAKE  " if brk else ""}{int(t // 60)}:{t % 60:06.3f}","color":"yellow"}}')
        lines.append(f"schedule function playback:{'t/' + str(k + 1) if k + 1 < len(ticks) else 'end'} 1t")
        files[f"{fn}t/{k}.mcfunction"] = "\n".join(lines) + "\n"
    files[fn + "end.mcfunction"] = (f"execute as {player} run spectate\nkill {sel}\n"
                                    "execute store result storage playback:lap end long 1 run time query gametime\n")
    chunks = path_chunks(ticks)
    files[fn + "load.mcfunction"] = "\n".join(f"forceload add {cx * 16} {cz * 16}" for cx, cz in chunks) + "\n"
    files[fn + "unload.mcfunction"] = "forceload remove all\n"
    return files


def play(tr: Track, a) -> dict:
    doc = json.loads((out_dir(tr.slug) / "playback.json").read_text())
    os.chdir(APP)
    import shutil
    from bridge import worlds
    from bridge.common import connect, load_env
    load_env()
    rc = connect()
    player = a.player
    if not player:
        names = rc.command("list").split(":", 1)[-1].strip()
        player = names.split(",")[0].strip() if names else ""
    if not player:
        raise SystemExit("playback: nobody online to watch")
    rows = [r for r in doc["rows"] if a.start is None or r[1] >= a.start]
    if a.seconds:
        rows = rows[: int(a.seconds * HZ)]
    ticks = camera_ticks(rows, tr.f, a.view, a.speed)
    mode = rc.command(f"data get entity {player} playerGameType").rsplit(":", 1)[-1].strip()
    mode = {"0": "survival", "1": "creative", "2": "adventure", "3": "spectator"}.get(mode, "creative")
    pack = Path(worlds.pack_dir()).with_name("tmp_playback")
    shutil.rmtree(pack, ignore_errors=True)
    for rel, text in lap_pack(ticks, player, entity=a.entity).items():
        (pack / rel).parent.mkdir(parents=True, exist_ok=True)
        (pack / rel).write_text(text)
    chunks = len(path_chunks(ticks))

    def reload():   # a reload can take 20 s on a busy server: longer than a command's usual wait
        old = rc.sock.gettimeout()
        rc.sock.settimeout(90)
        try:
            rc.command("reload")
        finally:
            rc.sock.settimeout(old)

    try:
        reload()
        for _ in range(40):   # the reload finishes in the background
            time.sleep(0.5)
            if "unknown" not in rc.command("function playback:load").lower():
                break
        rc.command(f'title {player} actionbar {{"text":"Loading the track ({chunks} chunks)...","color":"yellow"}}')
        time.sleep(a.preload)
        # finish the chunks' one-time work (lighting, upgrades after offline writes) and write it out
        # before the camera moves, so none of it lands mid-lap
        old_t = rc.sock.gettimeout()
        rc.sock.settimeout(120)
        try:
            rc.command("save-all flush")
        finally:
            rc.sock.settimeout(old_t)
        time.sleep(2)
        t_start = time.perf_counter()
        rc.command("function playback:start")
        mspt = []   # the server's slowest tick in each 5 s window during the lap
        end_at = t_start + len(ticks) / HZ + 1.5
        while time.perf_counter() < end_at:
            time.sleep(min(5, max(0, end_at - time.perf_counter())))
            line = rc.command("mspt").splitlines()[-1]
            parts = [p.split("/") for p in line.replace("§a", "").replace("§c", "").replace("§e", "").replace("§7", "").split(",")]
            try:
                mspt.append(float(parts[0][2].strip()))
            except (IndexError, ValueError):
                pass
        took = time.perf_counter() - t_start - 1.5
        g = [rc.command(f"data get storage playback:lap {k}").rsplit(":", 1)[-1].strip().rstrip("L") for k in ("start", "end")]
        game_ticks = int(g[1]) - int(g[0]) if all(x.isdigit() for x in g) else None
        rc.command(f"title {player} actionbar {{\"text\":\"Lap {doc['lap_time_s']:.3f} - {doc.get('driver') or ''}\"}}")
    finally:
        rc.command("function playback:end")
        rc.command("function playback:unload")
        rc.command(f"gamemode {mode} {player}")
        shutil.rmtree(pack, ignore_errors=True)
        reload()
    return {"player": player, "ticks": len(ticks), "seconds": round(took, 2), "game_ticks_taken": game_ticks,
            "planned_s": round(len(ticks) / HZ, 2), "chunks_forceloaded": chunks, "view": a.view,
            "entity": a.entity, "mode_restored": mode,
            "max_tick_ms_per_5s": mspt}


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
    ap.add_argument("--entity", default="item_display", choices=["item_display", "armor_stand"])
    ap.add_argument("--preload", type=float, default=8.0, help="seconds to let the forced chunks load")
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
        say(f"played {r['ticks']} ticks from the server ({r['game_ticks_taken']} game ticks) in {r['seconds']} s (planned {r['planned_s']} s), "
            f"{r['chunks_forceloaded']} chunks force-loaded, player {r['player']}", tr.slug, r, "playback_play")


if __name__ == "__main__":
    main()
