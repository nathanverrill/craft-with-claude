"""Grian's detail pass on Monaco's landmarks: shared helpers. Run from app/.

A landmark's cube is a world box read with `bridge cube` facing east, so a cell
(x, y, z) is local (right = z - oz, up = y - y0, forward = x - x0)."""
import json
import subprocess
import sys
from pathlib import Path

from bridge.cube import read_grid, to_grid
from builds.monaco.buildings import plan as P
from builds.monaco.buildings.tile import load_chunks, forceload

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
_lap = None


def bridge(*a, quiet=False):
    r = subprocess.run([sys.executable, "-m", "bridge", *map(str, a)], capture_output=True, text=True, cwd=APP.parent)
    out = (r.stdout + r.stderr).strip()
    if not quiet:
        print("$", a[0], "->", "\n".join(out.splitlines()[-4:])[:600], flush=True)
    return r.returncode, out


def status(text=""):
    bridge("status", "agent", "grian-monaco", *([text] if text else []), quiet=True)


class Cube:
    def __init__(self, name, x0, y0, z0, x1, y1, z1):
        self.name, self.x0, self.y0, self.z0, self.x1, self.y1, self.z1 = name, x0, y0, z0, x1, y1, z1
        self.W, self.H, self.D = z1 - z0 + 1, y1 - y0 + 1, x1 - x0 + 1
        self.oz = z0 + self.W // 2
        self.at = (x0, y0, self.oz)
        self.now = {}
        self.set_ = {}

    def read(self, again=True):
        f = APP / "out" / f"{self.name.replace('-', '_')}_now.grid.json"
        if again or not f.exists():
            load_chunks(self.x0, self.z0, self.x1, self.z1)
            rc, out = bridge("cube", "--at", *self.at, "--facing", "east", "--size", self.W, self.H, self.D,
                             "--name", self.name + "-now", "--flush")
        data = json.load(open(f))
        _, cells = read_grid(data)
        self.now = {(self.x0 + f, self.y0 + u, self.oz + r): b for (r, u, f), b in cells.items()}
        return self

    def get(self, x, y, z):
        return self.set_.get((x, y, z), self.now.get((x, y, z), "air"))

    def inside(self, x, y, z):
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1 and self.z0 <= z <= self.z1

    def set(self, x, y, z, b):
        if self.inside(x, y, z) and y <= 318:
            self.set_[(x, y, z)] = b

    def top(self, x, z, ignore=("air",)):
        for y in range(self.y1, self.y0 - 1, -1):
            if self.get(x, y, z) not in ignore:
                return y
        return None

    def write(self, tag):
        cells = {(z - self.oz, y - self.y0, x - self.x0): b for (x, y, z), b in self.set_.items()
                 if self.now.get((x, y, z)) != b}
        g = to_grid((self.W, self.H, self.D), cells, name=f"{self.name}-{tag}")
        p = HERE / f"{self.name}-{tag}.grid.json"
        p.write_text(json.dumps(g))
        print(f"{p.name}: {len(cells)} cells", flush=True)
        return p, len(cells)

    def put(self, tag, say):
        p, n = self.write(tag)
        if not n:
            return
        forceload((self.x0, self.z0, self.x1, self.z1))
        try:
            at = [*self.at, "--facing", "east"]
            bridge("put", p, "--at", *at, "--say", say, "--by", "grian")
            rc, out = bridge("compare", p, "--at", *at)
            if rc:
                fix = APP / "out" / f"{p.name.replace('.grid.json', '').replace('-', '_')}.fix.grid.json"
                cands = sorted((APP / "out").glob("*.fix.grid.json"), key=lambda q: q.stat().st_mtime)
                if cands:
                    bridge("put", cands[-1], "--at", *at, "--say", say, "--by", "grian")
                    bridge("compare", p, "--at", *at)
        finally:
            forceload((self.x0, self.z0, self.x1, self.z1), on=False)
        # what is in the world now
        self.now.update(self.set_)
        self.set_ = {}


def lap_keep():
    """The lap and the pit lane plus 5 m: nothing of ours stands there."""
    global _lap
    if _lap is None:
        _lap = P.keepout() | P._band(P.LAP_LINE, P.LAP_RADIUS + 5)
    return _lap


def render(cube, out, view="top", k=3, box=None):
    """A picture of the cube's blocks (survey colours): top, or an elevation seen from
    north, south, east or west (nearest block wins), darker with depth."""
    from bridge.survey import color, png
    x0, z0, x1, z1 = box or (cube.x0, cube.z0, cube.x1, cube.z1)
    rows = []
    if view == "top":
        for z in range(z0, z1 + 1):
            row = []
            for x in range(x0, x1 + 1):
                y = cube.top(x, z)
                c = color(cube.get(x, y, z)) if y is not None else (0, 0, 0)
                f = 0.55 + 0.45 * ((y or cube.y0) - cube.y0) / max(1, cube.H)
                row.append(tuple(min(255, int(v * f)) for v in c))
            rows.append(row)
    else:
        # across: the axis along the picture; depth: the axis looked along
        if view in ("north", "south"):
            across = range(x0, x1 + 1) if view == "north" else range(x1, x0 - 1, -1)
            depth = range(z0, z1 + 1) if view == "north" else range(z1, z0 - 1, -1)
            at = lambda a, d, y: (a, y, d)
        else:
            across = range(z1, z0 - 1, -1) if view == "west" else range(z0, z1 + 1)
            depth = range(x0, x1 + 1) if view == "west" else range(x1, x0 - 1, -1)
            at = lambda a, d, y: (d, y, a)
        dl = list(depth)
        for y in range(cube.y1, cube.y0 - 1, -1):
            row = []
            for a in across:
                c = (135, 180, 235)
                for i, d in enumerate(dl):
                    b = cube.get(*at(a, d, y))
                    if b not in ("air", "cave_air", "void_air"):
                        f = max(0.35, 1 - i / max(1, len(dl)) * 0.9)
                        c = tuple(int(v * f) for v in color(b))
                        break
                row.append(c)
            rows.append(row)
    Path(out).write_bytes(png(rows, k))
