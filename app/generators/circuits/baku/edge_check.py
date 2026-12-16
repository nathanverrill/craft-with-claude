"""Check Baku's edge tiles against their grids, layer by layer in build order, and put back what
the newly generated land outside spilled in (rage-baku, finishing pass).

    python3 builds/baku/edge_check.py [--put] [--only SUBSTRING]   (from app/, server online)

Edge tiles: the first and last tile row and column of the world box (128-block tiles from its
north-west corner). The box was widened once, so some ground grids carry the old box's tile
numbers: grids are found by where they lie, not by name. Every grid that reaches into the edge
band is compared, in build order: ground (deep, ground, trunks, crowns), track, buildings, and
within one layer the older file first. A difference is put back only when what is there now is
what the game's generation leaves (ore and stone blobs, trees, plants, water above the sea); it
is left alone when it lies outside the
edge band, when a later grid claims that cell (the later pass owns it), or when it is sea at
y 62 or below that came in from the world's ocean next door (fine, by the brief). The rest is
put as a grid of just those cells, and that grid compared again.
"""
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(APP))
from bridge import cube, ledger  # noqa: E402

BK = APP / "builds/baku"
OUT = APP / "out"
F = json.load(open(BK / "frame.json"))
X1, Z1, X2, Z2 = F["world_box"]
NI, NJ = (X2 - X1) // 128 + 1, (Z2 - Z1) // 128 + 1
EX0, EX1 = X1 + 128, X1 + 128 * (NI - 1)       # inner edges of the first and last tile column
EZ0, EZ1 = Z1 + 128, Z1 + 128 * (NJ - 1)
RANK = {"deep": 0, "ground": 1, "trunks": 2, "crowns": 3, "baku": 4, "tile": 5}
# what the game's own generation of the land next door can leave: ore and stone blobs, trees,
# plants, springs. Anything else (air, smooth stone, wool...) is another pass's work, not a spill.
SPILL = ("tuff", "andesite", "diorite", "granite", "gravel", "clay", "deepslate", "calcite", "lava",
         "sand", "sandstone", "snow", "moss_block", "pointed_dripstone", "dripstone_block", "short_grass",
         "tall_grass", "fern", "large_fern", "vine", "bee_nest", "cocoa", "sweet_berry_bush", "dead_bush")
SPILL_END = ("_ore", "_leaves", "_log", "_wood", "_sapling", "_flower", "_tulip", "_mushroom", "_berries")
UNDERGROUND = ("dirt", "coarse_dirt", "rooted_dirt", "stone")  # blobs, only counted below ground (deep grids)


def spill(found, deep):
    return (found in SPILL or found.endswith(SPILL_END) or (deep and found in UNDERGROUND)
            or found in ("water", "kelp", "seagrass", "tall_seagrass"))


SEA = ("water", "seagrass", "tall_seagrass", "kelp", "kelp_plant", "bubble_column")


def in_band(x, z):
    return x < EX0 or x >= EX1 or z < EZ0 or z >= EZ1


def bridge(*args):
    r = subprocess.run([sys.executable, "-m", "bridge", *args], cwd=APP, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


class Grid:
    def __init__(self, path):
        self.path = path
        self.data = json.loads(path.read_text(encoding="utf-8"))
        self.X, self.Y, self.Z = self.data["origin"]
        self.w, self.h, self.d = self.data["size"]
        self.x0, self.z0 = self.X - self.w // 2, self.Z - self.d + 1
        self.x1, self.z1 = self.x0 + self.w - 1, self.Z
        self.rank = RANK[path.name.split("_")[0]]
        self.mtime = path.stat().st_mtime

    def claims(self, x, y, z):
        u, f, i = y - self.Y, self.Z - z, x - self.x0
        L = self.data["layers"]
        if not (0 <= u < len(L)) or not (0 <= f < len(L[u])) or not (0 <= i < len(L[u][f])):
            return False
        return L[u][f][i] != " "

    def touches_band(self):
        return self.x0 < EX0 or self.x1 >= EX1 or self.z0 < EZ0 or self.z1 >= EZ1

    def overlaps(self, o):
        return not (o.x1 < self.x0 or o.x0 > self.x1 or o.z1 < self.z0 or o.z0 > self.z1)


def fix_grid(cells, name):
    xs, ys, zs = [c[0] for c in cells], [c[1] for c in cells], [c[2] for c in cells]
    x0, x1, y0, z0, z1 = min(xs), max(xs), min(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, max(ys) - y0 + 1, z1 - z0 + 1
    X, Y, Z = x0 + w // 2, y0, z1
    g = cube.to_grid((w, h, d), {(x - X, y - Y, Z - z): b for (x, y, z), b in cells.items()},
                     name=name, origin=[X, Y, Z], facing="north")
    p = OUT / f"{name.replace('-', '_')}.grid.json"
    p.write_text(json.dumps(g, ensure_ascii=False), encoding="utf-8")
    return p, (x0, z0, x1, z1)


def hold(box, on):
    x0, z0, x1, z1 = box
    for x in range(x0 // 16 * 16, x1 + 1, 16):
        for z in range(z0 // 16 * 16, z1 + 1, 16):
            bridge("cmd", f"forceload {'add' if on else 'remove'} {x} {z}")


def main():
    put = "--put" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    files = (list((BK / "ground/tiles").glob("*.grid.json")) + list((BK / "track/tiles").glob("*.grid.json"))
             + [p for p in (BK / "buildings").glob("tile_*_*.grid.json") if p.name.count("_") == 2])
    grids = sorted((Grid(p) for p in files), key=lambda g: (g.rank, g.mtime))
    todo = [g for g in grids if g.touches_band() and (only is None or only in g.path.name)]
    print(f"{len(todo)} grids reach into the edge band", flush=True)
    total = Counter()
    for k, g in enumerate(todo):
        later = [o for o in grids[grids.index(g) + 1:] if o.overlaps(g)]
        rc, txt = bridge("compare", str(g.path))
        rep = OUT / f"{ledger.slug(g.data.get('name') or g.path.stem)}.compare.json"
        diffs = json.loads(rep.read_text())["differences"] if rc and rep.exists() else []
        want, kinds, n_late, n_sea, n_in, n_other = {}, Counter(), 0, 0, 0, 0
        for e in diffs:
            x, y, z = e["at"]
            found = (e.get("found") or "air").partition("[")[0]
            if e["kind"].startswith("state"):
                continue
            if not in_band(x, z):
                n_in += 1
                continue
            if any(o.claims(x, y, z) for o in later):
                n_late += 1
                continue
            if found in SEA and y <= 62:
                n_sea += 1
                continue
            if not spill(found, g.rank == 0):
                n_other += 1
                continue
            want[x, y, z] = e["want"]
            kinds[found] += 1
        res = ""
        if want and put:
            fp, box = fix_grid(want, f"baku-edgefix-{g.path.stem.replace('.grid', '')}")
            hold(box, True)
            try:
                bridge("put", str(fp), "--say", f"Baku City Circuit: edge tile cells put back ({g.path.stem})",
                       "--by", "rage-baku")
                rc2, _ = bridge("compare", str(fp))
                res = " -> clean" if rc2 == 0 else " -> still differs"
            finally:
                hold(box, False)
        total["fixed"] += len(want)
        total["later"] += n_late
        total["sea"] += n_sea
        total["inner"] += n_in
        total["not a spill"] += n_other
        total["grids"] += 1
        if diffs:
            print(f"[{k + 1}/{len(todo)}] {g.path.name}: {len(want)} {'put back' if put else 'to put back'}{res}; "
                  f"left: {n_late} later pass, {n_sea} sea, {n_in} off the edge tiles, {n_other} not a spill (another pass); "
                  f"found {dict(kinds.most_common(6))}", flush=True)
    print(f"done: {dict(total)}")


if __name__ == "__main__":
    main()
