"""Monza buildings: build every tile as bdubs finishes its ground (keralis).

    BRIDGE_OFFLINE=1 PYTHONPATH=. nohup python3 -m builds.monza.buildings.loop >> builds/monza/buildings/loop.log 2>&1 &

(from app/; polls once a minute). Takes tiles from ground_done.json that are not in
buildings_done.json: tiles the lap crosses first, in race order from the main
straight, then the rest nearest the lap first. Each: survey, grid, put, compare and
put what differs, mark done. A tile rage finishes later (track_done.json) is
compared again and fixed, in case the track's clearing took any of ours.
"""
import json
import math
import subprocess
import sys
import time

from . import plan as P
from . import tile as T

GROUND = T.HERE.parent / "ground_done.json"
TRACK = T.HERE.parent / "track_done.json"
AFTER = T.HERE / "after_track.json"
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", T.BY] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def order():
    line = P.LAP_LINE
    sx, sz = P.START
    k0 = min(range(len(line)), key=lambda k: (line[k][0] - sx) ** 2 + (line[k][1] - sz) ** 2)
    line = line[k0:] + line[:k0]
    rank = {}
    for k, (x, z) in enumerate(line):
        rank.setdefault(P.tile_of(math.floor(x), math.floor(z)), k)
    n = len(line)
    for t in ALL:
        if t not in rank:
            cx, cz = P.TX0 + P.TILE * t[0] + 64, P.TZ0 + P.TILE * t[1] + 64
            rank[t] = n + min(math.hypot(x - cx, z - cz) for x, z in line[::10])
    return rank


def has_buildings(i, j):
    return T.ground_box(i, j) is not None


def one(i, j):
    if not has_buildings(i, j):
        T.mark_done(i, j)
        log(f"tile {i},{j}: no buildings")
        return
    status(f"Buildings tile {i},{j}")
    t0 = time.time()
    T.survey(i, j)
    path, at = T.grid(i, j)
    if path is None:
        T.mark_done(i, j)
        log(f"tile {i},{j}: nothing to place")
        return
    rc = T.place(i, j, path, at)
    log(f"tile {i},{j}: {'clean' if rc == 0 else 'STILL DIFFERS'} in {time.time() - t0:.0f}s")
    T.mark_done(i, j)


def recheck(i, j):
    f = T.HERE / f"tile_{i}_{j}.grid.json"
    if f.exists():
        at = json.loads(f.read_text(encoding="utf-8"))["origin"]
        rc = T.place_check(i, j, f, at)
        log(f"tile {i},{j} after the track: {'clean' if rc == 0 else 'STILL DIFFERS'}")
    done = sorted(read(AFTER) | {(i, j)})
    AFTER.write_text(json.dumps([list(t) for t in done]))


def main():
    rank = order()
    failed = {}
    log("loop started")
    while True:
        done = read(T.DONE)
        ground = read(GROUND)
        track = read(TRACK)
        after = read(AFTER)
        todo = sorted((t for t in ground - done if failed.get(t, 0) < 3), key=lambda t: rank[t])
        again = sorted((t for t in (done & track) - after), key=lambda t: rank[t])
        if ALL <= done and not again and ALL <= track:
            log("every tile done, and checked again after the track")
            status()
            return
        if not todo and not again:
            if ALL <= done:
                status("Waiting for track")
            else:
                status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = (todo or again)[0]
        try:
            if todo:
                one(i, j)
            else:
                recheck(i, j)
        except Exception as e:
            import traceback
            traceback.print_exc()
            log(f"tile {i},{j} failed: {e!r}")
            failed[i, j] = failed.get((i, j), 0) + 1


if __name__ == "__main__":
    main()
