"""Baku buildings: build every tile as synn0 finishes its ground (keralis-baku).

    BRIDGE_OFFLINE=1 python3 -m builds.baku.buildings.loop      (from app/; polls once a minute)

Tiles from ground_done.json not yet in buildings_done.json: tiles the lap crosses
first, in race order from the main straight, then the rest nearest the lap first.
Each: survey, grid, put, compare and put what differs, mark done.
"""
import json
import math
import subprocess
import sys
import time

from . import plan as P
from . import tile as T

GROUND = T.HERE.parent / "ground_done.json"
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}
WHO = "keralis-baku"


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", WHO] + ([text] if text else []),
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
            rank[t] = n + min(math.hypot(x - cx, z - cz) for x, z in line[::20])
    return rank


def one(i, j):
    if T.ground_box(i, j) is None:
        T.mark_done(i, j)
        print(f"tile {i},{j}: no buildings", flush=True)
        return
    status("Buildings tile " + f"{i},{j}")
    T.survey(i, j)
    path, at = T.grid(i, j)
    if path is None:
        T.mark_done(i, j)
        print(f"tile {i},{j}: nothing to put", flush=True)
        return
    rc = T.place(i, j, path, at)
    print(f"tile {i},{j}: {'clean' if rc == 0 else 'still differs after a second put'}", flush=True)
    T.mark_done(i, j)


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
            if ALL <= ground | {t for t, n in failed.items() if n >= 3}:
                print("left after three failures:", sorted(t for t, n in failed.items() if n >= 3), flush=True)
                status()
                return
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]
        t0 = time.time()
        try:
            one(i, j)
            print(f"  ({time.time() - t0:.0f} s)", flush=True)
        except Exception as e:  # the tile stays pending
            import traceback
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            failed[i, j] = failed.get((i, j), 0) + 1
            time.sleep(5)


if __name__ == "__main__":
    main()
