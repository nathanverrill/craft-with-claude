"""Rwanda buildings: build every tile as synn0 finishes its ground (zonex).

    python3 -m builds.rwanda.buildings.loop      (from app/; polls once a minute)

Takes tiles in ground_done.json not yet in buildings_done.json: the pit,
stand and tower tiles first, then the pavilions and compound, then the
village houses, nearest the axis first. Survey, grid, put, compare (and put
what differs again), then mark done. Stops when every tile with a building is
done, and clears the status beacons over the area.
"""
import json
import subprocess
import sys
import time

from . import plan as P
from . import site as S
from . import tile as T

GROUND = S.HERE.parent / "ground_done.json"
MAIN = ("pit", "stand", "tower", "canopy", "unit", "crane")
NEXT = ("pavilions", "pavilions2", "compound")


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    args = [sys.executable, "-m", "bridge", "status", "agent", T.NAME] + ([text] if text else [])
    subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tiles_with_buildings():
    """{tile: rank} and {tile: every tile its structures touch} (all must have ground first)."""
    out, need = {}, {}
    ni = (S.BOX[2] - S.BOX[0]) // S.TILE + 1
    nj = (S.BOX[3] - S.BOX[1]) // S.TILE + 1
    for b in T.buildings():
        rank = 0 if b.kind in MAIN else 1 if b.kind in NEXT else 2
        ts = {(i, j) for i in range(ni) for j in range(nj) if T.touches(b, i, j, pad=10)}
        for t in ts:
            out[t] = min(out.get(t, 9), rank)
            need.setdefault(t, set()).update(ts)
    return out, need


def one(i, j):
    bx = T.box(i, j)
    if bx is None:
        T.mark_done(i, j)
        return True
    status(f"Buildings tile {i},{j}")
    T.survey(i, j)
    path, at = T.grid(i, j)
    if T.put_tile(i, j, path, at):
        T.mark_done(i, j)
        return True
    return False


def main():
    want, need = tiles_with_buildings()
    ax, az = P.centre_at(P.AXIS_Z)[0], P.AXIS_Z
    failed = {}
    print(f"{len(want)} tiles with buildings", flush=True)
    while True:
        done = read(T.DONE)
        if set(want) <= done:
            print("every building tile done", flush=True)
            status("Clearing the beacons")
            subprocess.run([sys.executable, "-m", "bridge", "beacons", str(S.BOX[0]), str(S.BOX[1]),
                            str(S.BOX[2]), str(S.BOX[3]), "--clear"])
            status()
            return
        ground = read(GROUND)
        todo = sorted((t for t in want if need[t] <= ground and t not in done and failed.get(t, 0) < 2),
                      key=lambda t: (want[t], (S.TX0 + S.TILE * t[0] + 64 - ax) ** 2 + (S.TZ0 + S.TILE * t[1] + 64 - az) ** 2))
        if not todo:
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]   # one at a time, then look again: the main tiles jump the queue
        try:
            ok = one(i, j)
        except Exception as e:  # keep going; the tile stays pending
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            ok = False
        if not ok:
            failed[i, j] = failed.get((i, j), 0) + 1
        time.sleep(3)


if __name__ == "__main__":
    main()
