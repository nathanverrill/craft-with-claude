"""Monaco buildings: build every tile as scar finishes its ground (keralis).

    python3 -m builds.monaco.buildings.loop      (from app/; polls once a minute)

Takes tiles from ground_done.json that are not in buildings_done.json: tiles the
lap crosses first, in race order from the main straight, then the rest nearest
the lap first. Each: survey, grid, put (chunks held loaded), compare and put
what differs, mark done. Tiles over the tunnel wait for rage's track there.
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
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", "keralis"] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def order():
    """Rank per tile: race order of the first lap point in it, then distance to the lap."""
    line = P.LAP_LINE
    sx, sz = P.START
    k0 = min(range(len(line)), key=lambda k: (line[k][0] - sx) ** 2 + (line[k][1] - sz) ** 2)
    line = line[k0:] + line[:k0]
    rank = {}
    for k, (x, z) in enumerate(line):
        t = P.tile_of(math.floor(x), math.floor(z))
        rank.setdefault(t, k)
    n = len(line)
    for t in ALL:
        if t not in rank:
            cx, cz = P.TX0 + P.TILE * t[0] + 64, P.TZ0 + P.TILE * t[1] + 64
            d = min(math.hypot(x - cx, z - cz) for x, z in line[::10])
            rank[t] = n + d
    return rank


def over_tunnel(i, j):
    x0, z0, x1, z1 = T.tile_range(i, j)
    _, roof = P.rage()
    return any(x0 <= x <= x1 and z0 <= z <= z1 for (x, z) in roof) or \
        any(x0 <= x <= x1 and z0 <= z <= z1 for (x, z) in P.TUNNEL)


def one(i, j):
    if T.ground_box(i, j) is None:
        T.mark_done(i, j)
        print(f"tile {i},{j}: no buildings", flush=True)
        return True
    status(f"Buildings tile {i},{j}")
    T.survey(i, j)
    path, at = T.grid(i, j)
    if path is None:
        T.mark_done(i, j)
        return True
    rc = T.place(i, j, path, at)
    if rc:
        print(f"tile {i},{j} still differs after a second put", flush=True)
    T.mark_done(i, j)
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
        track = read(TRACK)
        P.rage()  # reload rage's plan if it changed
        T._GEN.clear() if P._KEEP is None else None
        todo = sorted((t for t in ground - done if failed.get(t, 0) < 3 and (t in track or not over_tunnel(*t))),
                      key=lambda t: rank[t])
        if not todo:
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]
        try:
            one(i, j)
        except Exception as e:  # the tile stays pending
            import traceback
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            failed[i, j] = failed.get((i, j), 0) + 1
        sys.stdout.flush()


if __name__ == "__main__":
    main()
