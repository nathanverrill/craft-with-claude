"""Red Bull Ring buildings: every tile once its ground is in (grian).

    BRIDGE_OFFLINE=1 PYTHONPATH=. nohup python3 -m builds.red_bull_ring.buildings.loop \
        >> builds/red_bull_ring/buildings/loop.log 2>&1 &        (from app/)

Polls ground_done.json once a minute. Tiles the lap crosses first, in race order from
the main straight, then the rest nearest the lap. Each: grid, put, compare, put what
differs, compare again, mark done only after a clean compare. Waits out a server
restart (a failed put is retried on the next pass, three tries a tile).
"""
import json
import math
import subprocess
import sys
import time
import traceback

from . import plan as P
from . import tile as T

GROUND = T.HERE.parent / "ground_done.json"
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", T.BY] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def order():
    line = P.LAP_CELLS
    sx, sz = P.START
    k0 = min(range(len(line)), key=lambda k: (line[k][0] - sx) ** 2 + (line[k][1] - sz) ** 2)
    line = line[k0:] + line[:k0]
    rank = {}
    for k, (x, z) in enumerate(line):
        rank.setdefault(P.tile_of(x, z), k)
    n = len(line)
    for t in ALL:
        if t not in rank:
            cx, cz = P.TX0 + P.TILE * t[0] + 64, P.TZ0 + P.TILE * t[1] + 64
            rank[t] = n + min(math.hypot(x - cx, z - cz) for x, z in line[::10])
    return rank


def one(i, j):
    path, at = T.grid(i, j)
    if path is None:
        print(f"tile {i},{j}: no buildings", flush=True)
        T.mark_done(i, j)
        return True
    status(f"Buildings tile {i},{j}")
    rc = T.place(i, j, path, at)
    if rc:
        print(f"tile {i},{j} still differs after a second put: left for a later pass", flush=True)
        return False
    T.mark_done(i, j)
    print(f"tile {i},{j} done", flush=True)
    return True


def main():
    rank = order()
    failed = {}
    while True:
        done = read(T.DONE)
        if ALL <= done:
            print("every tile done", flush=True)
            status()
            return
        ground = read(GROUND)
        todo = sorted((t for t in ground - done if failed.get(t, 0) < 3), key=lambda t: rank[t])
        if not todo:
            if all(failed.get(t, 0) >= 3 for t in ALL - done) and ALL - done <= ground:
                print(f"left after three tries: {sorted(ALL - done)}", flush=True)
                status()
                return
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]
        try:
            ok = one(i, j)
        except Exception as e:
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            ok = False
            time.sleep(30)  # a server restart or a busy region file: wait, then go on
        if not ok:
            failed[i, j] = failed.get((i, j), 0) + 1
        sys.stdout.flush()


if __name__ == "__main__":
    main()
