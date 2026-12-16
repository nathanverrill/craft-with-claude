"""A fly-through of a real F1 lap: the camera rides the lap at its real speed, in the game.

The fastest lap of a session (pole, for qualifying) comes from OpenF1 (openf1.org, unofficial,
CC BY-NC-SA 4.0: non-commercial use, credit openf1.org; fetched with the person's go and cached in
gitignored app/out/openf1/). Its positions go into world blocks through the circuit's f1_frame
(bridge/f1frame.py), are interpolated to one point per game tick (Catmull-Rom in time), and become a
datapack: one `tp` per tick for whoever plays it, in spectator mode, with speed, gear, throttle and
brake on the action bar.

    PYTHONPATH=app python3 app/generators/f1_flythrough.py monaco 2026 "Monte Carlo" Qualifying
        [--driver N] [--view onboard|chase] [--name monaco_pole]

Then, in the game (or with `bridge cmd`):

    /execute as <player> run function flythrough:<name>          # play it
    /function flythrough:stop                                      # stop it

F1 positions are F1's reference path placed by progress round the lap, not the car's own line,
so the camera follows the track at the car's real pace rather than its exact racing line.
"""
from __future__ import annotations

import argparse
import bisect
import math
import os
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

import openf1  # noqa: E402
from bridge.f1frame import F1Frame  # noqa: E402

TICK = 0.05  # seconds
CHUNK = 100  # ticks per function file, so each tick checks few lines


def parse_t(s: str) -> float:
    return datetime.fromisoformat(s).timestamp()


def catmull(p0, p1, p2, p3, u):
    u2, u3 = u * u, u * u * u
    return tuple(0.5 * (2 * b + (-a + c) * u + (2 * a - 5 * b + 4 * c - d) * u2 + (-a + 3 * b - 3 * c + d) * u3)
                 for a, b, c, d in zip(p0, p1, p2, p3))


class Path3:
    """Positions over time, interpolated smoothly between samples."""

    def __init__(self, times: list[float], points: list[tuple[float, float, float]]):
        self.t, self.p = times, points

    def at(self, t: float) -> tuple[float, float, float]:
        i = max(1, min(len(self.t) - 3, bisect.bisect_right(self.t, t) - 1))
        t1, t2 = self.t[i], self.t[i + 1]
        u = 0.0 if t2 == t1 else max(0.0, min(1.0, (t - t1) / (t2 - t1)))
        return catmull(self.p[i - 1], self.p[i], self.p[i + 1], self.p[i + 2], u)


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


CLEAR = 4      # open blocks a camera needs over the road (the eye is in the third)
REACH = 2.5    # how far the road's top may be from F1's height
ROOF = 14      # the tallest covered space that still counts as a road (a tunnel)
SIDE = 30      # how far sideways to look for the road where F1's line runs into a building or a wall
OPEN = ("air", "cave_air", "void_air", "light", "water", "barrier", "structure_void")
OPEN_END = ("_carpet", "_button", "_torch", "_sign", "_banner", "rail", "_pressure_plate", "_flower",
            "_sapling", "_bars", "_pane", "_fence", "_wall", "_lantern", "short_grass", "tall_grass")


def is_open(block: str) -> bool:
    name = block.split("[")[0]
    return name in OPEN or name.endswith(OPEN_END)


def columns(xz: list[tuple[int, int]]) -> dict[tuple[int, int], list[tuple[int, int, str]]]:
    """Each column's runs (top, bottom, block), read from the saved world with `bridge column`."""
    import re
    import subprocess
    out = {}
    todo = sorted(set(xz))
    for k in range(0, len(todo), 400):
        batch = todo[k:k + 400]
        r = subprocess.run([sys.executable, "-m", "bridge", "column", *[str(v) for c in batch for v in c],
                            "--top", "330", "--bottom", "-60"], cwd=APP.parent, capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": str(APP)})
        if r.returncode:
            raise SystemExit("bridge column failed: " + r.stderr.strip().splitlines()[-1])
        for ln in r.stdout.splitlines():
            m = re.match(r"^(-?\d+) (-?\d+): (.*)$", ln)
            if not m:
                continue
            runs = []
            for part in m.group(3).split("; "):
                q = re.match(r"^(-?\d+)(?:-(-?\d+))? (.+)$", part)
                if q:
                    hi = int(q.group(1))
                    runs.append((hi, int(q.group(2)) if q.group(2) else hi, q.group(3)))
            out[(int(m.group(1)), int(m.group(2)))] = runs
    return out


def road_top(runs: list[tuple[int, int, str]], h: float) -> int | None:
    """The y of the solid top nearest height h with CLEAR open blocks over it, or None. Under cover
    the space must be road-like, no taller than ROOF: a tall hollow under the land is not a tunnel."""
    best, open_above, covered = None, 10 ** 6, False  # the column's top is open sky
    for hi, lo, block in runs:  # from the top down
        if is_open(block):
            open_above += hi - lo + 1
            continue
        if open_above >= CLEAR and abs(hi + 1 - h) <= REACH and not (covered and open_above > ROOF) \
                and (best is None or abs(hi + 1 - h) < abs(best + 1 - h)):
            best = hi
        open_above, covered = 0, True
    return best


TRACK_SHARE = 0.03  # a surface under this share of F1's line is not the track (pavement, grass, an island)
RAMP = 10      # ticks over which a sideways shift eases in before a blocked stretch and out after it
JOIN = 12      # blocked stretches this close (in ticks) are one stretch


def stretches_of(bad) -> list[list[int]]:
    """Runs of blocked ticks, those JOIN ticks or closer counted as one run."""
    out: list[list[int]] = []
    for i in sorted(bad):
        if out and i - out[-1][-1] <= JOIN:
            out[-1].extend(range(out[-1][-1] + 1, i + 1))
        else:
            out.append([i])
    return out


def ease(side: list[float], bad: set[int]) -> list[float]:
    """Sideways shifts that hold through each blocked stretch (smoothed within it, never pulled back
    toward F1's line by the open road around it) and ease in and out over RAMP ticks at its ends."""
    n = len(side)
    out = [0.0] * n
    for s in stretches_of(bad):
        a, b = s[0], s[-1]
        known = {i: side[i] for i in s if side[i]}
        if not known:
            continue
        ks = sorted(known)
        inner = []
        for i in range(a, b + 1):  # the nearest found shift, for ticks in the stretch that found none
            j = bisect.bisect_left(ks, i)
            k = min((ks[x] for x in (j - 1, j) if 0 <= x < len(ks)), key=lambda k: abs(k - i))
            inner.append(known[k])
        inner = smooth(inner, 4)
        for i in range(a, b + 1):
            out[i] = inner[i - a]
        for d in range(1, RAMP + 1):
            w = 1 - d / (RAMP + 1)
            if a - d >= 0 and abs(inner[0] * w) > abs(out[a - d]):
                out[a - d] = inner[0] * w
            if b + d < n and abs(inner[-1] * w) > abs(out[b + d]):
                out[b + d] = inner[-1] * w
    return out


def on_road(pts: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    """F1's positions put on the built road: where a point's column has no open track surface near
    F1's height (the line runs through a wall or a building, as in Monaco's tunnel, or across a
    pavement or island beside the track, as at Monaco's Casino Square), it moves sideways to the
    nearest column that has one; then the side shifts and the heights are smoothed. Each returned
    point stands on the road's top (y = top block + 1)."""
    n = len(pts)
    head = []
    for i in range(n):
        a, b = pts[max(0, i - 2)], pts[min(n - 1, i + 2)]
        dx, dz = b[0] - a[0], b[2] - a[2]
        d = math.hypot(dx, dz) or 1.0
        head.append((dx / d, dz / d))
    cell = lambda x, z: (math.floor(x), math.floor(z))  # noqa: E731
    col = columns([cell(p[0], p[2]) for p in pts])
    side, top = [0.0] * n, [None] * n

    def surface(c: tuple[int, int], h: float) -> str | None:
        y = road_top(col.get(c, []), h)
        return None if y is None else block_at(col[c], y).split("[")[0]

    # The track's own materials (asphalt, its lines, kerbs): what most of F1's line stands on.
    counts: dict[str, int] = {}
    for p in pts:
        b = surface(cell(p[0], p[2]), p[1])
        if b:
            counts[b] = counts.get(b, 0) + 1
    track = {b for b, k in counts.items() if k >= TRACK_SHARE * n}
    print("Track surface: " + ", ".join(sorted(track)))
    bad = [i for i, p in enumerate(pts) if surface(cell(p[0], p[2]), p[1]) not in track]
    if bad:
        offs = [o for k in range(1, SIDE + 1) for o in (k, -k)]
        col.update(columns([cell(pts[i][0] - head[i][1] * o, pts[i][2] + head[i][0] * o) for i in bad for o in offs]))

        def ok(i: int, o: int) -> bool:
            return surface(cell(pts[i][0] - head[i][1] * o, pts[i][2] + head[i][0] * o), pts[i][1]) in track

        def shift(i: int, step: int) -> tuple[int, int] | None:
            """The nearest track on one side, then toward its middle (of a tunnel, say), at most 6 m
            in; and how wide the track found is."""
            first = next((o for o in range(step, step * (SIDE + 1), step) if ok(i, o)), None)
            if first is None:
                return None
            far = first
            while abs(far + step) <= SIDE and ok(i, far + step):
                far += step
            return first + step * min(6, abs(far - first) // 2), abs(far - first) + 1

        # One side for each off-track stretch: with track on both sides (an island, a divided road),
        # taking the nearer side frame by frame flips the camera across the island.
        is_bad = set(bad)
        for stretch in stretches_of(bad):
            stretch = [i for i in stretch if i in is_bad]  # the frames between are on the track already
            # the near side, unless the far one is the wider road: a race track is wider than the
            # service road or pavement strip beside it
            found = {step: [shift(i, step) for i in stretch] for step in (1, -1)}
            cost = {step: sum(SIDE * 2 if f is None else abs(f[0]) - 2 * min(f[1], 12) for f in v)
                    for step, v in found.items()}
            step = min(cost, key=cost.get)
            for i, f in zip(stretch, found[step]):
                side[i] = f[0] if f else 0
    side = ease(side, set(bad))
    moved = [(p[0] - head[i][1] * side[i], p[1], p[2] + head[i][0] * side[i]) for i, p in enumerate(pts)]
    col.update(columns([cell(p[0], p[2]) for p in moved]))
    for i, p in enumerate(moved):
        y = road_top(col.get(cell(p[0], p[2]), []), p[1])
        top[i] = None if y is None else y + 1
    known = [i for i in range(n) if top[i] is not None]
    if not known:
        return moved
    ys = []
    for i in range(n):  # unknown heights from their neighbours, else F1's
        j = bisect.bisect_left(known, i)
        a, b = known[max(0, j - 1)], known[min(len(known) - 1, j)]
        ya, yb = top[a], top[b]
        ys.append(float(ya if a == b else ya + (yb - ya) * (i - a) / (b - a)) if abs(a - i) < 40 or abs(b - i) < 40
                  else moved[i][1])
    ys = smooth(ys, 4)
    still = sum(1 for i, p in enumerate(moved) if top[i] is None)
    print(f"Road: {len(bad)} of {n} points were off the open road (up to {max(map(abs, side)):.1f} m sideways); "
          f"{still} without a road under them, heights taken from their neighbours.")
    return clear_eye([(p[0], ys[i], p[2]) for i, p in enumerate(moved)], head)


def block_at(runs: list[tuple[int, int, str]], y: int) -> str:
    return next((b for hi, lo, b in runs if lo <= y <= hi), "air")


AIR = ("air", "cave_air", "void_air", "light")
AIR_END = ("_carpet", "_button", "_torch", "short_grass", "tall_grass", "_flower", "_sapling")
MARGIN = 0.4   # clear air the eye keeps around it, in metres


def clear_air(block: str) -> bool:
    """Air the camera may be in: walls, fences, bars and glass count as solid here."""
    name = block.split("[")[0]
    return name in AIR or name.endswith(AIR_END)


def clear_eye(pts: list[tuple[float, float, float]], head: list[tuple[float, float]], rounds: int = 8):
    """Last pass: where the onboard eye would be in or within MARGIN of a block (a tunnel wall on a
    bend, a barrier or catch-fence on a kerb), nudge the point sideways, up to 8 m, to clear air.
    Points halfway between ticks are checked too."""
    cells = lambda x, z: [(math.floor(x + dx), math.floor(z + dz))  # noqa: E731
                          for dx in (-MARGIN, 0, MARGIN) for dz in (-MARGIN, 0, MARGIN)]

    def clear(x: float, y: float, z: float, col) -> bool:
        e = math.floor(y + 0.4 + 1.62)
        return all(c in col and clear_air(block_at(col[c], e)) and clear_air(block_at(col[c], e - 1))
                   for c in cells(x, z))

    def mid(i: int):
        q = pts[min(len(pts) - 1, i + 1)]
        return [(pts[i][k] + q[k]) / 2 for k in range(3)]

    n = len(pts)
    for _ in range(rounds):
        col = columns([c for i, p in enumerate(pts) for q in (p, mid(i)) for c in cells(q[0], q[2])])
        blocked = [i for i, p in enumerate(pts) if not clear(*p, col) or not clear(*mid(i), col)]
        if not blocked:
            break
        offs = [o / 2 for k in range(1, 17) for o in (k, -k)]
        at = lambda i, o: (pts[i][0] - head[i][1] * o, pts[i][1], pts[i][2] + head[i][0] * o)  # noqa: E731
        col.update(columns([c for i in blocked for o in offs for c in cells(at(i, o)[0], at(i, o)[2])]))
        side = [0.0] * n
        for i in blocked:
            o = next((o for o in offs if clear(*at(i, o), col)), None)
            if o is not None:
                side[i] = o + (0.5 if o > 0 else -0.5)  # a little further in, for the points between
        side = ease(side, set(blocked))
        pts = [(p[0] - head[i][1] * side[i], p[1], p[2] + head[i][0] * side[i]) for i, p in enumerate(pts)]
        print(f"Eye: {len(blocked)} points nudged clear of walls and barriers.")
    return pts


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

    frame = F1Frame.load(APP / "generators" / "circuits" / args.slug / "frame.json")
    times, pts = [], []
    for r in loc:
        t = parse_t(r["date"])
        if times and t <= times[-1]:
            continue
        times.append(t)
        pts.append(frame.to_world(r["x"], r["y"], r["z"]))
    path = Path3(times, pts)
    car_t = [parse_t(c["date"]) for c in car]

    n = int(round((t1 - t0) / TICK)) + 1
    PAD = 20  # ticks before and after the lap, for the chase camera and the look ahead
    road = on_road([path.at(t0 + (i - PAD) * TICK) for i in range(n + 2 * PAD)])

    def at(i: int) -> tuple[float, float, float]:
        return road[max(0, min(len(road) - 1, i + PAD))]

    cams, targets, info = [], [], []
    for i in range(n):
        t = t0 + i * TICK
        p = at(i)
        if args.view == "onboard":
            cams.append((p[0], p[1] + 0.4, p[2]))  # p is the road's top; the eye is 1.62 above this: 2 m over the road
            q = at(i + 9)
            targets.append((q[0], q[1] + 1.6, q[2]))
        else:
            c = at(i - 10)
            cams.append((c[0], c[1] + 3.5, c[2]))
            q = at(i + 6)
            targets.append((q[0], q[1] + 1.0, q[2]))
        j = max(0, min(len(car) - 1, bisect.bisect_left(car_t, t)))
        info.append(car[j] if car else {})
    yaws, pitches = zip(*(look(c, q) for c, q in zip(cams, targets)))
    yaws = smooth(unwrap(list(yaws)), 2)
    pitches = smooth(list(pitches), 3)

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
    (fn / "stop.mcfunction").write_text("\n".join([
        "scoreboard players set #t fly 999999",
        "schedule clear flythrough:" + name + "/step",
        f"gamemode creative @a[tag=fly_{name}]",
        f"tag @a remove fly_{name}",
    ]) + "\n")
    print(f"{label}: {n} ticks, {len(loc)} positions; wrote flythrough:{name} ({args.view})")
    print(f"Play: execute as <player> run function flythrough:{name}   Stop: function flythrough:stop")
    print("Data: OpenF1 (openf1.org), CC BY-NC-SA 4.0, non-commercial.")


if __name__ == "__main__":
    main()
