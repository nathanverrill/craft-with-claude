"""A fly-through of a real F1 lap: the camera rides the lap at its real pace, in the game.

The path is the circuit's track model (generators/track_model.py, generators/circuits/<slug>/
track_model.json): the racing line inside the built track's measured edges, already checked clear of
every block. F1's data gives only the timing. The fastest lap of a session (pole, for qualifying)
comes from OpenF1 (openf1.org, unofficial, CC BY-NC-SA 4.0: non-commercial use; fetched with the
person's go and cached in gitignored app/out/openf1/). Its car speed, summed over time, is distance
driven; the moments it passes the start line and each numbered corner (MultiViewer's corners,
found on F1's own position trace) are pinned to the same places on the model's racing line, and
the distance between is shared out in proportion. So the camera brakes, turns and accelerates where
the car did, and never leaves the track: it is on the racing line by construction.

    PYTHONPATH=app python3 app/generators/f1_flythrough.py monaco 2026 "Monte Carlo" Qualifying \
        [--driver N] [--view onboard|chase] [--name monaco_pole] [--force]

checks the camera path once more against the world (nothing is written if it would be inside a
block, unless --force), then writes app/out/flythrough/<name>.json and a datapack, flythrough:<name>.

    PYTHONPATH=app python3 app/generators/f1_flythrough.py play monaco_pole [--player NAME] [--from SECONDS]

plays it from this computer, paced by the clock (server lag drops frames, never slows the lap); in
the game, `/execute as <player> run function flythrough:<name>` plays it at the server's tick rate and
`/function flythrough:stop` stops any.
"""
from __future__ import annotations

import argparse
import bisect
import json
import math
import os
import re
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

import openf1  # noqa: E402
from bridge.f1frame import F1Frame  # noqa: E402

TICK = 0.05    # seconds
CHUNK = 100    # ticks per function file, so each tick checks few lines
EYE = 1.62     # a player's eye over their feet
RIDE = 0.4     # the feet over the road's top: the eye is 2 m over the road
AIR = ("air", "cave_air", "void_air", "light")
AIR_END = ("_carpet", "_button", "_torch", "short_grass", "tall_grass", "_flower", "_sapling")
MARGIN = 0.4   # clear air the eye keeps around it, in metres
CIRCUITS = APP / "generators" / "circuits"


def parse_t(s: str) -> float:
    return datetime.fromisoformat(s).timestamp()



def look(frm, to) -> tuple[float, float]:
    """Minecraft yaw and pitch from one point toward another (yaw 0 = south, pitch + = down)."""
    dx, dy, dz = to[0] - frm[0], to[1] - frm[1], to[2] - frm[2]
    yaw = math.degrees(math.atan2(-dx, dz))
    pitch = -math.degrees(math.atan2(dy, math.hypot(dx, dz)))
    return yaw, pitch



def unwrap(angles: list[float]) -> list[float]:
    out = [angles[0]]
    for a in angles[1:]:
        prev = out[-1]
        out.append(a + 360 * round((prev - a) / 360))
    return out



def smooth(values: list[float], k: int) -> list[float]:
    out = []
    for i in range(len(values)):
        lo, hi = max(0, i - k), min(len(values), i + k + 1)
        out.append(sum(values[lo:hi]) / (hi - lo))
    return out



def stretches_of(bad, join: int = 12) -> list[list[int]]:
    """Runs of ticks, those `join` ticks or closer counted as one run."""
    out: list[list[int]] = []
    for i in sorted(bad):
        if out and i - out[-1][-1] <= join:
            out[-1].extend(range(out[-1][-1] + 1, i + 1))
        else:
            out.append([i])
    return out



def block_at(runs: list[tuple[int, int, str]], y: int) -> str:
    return next((b for hi, lo, b in runs if lo <= y <= hi), "air")



def clear_air(block: str) -> bool:
    """Air the camera may be in: walls, fences, bars and glass count as solid here."""
    name = block.split("[")[0]
    return name in AIR or name.endswith(AIR_END)



_WORLD = []


def world():
    """The saved world, read in this process (flushed once first, when the server is up)."""
    if not _WORLD:
        from bridge import worlds
        from bridge.common import connect, load_env
        from bridge.region import World
        os.chdir(APP)
        load_env(Path(".env"))
        try:
            with connect() as rcon:
                rcon.command("save-all flush")
        except Exception:  # noqa: BLE001 - the server is down: the saved world is current
            pass
        _WORLD.append(World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir()))
    return _WORLD[0]


def columns(xz: list[tuple[int, int]], top: int = 330, bottom: int = -60) -> dict[tuple[int, int], list[tuple[int, int, str]]]:
    """Each column's runs (top, bottom, block), read from the saved world."""
    from bridge.commands import column_runs
    w = world()
    out = {}
    for x, z in set(xz):
        runs = []
        for part in column_runs(w.block, x, z, top, bottom):
            q = re.match(r"^(-?\d+)(?:-(-?\d+))? (.+)$", part)
            if q:
                hi = int(q.group(1))
                runs.append((hi, int(q.group(2)) if q.group(2) else hi, q.group(3)))
        out[(x, z)] = runs
    return out


class RacingLine:
    """A circuit's racing line from its track model: (x, y, z) by distance round the lap, where y is
    the road's top block + 1 (a player standing on it)."""

    def __init__(self, slug: str):
        p = CIRCUITS / slug / "track_model.json"
        if not p.exists():
            raise SystemExit(f"{slug} has no track model yet: PYTHONPATH=app python3 app/generators/track_model.py {slug}")
        st = json.loads(p.read_text())["stations"]
        n = len(st)
        centre = [complex(r[0], r[2]) for r in st]
        pts = []
        for k, r in enumerate(st):
            t = centre[(k + 1) % n] - centre[k - 1]
            q = centre[k] + t / abs(t) * 1j * r[4]
            pts.append((q.real, r[1] + 1, q.imag))
        self.pts = pts
        self.s = [0.0]
        for k in range(1, n + 1):
            a, b = pts[k - 1], pts[k % n]
            self.s.append(self.s[-1] + math.hypot(b[0] - a[0], b[2] - a[2]))
        self.length = self.s[-1]

    def at(self, s: float) -> tuple[float, float, float]:
        s %= self.length
        k = max(0, bisect.bisect_right(self.s, s) - 1)
        a, b = self.pts[k % len(self.pts)], self.pts[(k + 1) % len(self.pts)]
        u = (s - self.s[k]) / ((self.s[k + 1] - self.s[k]) or 1)
        return tuple(a[j] + (b[j] - a[j]) * u for j in range(3))

    def s_of(self, x: float, z: float) -> float:
        """Distance round the lap of the racing line's point nearest (x, z)."""
        k = min(range(len(self.pts)), key=lambda k: (self.pts[k][0] - x) ** 2 + (self.pts[k][2] - z) ** 2)
        return self.s[k]


def timing(t0: float, t1: float, loc: list[dict], car: list[dict], frame: F1Frame, line: RacingLine,
           corners: list[dict]) -> tuple:
    """s(t): where on the racing line the car is at time t. Distance driven (car speed summed over time)
    is pinned to the racing line at the start, at each numbered corner (the moment F1's position
    trace passes it) and at the finish, and shared out in proportion between them."""
    ct = [parse_t(c["date"]) for c in car]
    d = [0.0]
    for k in range(1, len(car)):
        d.append(d[-1] + (car[k - 1]["speed"] + car[k]["speed"]) / 2 / 3.6 * (ct[k] - ct[k - 1]))

    def dist(t: float) -> float:
        k = max(0, min(len(ct) - 2, bisect.bisect_right(ct, t) - 1))
        u = (t - ct[k]) / ((ct[k + 1] - ct[k]) or 1)
        return d[k] + (d[k + 1] - d[k]) * u

    anchors = [(t0, 0.0)]
    lt = [parse_t(r["date"]) for r in loc]
    in_lap = [k for k in range(len(loc)) if t0 <= lt[k] <= t1]
    for cnr in corners:
        cx, cy = cnr["trackPosition"]["x"], cnr["trackPosition"]["y"]
        k = min(in_lap, key=lambda k: (loc[k]["x"] - cx) ** 2 + (loc[k]["y"] - cy) ** 2, default=None)
        if k is None:
            continue
        wx, _, wz = frame.to_world(cx, cy, 0)
        anchors.append((lt[k], line.s_of(wx, wz)))
    anchors.append((t1, line.length))
    anchors.sort()
    kept = [anchors[0]]  # keep them in order round the lap: a corner matched out of turn is dropped
    for a in anchors[1:]:
        if a[1] > kept[-1][1] + 5 and a[0] > kept[-1][0]:
            kept.append(a)
    if kept[-1][0] != t1:
        kept[-1] = (t1, line.length)
    at = [a[0] for a in kept]

    def s_of_t(t: float) -> float:
        if t <= t0:
            return (t - t0) * (car[0]["speed"] / 3.6 if car else 0)
        if t >= t1:
            return line.length + (t - t1) * (car[-1]["speed"] / 3.6 if car else 0)
        j = max(0, min(len(kept) - 2, bisect.bisect_right(at, t) - 1))
        (ta, sa), (tb, sb) = kept[j], kept[j + 1]
        da, db = dist(ta), dist(tb)
        u = (dist(t) - da) / ((db - da) or 1)
        return sa + (sb - sa) * u
    return s_of_t, kept


def verify(cams: list[tuple[float, float, float]]) -> tuple[list[int], list[int]]:
    """Frames whose eye (1.62 over the camera) is inside a block, and frames whose eye comes
    within MARGIN of one; points halfway to the next frame are checked too."""
    cells = lambda x, z, m: [(math.floor(x + dx), math.floor(z + dz))  # noqa: E731
                             for dx in (-m, 0, m) for dz in (-m, 0, m)] if m else [(math.floor(x), math.floor(z))]
    probes = []
    for i, p in enumerate(cams):
        q = cams[min(len(cams) - 1, i + 1)]
        for f in (0.0, 0.5):
            probes.append((i, [p[k] + (q[k] - p[k]) * f for k in range(3)]))
    col = columns([c for _, p in probes for c in cells(p[0], p[2], MARGIN)])

    def hit(p, m) -> bool:
        e = math.floor(p[1] + EYE)
        return any(not (c in col and clear_air(block_at(col[c], e)) and clear_air(block_at(col[c], e - 1)))
                   for c in cells(p[0], p[2], m))
    inside = sorted({i for i, p in probes if hit(p, 0)})
    near = sorted({i for i, p in probes if hit(p, MARGIN)} - set(inside))
    return inside, near


def spans(ticks: list[int]) -> str:
    """Tick numbers as lap times: 14.20-14.35 s, 15.00 s."""
    out = []
    for r in stretches_of(ticks):
        a, b = r[0] * TICK, r[-1] * TICK
        out.append(f"{a:.2f} s" if a == b else f"{a:.2f}-{b:.2f} s")
    return ", ".join(out)


def pull_in(cams: list, onboard: list) -> list:
    """A chase camera that would clip a tunnel roof or a corner is drawn in toward the car's own
    (onboard) place, which on_road has cleared, just as far as it must, eased in and out."""
    steps = (0.0, 0.25, 0.5, 0.75, 1.0)
    mix = lambda f: [tuple(c[k] + (o[k] - c[k]) * f for k in range(3)) for c, o in zip(cams, onboard)]  # noqa: E731
    bad = {}
    for f in steps:
        inside, near = verify(mix(f))
        bad[f] = set(inside) | set(near)
    need = [next((f for f in steps if i not in bad[f]), 1.0) for i in range(len(cams))]
    need = [max(need[max(0, i - 8):i + 9]) for i in range(len(need))]  # hold it in a little either side
    need = smooth(need, 4)
    return [tuple(c[k] + (o[k] - c[k]) * f for k in range(3)) for c, o, f in zip(cams, onboard, need)]


FRAMES = APP / "out" / "flythrough"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="circuit folder in generators/circuits, e.g. monaco")
    ap.add_argument("year", type=int)
    ap.add_argument("circuit", help='OpenF1 circuit_short_name, e.g. "Monte Carlo"')
    ap.add_argument("session", help="OpenF1 session_name: Qualifying, Race, Sprint ...")
    ap.add_argument("--driver", type=int, help="driver number (default: the session's fastest lap)")
    ap.add_argument("--view", choices=("onboard", "chase"), default="onboard")
    ap.add_argument("--name", help="function name (default <slug>_<session>)")
    ap.add_argument("--pack", help="datapack folder (default: the active world's datapacks/flythrough)")
    ap.add_argument("--force", action="store_true", help="write it even if the camera is inside a block somewhere")
    args = ap.parse_args()

    sessions = openf1.get("sessions", year=args.year, circuit_short_name=args.circuit, session_name=args.session)
    if not sessions:
        raise SystemExit(f"OpenF1 has no {args.year} {args.session} at {args.circuit}")
    key = sessions[0]["session_key"]
    best = openf1.fastest_laps(key)
    driver = args.driver or min(best, key=lambda d: best[d]["lap_duration"])
    lap = best[driver]
    who = next((d for d in openf1.get("drivers", session_key=key) if d["driver_number"] == driver), {})
    t0 = parse_t(lap["date_start"])
    t1 = t0 + lap["lap_duration"]
    a, b = (datetime.fromisoformat(lap["date_start"]) - timedelta(seconds=3)).isoformat(), \
        (datetime.fromisoformat(lap["date_start"]) + timedelta(seconds=lap["lap_duration"] + 3)).isoformat()
    window = {"date>": a, "date<": b}
    loc = openf1.get("location", _tag="pole", session_key=key, driver_number=driver, **window)
    car = openf1.get("car_data", _tag="pole", session_key=key, driver_number=driver, **window)
    loc = [r for r in loc if r.get("x") is not None and (r["x"], r["y"]) != (0, 0)]
    if len(loc) < 20:
        raise SystemExit("too few positions for that lap")

    frame = F1Frame.load(CIRCUITS / args.slug / "frame.json")
    line = RacingLine(args.slug)
    mv = APP / "out" / "sources" / "multiviewer" / f"{args.slug}.json"
    corners = json.loads(mv.read_text())["corners"] if mv.exists() else []
    s_of_t, anchors = timing(t0, t1, loc, car, frame, line, corners)
    print(f"Timing: {len(anchors) - 2} corners pinned to the racing line ({line.length:.0f} m)")
    car_t = [parse_t(c["date"]) for c in car]

    n = int(round((t1 - t0) / TICK)) + 1

    def at(i: int, ahead: float = 0.0) -> tuple[float, float, float]:
        return line.at(s_of_t(t0 + i * TICK) + ahead)

    cams, targets, info = [], [], []
    for i in range(n):
        t = t0 + i * TICK
        p = at(i)
        v = max(15.0, (s_of_t(t + 0.25) - s_of_t(t - 0.25)) * 2)  # metres a second
        if args.view == "onboard":
            cams.append((p[0], p[1] + RIDE, p[2]))
            q = at(i, max(8.0, v * 0.45))
            targets.append((q[0], q[1] + RIDE + EYE - 0.4, q[2]))
        else:
            c = at(i, -12.0)
            cams.append((c[0], c[1] + 3.5, c[2]))
            q = at(i, max(6.0, v * 0.3))
            targets.append((q[0], q[1] + 1.0, q[2]))
        j = max(0, min(len(car) - 1, bisect.bisect_left(car_t, t)))
        info.append(car[j] if car else {})
    if args.view == "chase":
        cams = pull_in(cams, [(p[0], p[1] + RIDE, p[2]) for p in (at(i) for i in range(n))])
    yaws, pitches = zip(*(look(c, q) for c, q in zip(cams, targets)))
    yaws = smooth(unwrap(list(yaws)), 2)
    pitches = smooth(list(pitches), 3)

    inside, near = verify(cams)
    if near:
        print(f"Close to a block (within {MARGIN} m) at {spans(near)}.")
    if inside:
        print(f"Inside a block at {spans(inside)}.")
        if not args.force:
            raise SystemExit("Nothing written: the camera would go through blocks there (--force to write it anyway).")
    else:
        print("Checked: the camera is never inside a block.")

    name = args.name or f"{args.slug}_{args.session.lower()}"
    if args.pack:
        pack = Path(args.pack)
    else:
        from bridge.common import load_env
        from bridge import worlds
        os.chdir(APP)
        load_env(Path(".env"))
        pack = APP / worlds.SERVER / worlds.level() / "datapacks" / "flythrough"
    fn = pack / "data" / "flythrough" / "function"
    shutil.rmtree(fn / name, ignore_errors=True)
    (fn / name).mkdir(parents=True, exist_ok=True)
    (pack / "pack.mcmeta").write_text('{"pack":{"pack_format":99,"description":"F1 fly-throughs from OpenF1 laps"}}')

    secs = lap["lap_duration"]
    label = f"{who.get('full_name', '#%d' % driver)} · {who.get('team_name', '')} · {args.year} {args.session} · {int(secs // 60)}:{secs % 60:06.3f}"
    sel = f"@a[tag=fly_{name}]"
    chunks = (n + CHUNK - 1) // CHUNK
    for c in range(chunks):
        lines = []
        for i in range(c * CHUNK, min(n, (c + 1) * CHUNK)):
            x, y, z = cams[i]
            lines.append(f"execute if score #t fly matches {i} run tp {sel} {x:.2f} {y:.2f} {z:.2f} {yaws[i]:.1f} {pitches[i]:.1f}")
            if i % 4 == 0 and info[i]:
                d = info[i]
                bar = (f'{{"text":"{d.get("speed", 0)} km/h  gear {d.get("n_gear", 0)}  throttle {d.get("throttle", 0)}%'
                       f'{"  BRAKE" if d.get("brake") else ""}  ·  {i * TICK:5.1f} s","color":"white"}}')
                lines.append(f"execute if score #t fly matches {i} run title {sel} actionbar {bar}")
        (fn / name / f"c{c}.mcfunction").write_text("\n".join(lines) + "\n")
    step = ["scoreboard players add #t fly 1"]
    for c in range(chunks):
        step.append(f"execute if score #t fly matches {c * CHUNK}..{(c + 1) * CHUNK - 1} run function flythrough:{name}/c{c}")
    step.append(f"execute if score #t fly matches ..{n - 1} run schedule function flythrough:{name}/step 1t")
    step.append(f"execute if score #t fly matches {n}.. run function flythrough:{name}/end")
    (fn / name / "step.mcfunction").write_text("\n".join(step) + "\n")
    x, y, z = cams[0]
    (fn / f"{name}.mcfunction").write_text("\n".join([
        "# Play: execute as <player> run function flythrough:" + name,
        "scoreboard objectives add fly dummy",
        f"tag @s add fly_{name}",
        "gamemode spectator @s",
        f"tp @s {x:.2f} {y:.2f} {z:.2f} {yaws[0]:.1f} {pitches[0]:.1f}",
        f'title @s title {{"text":"{args.slug.replace("_", " ").title()}","color":"gold"}}',
        f'title @s subtitle {{"text":"{label}","color":"white"}}',
        "scoreboard players set #t fly -60",  # three seconds on the line first, while chunks load
        f"schedule function flythrough:{name}/step 1t",
    ]) + "\n")
    (fn / name / "end.mcfunction").write_text("\n".join([
        f'title {sel} title {{"text":"{int(secs // 60)}:{secs % 60:06.3f}","color":"gold"}}',
        f'title {sel} subtitle {{"text":"{label}","color":"white"}}',
        f"gamemode creative {sel}",
        f"tag @a remove fly_{name}",
    ]) + "\n")
    names = sorted(d.name for d in fn.iterdir() if d.is_dir())
    (fn / "stop.mcfunction").write_text("\n".join(
        ["scoreboard players set #t fly 999999"]
        + [line for nm in names for line in (f"schedule clear flythrough:{nm}/step",
                                             f"gamemode creative @a[tag=fly_{nm}]", f"tag @a remove fly_{nm}")]) + "\n")
    FRAMES.mkdir(parents=True, exist_ok=True)
    bars = []
    for i in range(n):
        d = info[i]
        bars.append(None if not d or i % 4 else
                    f'{d.get("speed", 0)} km/h  gear {d.get("n_gear", 0)}  throttle {d.get("throttle", 0)}%'
                    f'{"  BRAKE" if d.get("brake") else ""}  ·  {i * TICK:5.1f} s')
    (FRAMES / f"{name}.json").write_text(json.dumps({
        "name": name, "title": args.slug.replace("_", " ").title(), "label": label,
        "time": f"{int(secs // 60)}:{secs % 60:06.3f}", "tick": TICK, "source": "OpenF1 (openf1.org), CC BY-NC-SA 4.0",
        "frames": [[round(c[0], 2), round(c[1], 2), round(c[2], 2), round(yw, 1), round(pt, 1), bar]
                   for c, yw, pt, bar in zip(cams, yaws, pitches, bars)]}))
    print(f"{label}: {n} ticks; wrote flythrough:{name} ({args.view})")
    print(f"Play from this computer, at real speed: PYTHONPATH=app python3 app/generators/f1_flythrough.py play {name}")
    print(f"Or in the game: execute as <player> run function flythrough:{name}   Stop: function flythrough:stop")
    print("Data: OpenF1 (openf1.org), CC BY-NC-SA 4.0, non-commercial.")


def play(argv: list[str]) -> None:
    """Play a written fly-through from this computer over RCON, paced by the clock."""
    import time
    ap = argparse.ArgumentParser(prog="f1_flythrough.py play", description=play.__doc__)
    ap.add_argument("name", help="a fly-through in app/out/flythrough/, e.g. monaco_pole")
    ap.add_argument("--player", help="who watches (default: the player asking, as `bridge` finds them)")
    ap.add_argument("--from", dest="start", type=float, default=0.0, help="start this many seconds into the lap")
    args = ap.parse_args(argv)
    path = FRAMES / f"{args.name}.json"
    if not path.exists():
        raise SystemExit(f"No fly-through {args.name}: write it first (see --help)")
    fly = json.loads(path.read_text())
    frames, tick = fly["frames"], fly["tick"]
    from bridge.common import connect, load_env
    from bridge.where import resolve_player
    os.chdir(APP)
    load_env(Path(".env"))
    with connect() as rcon:
        who = resolve_player(rcon, args.player)
        first = max(0, min(len(frames) - 1, int(round(args.start / tick))))
        x, y, z, yaw, pitch, _ = frames[first]
        rcon.command(f"gamemode spectator {who}")
        rcon.command(f"tp {who} {x} {y} {z} {yaw} {pitch}")
        rcon.command(f'title {who} title {json.dumps({"text": fly["title"], "color": "gold"})}')
        rcon.command(f'title {who} subtitle {json.dumps({"text": fly["label"], "color": "white"})}')
        time.sleep(3)  # on the line first, while the chunks load
        start, last, shown, dropped = time.monotonic(), first - 1, None, 0
        try:
            while True:
                i = first + int((time.monotonic() - start) / tick)
                if i >= len(frames):
                    break
                if i != last:
                    dropped += max(0, i - last - 1)
                    x, y, z, yaw, pitch, _ = frames[i]
                    rcon.command(f"tp {who} {x} {y} {z} {yaw} {pitch}")
                    bar = next((frames[k][5] for k in range(i, max(-1, i - 4), -1) if frames[k][5]), None)
                    if bar and bar != shown:
                        rcon.command(f'title {who} actionbar {json.dumps({"text": bar, "color": "white"})}')
                        shown = bar
                    last = i
                time.sleep(max(0.0, start + (i + 1 - first) * tick - time.monotonic()))
        finally:
            rcon.command(f'title {who} title {json.dumps({"text": fly["time"], "color": "gold"})}')
            rcon.command(f'title {who} subtitle {json.dumps({"text": fly["label"], "color": "white"})}')
            rcon.command(f"gamemode creative {who}")
    print(f"Played {fly['name']} for {who} in real time ({dropped} of {len(frames) - first} frames dropped by server lag).")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "play":
        play(sys.argv[2:])
    else:
        main()
