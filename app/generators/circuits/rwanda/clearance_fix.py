"""Rwanda riding clearance: put the generator fixes into the live world (rage-rwanda).

    cd app && python3 -m builds.rwanda.clearance_fix [--dry]

The finishing pass changed two of zonex's pieces in buildings/gen.py:
- the conical tower's scaffold birdcage: its first lift of boards (and the post over the
  east gate, the way in to the door) from 5 to 6 above the paddock paving
  (SCAFF_LIFT 5 -> 6), so 5 blocks of air under it at the gate and all round;
- the round canopies round the tower (done and steel stages): their floor discs stand on
  gray concrete piers down to the ground (CANOPY_PIERS), where canopy3's floor floated
  2 to 4 over the falling terrace.

A rebuild from the generators already has both. This puts only the cells that change:
the tower's old and new scaffold compared block by block, and the pier cells between
each canopy floor and the ground as it stands (read from the saved world with
`bridge column`), then compares each patch and re-puts what differs.
"""
import argparse
import json
import re
import subprocess
import sys

from .buildings import gen
from .buildings import plan as P
from .buildings import site as S
from .buildings import tile as T

OUT = S.APP / "out" / "rwanda_clearance"
BY = "rage-rwanda"


def bridge(*args):
    import os
    env = {**os.environ, "PYTHONPATH": str(S.APP)}
    r = subprocess.run([sys.executable, "-m", "bridge", *args], capture_output=True, text=True,
                       cwd=S.APP.parent, env=env)
    return r.returncode, r.stdout + r.stderr


def tower_cells(b):
    gen.SCAFF_LIFT = 5
    old = dict(gen.build(b).blocks)
    gen.SCAFF_LIFT = 6
    new = dict(gen.build(b).blocks)
    return {k: new.get(k, "air") for k in set(old) | set(new) if old.get(k) != new.get(k)}


def tops(cols):
    """Highest solid y under each (x, z, floor) from the saved world."""
    out = {}
    cols = list(cols)
    floor = {(x, z): f for x, z, f in cols}
    for n in range(0, len(cols), 150):
        part = cols[n:n + 150]
        lo = min(f for _, _, f in part) - 40
        hi = max(f for _, _, f in part) - 1
        args = [str(v) for x, z, _ in part for v in (x, z)]
        rc, txt = bridge("column", "--top", str(hi), "--bottom", str(lo), *args)
        for line in txt.splitlines():
            m = re.match(r"(-?\d+) (-?\d+): (.*)", line)
            if not m:
                continue
            x, z = int(m[1]), int(m[2])
            fy = floor[x, z]
            g = lo - 1
            for part_ in m[3].split("; "):
                rng, _, blk = part_.partition(" ")
                a = [int(v) for v in rng.split("-")]
                y_hi, y_lo = a[0], a[-1]
                if blk not in ("air", "cave_air", "void_air") and y_lo <= fy - 1:
                    g = min(y_hi, fy - 1)   # the first solid under the floor (the floor itself skipped)
                    break
            out[x, z] = g
    return out


def canopy_cells(bs):
    want = {}
    for b in bs:
        o = gen.build(b)
        for (x, z), (fy, blk) in o.piers.items():
            want[x, z] = (fy, blk)
    top = tops((x, z, fy) for (x, z), (fy, _) in want.items())
    cells = {}
    for (x, z), (fy, blk) in want.items():
        g = top.get((x, z))
        if g is None:
            continue
        for y in range(fy - 1, g, -1):
            cells[x, y, z] = blk
    return cells


def write(tag, cells):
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
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"rwanda_clearance_{tag}.grid.json"
    path.write_text(json.dumps({"name": f"rwanda-clearance-{tag}", "origin": [X, Y, Z], "facing": "north",
                                "size": [w, h, d], "palette": pal, "layers": layers}, ensure_ascii=False),
                    encoding="utf-8")
    return path, (X, Y, Z)


def put_and_check(tag, cells, say):
    path, at = write(tag, cells)
    at = [str(v) for v in at]
    print(f"{tag}: {len(cells)} cells -> {path.name} at {' '.join(at)}", flush=True)
    rel = str(path.relative_to(S.APP.parent))
    bridge("put", rel, "--at", *at, "--facing", "north", "--say", say, "--by", BY)
    for _ in range(3):
        rc, txt = bridge("compare", rel, "--at", *at, "--facing", "north")
        print("   compare:", txt.strip().splitlines()[-1][:200] if txt.strip() else rc, flush=True)
        if rc == 0:
            return True
        fix = S.APP / "out" / f"rwanda-clearance-{tag}.fix.grid.json"
        fix2 = S.APP / "out" / f"rwanda_clearance_{tag}.fix.grid.json"
        f = fix if fix.exists() else fix2
        if f.exists():
            bridge("put", str(f.relative_to(S.APP.parent)), "--at", *at, "--facing", "north", "--say", say,
                   "--by", BY)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    bs = {b.id: b for b in T.buildings()}
    for b in bs.values():
        T.resolve_floor(b)
    tw = tower_cells(bs["tower"])
    cn = canopy_cells([b for b in bs.values() if b.kind == "canopy"])
    print(f"tower scaffold: {len(tw)} cells; canopy piers: {len(cn)} cells", flush=True)
    if a.dry:
        for tag, c in (("tower", tw), ("canopies", cn)):
            if c:
                print(write(tag, c))
        return
    ok = True
    if tw:
        ok &= put_and_check("tower", tw, "Rwanda: riding clearance, tower scaffold lift at 6")
    if cn:
        ok &= put_and_check("canopies", cn, "Rwanda: riding clearance, canopy floors on piers")
    print("all clean" if ok else "left differing", flush=True)


if __name__ == "__main__":
    main()
