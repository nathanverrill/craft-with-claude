"""Preview one building as a grid and an oblique picture (no world needed beyond the ground read).

    python3 -m builds.montreal.buildings.preview KIND_OR_ID [--from se] [--px 2]
"""
import json
import sys
import time

from . import gen, plan as P

HERE = P.HERE


def grid_of(b, o):
    cells = dict(o.blocks)
    for k, v in o.soft.items():
        cells.setdefault(k, v)
    for (x, z), stack in o.on_ground.items():
        g = gen.ground(x, z)
        for i, blk in enumerate(stack):
            cells[x, g + 1 + i, z] = blk
    xs = [c[0] for c in cells]
    ys = [c[1] for c in cells]
    zs = [c[2] for c in cells]
    x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
    w, h, d = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    from bridge.cube import CHARS
    pal, ch = {}, {}
    sp = iter(CHARS)
    for blk in sorted(set(cells.values())):
        c = next(sp)
        while c in pal or c == " ":
            c = next(sp)
        pal[c] = blk
        ch[blk] = c
    layers = []
    for u in range(h):
        rows = []
        for f in range(d):
            z = z1 - f
            rows.append("".join(ch.get(cells.get((x0 + q, y0 + u, z)), " ") for q in range(w)))
        layers.append(rows)
    return {"name": f"preview-{b.id}", "size": [w, h, d], "palette": pal, "layers": layers}


def main():
    key = sys.argv[1]
    view = sys.argv[sys.argv.index("--from") + 1] if "--from" in sys.argv else "se"
    px = sys.argv[sys.argv.index("--px") + 1] if "--px" in sys.argv else "2"
    t = time.time()
    bs = [b for b in P.load() if b.kind == key or str(b.id) == key]
    print(f"plan {time.time() - t:.0f}s; {len(bs)} buildings")
    for b in bs[:1]:
        o = gen.build(b)
        g = grid_of(b, o)
        path = P.APP / "out" / f"mtl_preview_{key}.grid.json"
        path.write_text(json.dumps(g))
        import subprocess
        png = P.APP / "out" / f"mtl_preview_{key}_{view}.png"
        subprocess.run([sys.executable, "-m", "builds.montreal.buildings.look", str(path), str(png), px, "--from", view])
        print(b.id, b.name, g["size"], png)


if __name__ == "__main__":
    main()
