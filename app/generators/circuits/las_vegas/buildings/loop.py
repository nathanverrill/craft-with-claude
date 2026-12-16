"""Las Vegas buildings: build every tile as bdubs finishes its ground (keralis-las_vegas).

    nohup python3 -m builds.las_vegas.buildings.loop > builds/las_vegas/buildings/loop.log 2>&1 &
    (from app/ with PYTHONPATH=.; polls once a minute)

Takes tiles from ground_done.json that are not in buildings_done.json: tiles the
lap crosses first, in race order from the main straight, then the rest nearest
the lap first. Each: survey, grid, put (chunks held loaded), compare and put
what differs, mark done after a clean compare (a tile that still differs after
three rounds is marked and logged). A tile whose light (light.py) has changed
since it was put is put again once the new tiles are in, so a new lighting
brief reaches every tile. Waits out a server restart. When every tile is in,
clears the beacons over the world box and the status bar.
"""
import hashlib
import json
import os
import math
import subprocess
import sys
import time

from . import plan as P
from . import tile as T

GROUND = T.HERE.parent / "ground_done.json"
LIGHTS = T.HERE / "lights_put.json"  # tile -> the light.py version it was put with
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}
ME = "keralis-las_vegas"


def light_version():
    return hashlib.sha1((T.HERE / "light.py").read_bytes()).hexdigest()[:10]


def code_version():
    h = hashlib.sha1()
    for f in sorted(T.HERE.glob("*.py")):
        h.update(f.read_bytes())
    return h.hexdigest()


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def lights():
    try:
        return json.loads(LIGHTS.read_text())
    except (OSError, ValueError):
        return {}


def mark_light(i, j, v):
    d = lights()
    d[f"{i},{j}"] = v
    LIGHTS.write_text(json.dumps(d))


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", ME] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def server_up():
    r = subprocess.run([sys.executable, "-m", "bridge", "cmd", "list"], capture_output=True, text=True)
    out = (r.stdout + r.stderr).lower()
    return r.returncode == 0 and "player" in out


def wait_server():
    n = 0
    while not server_up():
        if n % 10 == 0:
            print("server not answering; waiting", flush=True)
        n += 1
        time.sleep(30)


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


def one(i, j, v):
    if T.ground_box(i, j) is None:
        T.mark_done(i, j)
        mark_light(i, j, v)
        print(f"tile {i},{j}: no buildings", flush=True)
        return
    status(f"Buildings tile {i},{j}")
    wait_server()
    T.survey(i, j)
    path, at = T.grid(i, j)
    if path is None:
        T.mark_done(i, j)
        mark_light(i, j, v)
        return
    rc = T.place(i, j, path, at)
    if rc:
        print(f"tile {i},{j} still differs after a second put; once more", flush=True)
        rc = T.place(i, j, path, at)
    if rc:
        print(f"tile {i},{j} STILL DIFFERS (logged, marked done)", flush=True)
    else:
        print(f"tile {i},{j} clean", flush=True)
    T.mark_done(i, j)
    mark_light(i, j, v)


def main():
    rank = order()
    failed = {}
    code = code_version()
    while True:
        if code_version() != code:  # the generator or its light changed: start again with it
            print("code changed; restarting", flush=True)
            os.execv(sys.executable, [sys.executable, "-m", "builds.las_vegas.buildings.loop"])
        v = light_version()
        done = read(T.DONE)
        lit = lights()
        stale = {t for t in done if lit.get(f"{t[0]},{t[1]}") != v}
        if ALL <= done and not stale:
            print("every tile done; clearing beacons", flush=True)
            b = P.BOX
            subprocess.run([sys.executable, "-m", "bridge", "beacons", str(b[0]), str(b[1]), str(b[2]), str(b[3]), "--clear"])
            status()
            return
        ground = read(GROUND)
        P.rage()  # reload rage's plan if it changed
        if P._KEEP is None:
            T._GEN.clear()
        todo = sorted((t for t in ground - done if failed.get(t, 0) < 3), key=lambda t: rank[t])
        if not todo:
            todo = sorted((t for t in stale if failed.get(t, 0) < 3), key=lambda t: rank[t])
            if todo:
                print(f"re-lighting {len(todo)} tiles", flush=True)
        if not todo:
            status("Waiting for ground")
            time.sleep(60)
            continue
        i, j = todo[0]
        try:
            one(i, j, v)
        except Exception as e:  # noqa: BLE001  (the tile stays pending)
            import traceback
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            failed[i, j] = failed.get((i, j), 0) + 1
            time.sleep(10)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
