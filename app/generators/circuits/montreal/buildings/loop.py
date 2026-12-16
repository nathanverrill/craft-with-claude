"""Circuit Gilles Villeneuve buildings: build every tile as scar finishes its ground (grian).

    BRIDGE_OFFLINE=1 nohup python3 -m builds.montreal.buildings.loop >> builds/montreal/buildings/loop.log 2>&1 &

From app/. Polls ground_done.json once a minute. Takes a tile once it and every
tile under the buildings that reach into it are in the ground's done list: tiles
the lap crosses first, in race order from the main straight, then the rest nearest
the lap. Each: grid, put, compare, put what differs, compare; marked done only
after a clean compare (a tile that fails three times is left for a later pass).
Waits out a server restart or an offline window ending instead of failing.
Starts no tile until rage's track plan exists (its surfaces join the keep-out). Stops when
every tile of the area is done, clearing the beacons over the world box (none are put in
the offline window) and its status bar.
"""
import json
import math
import subprocess
import sys
import time

from . import plan as P
from . import tile as T

ALL = {(i, j) for i in range(P.NI) for j in range(P.NJ)}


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


def bridge_up():
    """The bridge answers (offline it reads the region files; online the server must be up)."""
    r = subprocess.run([sys.executable, "-m", "bridge", "column", str(P.START[0]), str(P.START[1]), "--top", "60",
                        "--bottom", "59"], capture_output=True, text=True)
    return r.returncode == 0


def one(i, j):
    if not T.touching(i, j):
        T.mark_done(i, j)
        print(f"tile {i},{j}: nothing of ours", flush=True)
        return True
    status(f"Buildings tile {i},{j}")
    print(f"tile {i},{j}:", flush=True)
    path, at = T.grid(i, j)
    if path is None:
        T.mark_done(i, j)
        print(f"tile {i},{j}: nothing of ours in it", flush=True)
        return True
    rc = T.place(i, j, path, at)
    if rc:
        print(f"tile {i},{j}: still differs after a second put; left pending", flush=True)
        return False
    T.mark_done(i, j)
    print(f"tile {i},{j}: done", flush=True)
    return True


def main():
    rank = order()
    failed = {}
    print("loop started", flush=True)
    while True:
        done = T.read(T.DONE)
        if ALL <= done:
            print("every tile done", flush=True)
            subprocess.run([sys.executable, "-m", "bridge", "beacons", *map(str, P.BOX), "--clear"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            status()
            return
        ground = T.read(T.GROUND_DONE)
        todo = sorted((t for t in ALL - done if failed.get(t, 0) < 3 and T.tile_ready(*t, ground)),
                      key=lambda t: rank[t])
        if not todo:
            left = len(ALL - done)
            stuck = sum(1 for t in ALL - done if failed.get(t, 0) >= 3)
            if stuck == left:
                print(f"{stuck} tiles failed three times: stopping", flush=True)
                status()
                return
            status("Waiting for ground" if P.RAGE_PLAN.exists() else "Waiting for track")
            time.sleep(60)
            continue
        if not bridge_up():
            print("bridge not answering: waiting", flush=True)
            time.sleep(60)
            continue
        i, j = todo[0]
        try:
            if not one(i, j):
                failed[i, j] = failed.get((i, j), 0) + 1
        except Exception as e:  # the tile stays pending
            import traceback
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            failed[i, j] = failed.get((i, j), 0) + 1
            time.sleep(10)


if __name__ == "__main__":
    main()
