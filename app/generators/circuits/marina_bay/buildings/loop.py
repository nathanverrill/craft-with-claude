"""Marina Bay buildings: build every tile as synn0 finishes its ground (keralis).

    nohup python3 -m builds.marina_bay.buildings.loop > builds/marina_bay/buildings/loop.log 2>&1 &

From app/. Polls ground_done.json once a minute. Order: the tiles under Marina Bay
Sands and the Supertree Grove first (the person's two critical pieces), then the
tiles the lap crosses in race order from the main straight, then the rest nearest
the lap. Each: survey, grid, put (chunks held loaded), compare, put what differs,
compare again; marked done only after a clean compare (a tile that will not come
clean is retried twice more, then logged). Waits out a server restart. Restarts
itself when its own code or LIGHTING.md changes; a change to LIGHTING.md also
re-puts every tile already done, so they match it. At the end: beacons cleared over
the world box, the status bar removed.
"""
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

from . import plan as P
from . import tile as T

ME = "keralis-marina_bay"
GROUND = T.HERE.parent / "ground_done.json"
LIGHTING = T.HERE.parent / "LIGHTING.md"
STATE = T.HERE / "loop_state.json"
NI = (P.BOX[2] - P.BOX[0]) // P.TILE + 1
NJ = (P.BOX[3] - P.BOX[1]) // P.TILE + 1
ALL = {(i, j) for i in range(NI) for j in range(NJ)}


def first():
    """The tiles under Marina Bay Sands (towers, SkyPark, ArtScience, the Shoppes) and the
    Supertree Grove with the domes."""
    out = []
    for b in T.buildings():
        if b.kind in ("mbs", "skypark", "supertree", "skyway", "gardendome", "artscience"):
            x0, z0, x1, z1 = b.bbox
            for x in (x0, x1):
                for z in (z0, z1):
                    t = P.tile_of(x, z)
                    if t not in out:
                        out.append(t)
    return out


def read(path):
    try:
        return {tuple(t) for t in json.loads(path.read_text())}
    except (OSError, ValueError):
        return set()


def status(text=None):
    subprocess.run([sys.executable, "-m", "bridge", "status", "agent", ME] + ([text] if text else []),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def server_up():
    r = subprocess.run([sys.executable, "-m", "bridge", "cmd", "list"], capture_output=True, text=True)
    return r.returncode == 0 and "error" not in (r.stdout + r.stderr).lower()[:200]


def order():
    line = P.LAP_LINE
    sx, sz = P.START
    k0 = min(range(len(line)), key=lambda k: (line[k][0] - sx) ** 2 + (line[k][1] - sz) ** 2)
    line = line[k0:] + line[:k0]
    rank = {}
    for t in first():
        rank.setdefault(t, -1000 + len(rank))
    for k, (x, z) in enumerate(line):
        rank.setdefault(P.tile_of(math.floor(x), math.floor(z)), k)
    n = len(line)
    for t in ALL:
        if t not in rank:
            cx, cz = P.TX0 + P.TILE * t[0] + 64, P.TZ0 + P.TILE * t[1] + 64
            rank[t] = n + min(math.hypot(x - cx, z - cz) for x, z in line[::10])
    return rank


def fingerprint():
    code = sorted((p.name, p.stat().st_mtime) for p in T.HERE.glob("*.py"))
    try:
        light = LIGHTING.stat().st_mtime
    except OSError:
        light = None
    return code, light


def one(i, j):
    if not T.near_tile(i, j):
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
    if rc == 0:
        T.mark_done(i, j)
        print(f"tile {i},{j}: done, compare clean", flush=True)
        return True
    print(f"tile {i},{j}: still differs after a second put; will retry", flush=True)
    return False


def main():
    code, light = fingerprint()
    try:
        st = json.loads(STATE.read_text())
    except (OSError, ValueError):
        st = {}
    if st.get("lighting") not in (None, light) and light is not None:
        print("LIGHTING.md changed: every done tile goes in again to match it", flush=True)
        T.DONE.write_text("[]")
    st["lighting"] = light
    STATE.write_text(json.dumps(st))
    rank = order()
    failed = {}
    while True:
        if fingerprint() != (code, light):
            print("code or LIGHTING.md changed: restarting", flush=True)
            os.execv(sys.executable, [sys.executable, "-m", "builds.marina_bay.buildings.loop"])
        done = read(T.DONE)
        if ALL <= done:
            print("every tile done", flush=True)
            subprocess.run([sys.executable, "-m", "bridge", "beacons", str(P.BOX[0]), str(P.BOX[1]),
                            str(P.BOX[2]), str(P.BOX[3]), "--clear"], capture_output=True)
            status()
            return
        ground = read(GROUND)
        todo = sorted((t for t in ground - done if failed.get(t, 0) < 3), key=lambda t: rank.get(t, 1e9))
        if not todo:
            status("Waiting for ground")
            time.sleep(60)
            continue
        if not server_up():
            status("Waiting for server")
            print("server not answering: waiting", flush=True)
            time.sleep(60)
            continue
        i, j = todo[0]
        try:
            if not one(i, j):
                failed[i, j] = failed.get((i, j), 0) + 1
                if failed[i, j] >= 3:
                    print(f"tile {i},{j}: gave up after three tries (see f1_issues.md)", flush=True)
                    with open(P.APP / "builds/f1_issues.md", "a") as fh:
                        fh.write(f"- **Marina Bay:** buildings tile {i},{j} would not compare clean after three "
                                 f"tries (keralis); left out of buildings_done.json.\n")
        except Exception as e:
            import traceback
            traceback.print_exc()
            print(f"tile {i},{j} failed: {e!r}", flush=True)
            failed[i, j] = failed.get((i, j), 0) + 1
            if not server_up():
                failed[i, j] -= 1  # a restart, not the tile's fault
                time.sleep(60)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
