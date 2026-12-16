"""Silverstone buildings: build every tile as synn0 finishes its ground (zonex).

    BRIDGE_OFFLINE=1 PYTHONPATH=<app> nohup python3 -m builds.silverstone.buildings.loop >> builds/silverstone/buildings/loop.log 2>&1 &

Run from app/. Polls ground_done.json once a minute. Takes the tiles the lap crosses
first, in race order from the start line on the Hamilton Straight, then the rest
nearest the lap first. Each: grid (survey and deltas), put, compare, put what differs,
compare again; marked done in buildings_done.json only after a clean compare. A tile
whose buildings still wait for ground elsewhere is retried later. Waits out a server
restart (a failed bridge call leaves the tile pending). When every tile is done it
clears beacons over the world box and its status bar.
"""
import json
import math
import subprocess
import sys
import time
import traceback

from . import plan as P
from . import tile as T

NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    T.bridge("status", "agent", T.BY, *([text] if text else []))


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


_MT = [None]


def refresh():
    """rage's plan appears or changes: rebuild what depends on it (the bridge decks)."""
    try:
        m = P.RAGE_PLAN.stat().st_mtime
    except OSError:
        m = None
    if m != _MT[0]:
        _MT[0] = m
        P.rage_surface()
        T._GEN.clear()


def one(i, j):
    """True when the tile is finished (done or nothing to do), False to retry later."""
    refresh()
    if not T.has_buildings(i, j):
        T.mark_done(i, j)
        print(f"tile {i},{j}: no buildings", flush=True)
        return True
    status(f"Buildings tile {i},{j}")
    path, at = T.grid(i, j)
    if path == "wait":
        return None  # its ground is not laid yet: not a failure
    if path is None:
        T.mark_done(i, j)
        return True
    if T.place(i, j, path, at):
        T.mark_done(i, j)
        print(f"tile {i},{j}: done, compare clean", flush=True)
        return True
    print(f"tile {i},{j}: still differs after a second put; left pending", flush=True)
    return False


def main():
    rank = order()
    tries = {}
    print(time.strftime("%H:%M:%S"), "loop started", flush=True)
    while True:
        done = read(T.DONE)
        if ALL <= done:
            print("every tile done", flush=True)
            T.bridge("beacons", *map(str, P.BOX), "--clear")
            status()
            return
        ground = read(T.GROUND)
        todo = sorted((t for t in ground - done if tries.get(t, 0) < 6), key=lambda t: rank[t])
        progressed = False
        for i, j in todo:
            try:
                ok = one(i, j)
            except Exception as e:
                traceback.print_exc()
                print(f"tile {i},{j} failed: {e!r}", flush=True)
                ok = False
                time.sleep(10)
            if ok:
                progressed = True
            elif ok is False:
                tries[i, j] = tries.get((i, j), 0) + 1
        if not progressed:
            if ALL - done - ground == set() and all(tries.get(t, 0) >= 6 for t in ALL - done):
                print("every remaining tile failed six times; stopping", flush=True)
                return
            status("Waiting for ground")
            time.sleep(60)


if __name__ == "__main__":
    main()
