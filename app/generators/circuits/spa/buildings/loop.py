"""Spa buildings: build every tile as scar finishes its ground (keralis).

    python3 -m builds.spa.buildings.loop      (from app/; polls once a minute)

Takes tiles from ground_done.json that are not in buildings_done.json, nearest
the pit building first, and for each: survey, grid, put, compare (and put
what differs again), then marks it done. Stops when every tile of the area is
done.
"""
import json
import subprocess
import sys
import time

from . import plan as P
from . import tile as T

GROUND = T.HERE.parent / "ground_done.json"
ALL = {(i, j) for i in range((P.BOX[2] - P.BOX[0]) // P.TILE + 1) for j in range((P.BOX[3] - P.BOX[1]) // P.TILE + 1)}


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", "keralis", text],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def only_beacon(i, j):
    """The bridge's own status beacon (iron blocks and a beacon) can stand in a tile's air."""
    try:
        d = json.loads((P.APP / "out" / f"spa_buildings_{i}_{j}.compare.json").read_text())
    except (OSError, ValueError):
        return False
    return all(x["found"].split("[")[0] in ("iron_block", "beacon") or "stained_glass" in x["found"] and
               x["want"] == "air" for x in d["differences"])


def one(i, j):
    if T.box(i, j) is None:
        T.mark_done(i, j)
        return
    status(f"Buildings tile {i},{j}")
    T.survey(i, j)
    path, at = T.grid(i, j)
    at = [str(v) for v in at]
    T.run("put", str(path), "--at", *at, "--facing", "north", "--say", f"Spa: buildings tile {i},{j}", "--by", "keralis")
    if T.run("compare", str(path), "--at", *at, "--facing", "north") and not only_beacon(i, j):
        bx0, _, bz0, bx1, _, bz1 = T.box(i, j)
        fix = P.APP / "out" / f"spa_buildings_{i}_{j}.fix.grid.json"
        T.run("cmd", f"forceload add {bx0} {bz0} {bx1} {bz1}")
        T.run("put", str(fix), "--at", *at, "--facing", "north", "--say", f"Spa: buildings tile {i},{j}",
              "--by", "keralis")
        T.run("cmd", f"forceload remove {bx0} {bz0} {bx1} {bz1}")
        if T.run("compare", str(path), "--at", *at, "--facing", "north") and not only_beacon(i, j):
            print(f"tile {i},{j} still differs: left for a later pass", flush=True)
            return
    T.mark_done(i, j)


def main():
    pit = next(b for b in T.buildings() if b.kind == "pit")
    cx, cz = pit.centre
    failed = {}
    while True:
        done = read(T.DONE)
        ground = read(GROUND)
        if ALL <= done:
            print("every tile done", flush=True)
            return
        todo = sorted({t for t in ground - done if failed.get(t, 0) < 2}, key=lambda t: (P.TX0 + P.TILE * t[0] + 64 - cx) ** 2 +
                      (P.TZ0 + P.TILE * t[1] + 64 - cz) ** 2)
        if not todo:
            time.sleep(60)
            continue
        for i, j in todo:
            try:
                one(i, j)
            except Exception as e:  # keep going; the tile stays pending
                print(f"tile {i},{j} failed: {e!r}", flush=True)
            if (i, j) not in read(T.DONE):
                failed[i, j] = failed.get((i, j), 0) + 1
            sys.stdout.flush()
        time.sleep(5)


if __name__ == "__main__":
    main()
