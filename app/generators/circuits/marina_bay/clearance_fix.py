"""Marina Bay riding clearance: put the generator fixes into the live world (rage-marina_bay).

    python3 -m builds.marina_bay.clearance_fix [--tiles I,J ...] [--dry] [--check]

Run from app/. The finishing pass changed keralis's buildings generator so everything a rider
passes under has 5 blocks of air (WORLD_CONFIG.md, "Room to ride under"):

- buildings/landmarks.py, the viaducts and footbridges: a layer-1 deck at DECK_LOW 8 m (was
  6.5, which rounded to 6: 4 of air over the lap at y 66, 3 over the pavements at y 67), at least
  LAP_DECK 7 m over the lap's band (was 6), at least CROSS_DECK 8 m where a street or path on
  the ground crosses under a ramp (a ramp near a grounded end may steepen to 1 in 4 to reach it),
  and a deck crossing over another deck lifted to STACK_AIR 7 m above it.
- buildings/gen.py: building passages (OSM tunnel=building_passage) cleared to PASSAGE_AIR 5
  (was 4); parts in the air over open ground (min_height 3 m and up) raised to FLOAT_AIR 5 plus
  GROUND_SLACK 2; building=roof canopies raised the same.

A rebuild from the generators already has all of it. This composes every buildings tile from
the surveys on disk twice, with the old values and with the new, and puts only the cells that
differ, so nothing placed since (track, ground, trees) is touched elsewhere; then compares each
patch and puts what differs. --check first composes the old values and compares them with the
tile grids on disk (the generator must still reproduce them).
"""
import argparse
import json
import pickle
import subprocess
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
OUT = APP / "out" / "marina_bay_clearance"
BY = "rage-marina_bay"
BASES = {  # the values a world was built with, to put only what changes from there
    "original": {"gen": {"PASSAGE_AIR": 4, "FLOAT_AIR": 0, "CANOPY_AIR": 0},
                 "landmarks": {"DECK_LOW": 6.5, "DECK_HIGH": 13.0, "LAP_DECK": 6.0, "CROSS_DECK": None,
                               "STACK_AIR": 0, "STUB": 0}},
    # the first round put on 2026-12-13 (upper decks still at 13 m, no stub rule)
    "round1": {"gen": {}, "landmarks": {"DECK_HIGH": 13.0, "STUB": 0}},
}
BASE = "original"


def compose(i, j):
    """{(x, y, z): block} of buildings tile i, j, exactly as buildings/tile.py grid() makes it."""
    from .buildings import tile as T
    from .buildings import plan as P
    try:
        top, water = T.read_survey(i, j)
    except OSError:
        return None
    x0, z0, x1, z1 = T.tile_range(i, j)
    gd = T.grounds()
    keep_all, tight = P.keepout(), P.tight_keepout()
    cells = {}
    order = sorted(T.near_tile(i, j), key=lambda b: (b.kind == "skypark", b.lo, b.hi))
    for b in order:
        g = T.ground_of(b, top, water, gd)
        o = T.blocks_of(b, g)
        if o is None:
            continue
        keep = tight if b.kind in T.RACE else keep_all
        for (x, y, z), blk in o.blocks.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1):
                continue
            if (x, z) in keep and not (b.kind in T.OVER and y >= o.hy.get((x, z), (g, 0))[0] + 5):
                continue
            if y > P.TOP_Y or y < -60:
                continue
            if blk == "water" and b.kind != "skypark":
                continue
            if b.kind == "viaduct" and (x, z) in water and (x, z) in getattr(o, "piers", ()):
                continue
            cells[x, y, z] = blk
        for (x, z), (base, found) in o.cols.items():
            if not (x0 <= x <= x1 and z0 <= z <= z1) or (x, z) in keep:
                continue
            if b.kind == "viaduct" and (x, z) in water:
                continue
            t = top.get((x, z))
            if t is None:
                continue
            for yy in range(base - 1, t, -1):
                cells.setdefault((x, yy, z), found)
    return cells


def dump(which, tiles, path):
    """Compose the tiles with the old or new values (in this process) into a pickle."""
    from .buildings import gen
    from .buildings import landmarks as L
    if which == "old":
        for k, v in BASES[BASE]["gen"].items():
            setattr(gen, k, v)
        for k, v in BASES[BASE]["landmarks"].items():
            setattr(L, k, v)
    res = {}
    for (i, j) in tiles:
        res[i, j] = compose(i, j)
    Path(path).write_bytes(pickle.dumps(res))


def masses(which, path):
    """{building key: (hash of its blocks, tiles its blocks and foundations fall in)}."""
    from .buildings import gen
    from .buildings import landmarks as L
    from .buildings import tile as T
    from .buildings import plan as P
    if which == "old":
        for k, v in BASES[BASE]["gen"].items():
            setattr(gen, k, v)
        for k, v in BASES[BASE]["landmarks"].items():
            setattr(L, k, v)
    gd = T.grounds()
    res = {}
    for b in T.buildings():
        if b.gkey not in gd:
            continue
        o = T.blocks_of(b, gd[b.gkey])
        if o is None:
            continue
        items = sorted(o.blocks.items()) + sorted(("col", k, v) for k, v in o.cols.items())
        tiles = {P.tile_of(x, z) for (x, y, z) in o.blocks} | {P.tile_of(x, z) for (x, z) in o.cols}
        res[(b.key, b.kind)] = (hash(repr(items)), tiles)
    Path(path).write_bytes(pickle.dumps(res))


def affected():
    """The tiles where any mass's blocks differ between the old and the new values."""
    OUT.mkdir(parents=True, exist_ok=True)
    got = {}
    for which in ("old", "new"):
        path = OUT / f"masses_{which}.pickle"
        subprocess.run([sys.executable, "-c", f"from builds.marina_bay import clearance_fix as C; C.BASE = {BASE!r}; "
                        f"C.masses({which!r}, {str(path)!r})"], cwd=APP, check=True,
                       env={**__import__("os").environ, "PYTHONHASHSEED": "0"})
        got[which] = pickle.loads(path.read_bytes())
    tiles, n = set(), 0
    for k in set(got["old"]) | set(got["new"]):
        a, b = got["old"].get(k), got["new"].get(k)
        if a is None or b is None or a[0] != b[0]:
            n += 1
            tiles |= (a[1] if a else set()) | (b[1] if b else set())
    print(f"{n} masses changed, in {len(tiles)} tiles", flush=True)
    return sorted(t for t in tiles if t in set(all_tiles()))


def all_tiles():
    F = json.loads((APP / "builds/marina_bay/frame.json").read_text())
    bx = F["world_box"]
    ni = (bx[2] - bx[0]) // F["tile"] + 1
    nj = (bx[3] - bx[1]) // F["tile"] + 1
    return [(i, j) for i in range(ni) for j in range(nj)
            if (APP / "builds/marina_bay/buildings" / f"tile_{i}_{j}.grid.json").exists()]


def composed(which, tiles, workers=4):
    """Compose the tiles with the old or new values, in a few processes at once."""
    OUT.mkdir(parents=True, exist_ok=True)
    procs, paths = [], []
    for w in range(workers):
        part = tiles[w::workers]
        if not part:
            continue
        path = OUT / f"{which}_{w}.pickle"
        arg = " ".join(f"{i},{j}" for i, j in part)
        procs.append(subprocess.Popen([sys.executable, "-c",
                      f"from builds.marina_bay import clearance_fix as C; C.BASE = {BASE!r}; "
                      f"C.dump({which!r}, [tuple(map(int, t.split(','))) for t in {arg!r}.split()], {str(path)!r})"],
                     cwd=APP))
        paths.append(path)
    for pr in procs:
        if pr.wait():
            raise SystemExit(f"composing {which} failed")
    res = {}
    for path in paths:
        res.update(pickle.loads(path.read_bytes()))
    return res


def grid_cells(i, j):
    """The tile grid on disk as {(x, y, z): block}."""
    d = json.loads((APP / "builds/marina_bay/buildings" / f"tile_{i}_{j}.grid.json").read_text(encoding="utf-8"))
    X, Y, Z = d["origin"]
    w, h, dd = d["size"]
    bx0, bz1 = X - w // 2, Z
    pal = d["palette"]
    out = {}
    for u, layer in enumerate(d["layers"]):
        for f, row in enumerate(layer):
            for q, ch in enumerate(row):
                if ch != " ":
                    out[bx0 + q, Y + u, bz1 - f] = pal[ch]
    return out


def write(i, j, cells):
    from bridge.cube import CHARS, FIXED
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    bx0, bx1, ylo, yhi, bz0, bz1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = bx1 - bx0 + 1, yhi - ylo + 1, bz1 - bz0 + 1
    pal, chars = {}, {}
    spare = iter(CHARS)
    for blk in sorted(set(cells.values())):
        ch = FIXED.get(blk)
        if ch is None or ch in pal:
            ch = next(spare)
            while ch in pal or ch == " ":
                ch = next(spare)
        pal[ch] = blk
        chars[blk] = ch
    layers = []
    for u in range(h):
        y = ylo + u
        rows = ["".join(chars.get(cells.get((bx0 + q, y, bz1 - f)), " ") for q in range(w)).rstrip()
                for f in range(d)]
        while rows and not rows[-1]:
            rows.pop()
        layers.append(rows)
    X, Y, Z = bx0 + w // 2, ylo, bz1
    tag = "" if BASE == "original" else f"{BASE}_"
    path = OUT / f"marina_bay_clearance_{tag}{i}_{j}.grid.json"
    path.write_text(json.dumps({"name": f"marina-bay-clearance-{i}-{j}", "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def run(*args):
    env = {**__import__("os").environ, "PYTHONPATH": str(APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True, cwd=APP.parent, env=env)
    tail = (r.stdout + r.stderr).strip().splitlines()[-2:]
    print("  $", args[0], "|", " / ".join(t[:200] for t in tail), flush=True)
    return r.returncode


def put_one(i, j, path, at):
    at = [str(v) for v in at]
    say = f"Marina Bay: riding clearance, bridges and passages tile {i},{j}"
    rel = str(path.relative_to(APP.parent))
    print(f"tile {i},{j}", flush=True)
    run("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    rc = run("compare", rel, "--at", *at, "--facing", "north")
    if rc:
        fix = APP / "out" / f"{path.name.split('.')[0]}.fix.grid.json"
        if fix.exists():
            run("put", str(fix.relative_to(APP.parent)), "--at", *at, "--facing", "north", "--say", say, "--by", BY)
        rc = run("compare", rel, "--at", *at, "--facing", "north")
    return rc == 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tiles", nargs="*", help="I,J ... (default: every buildings tile)")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--check", action="store_true", help="compare the old composition with the grids on disk")
    ap.add_argument("--written", action="store_true", help="put the patch grids already written (no composing)")
    ap.add_argument("--base", default="original", choices=sorted(BASES), help="what the world holds now")
    a = ap.parse_args()
    global BASE
    BASE = a.base
    if a.written:
        bad = []
        tag = "" if BASE == "original" else f"{BASE}_"
        for path in sorted(OUT.glob(f"marina_bay_clearance_{tag}[0-9]*.grid.json")):
            i, j = map(int, path.stem.split(".")[0].split("_")[-2:])
            if a.tiles and f"{i},{j}" not in a.tiles:
                continue
            d = json.loads(path.read_text(encoding="utf-8"))
            if not put_one(i, j, path, d["origin"]):
                bad.append((i, j))
        print(f"left differing: {bad}")
        return
    tiles = [tuple(map(int, t.split(","))) for t in a.tiles] if a.tiles else affected()
    print("tiles:", " ".join(f"{i},{j}" for i, j in tiles), flush=True)
    old = composed("old", tiles)
    if a.check:
        for t in tiles:
            o, g = old.get(t) or {}, grid_cells(*t)
            bad = sum(1 for k in set(o) | set(g) if o.get(k) != g.get(k))
            print(f"tile {t}: {len(g)} on disk, {len(o)} composed, {bad} differ", flush=True)
        return
    new = composed("new", tiles)
    bad, total = [], 0
    for t in tiles:
        o, n = old.get(t) or {}, new.get(t) or {}
        cells = {k: n.get(k, "air") for k in set(o) | set(n) if o.get(k) != n.get(k)}
        if not cells:
            continue
        total += len(cells)
        path, at = write(*t, cells)
        print(f"tile {t[0]},{t[1]}: {len(cells)} cells -> {path.name}", flush=True)
        if a.dry:
            continue
        if not put_one(*t, path, at):
            bad.append(t)
    print(f"{total} cells; left differing: {bad}")


if __name__ == "__main__":
    main()
