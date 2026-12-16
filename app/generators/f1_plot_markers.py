"""A marker high over each circuit's plot: its three-letter code in black block letters
on a white plate at y MARK_Y, read from above with north at the top. The letters are
blocks, so they need nothing at runtime, and the plate floats above anything a circuit
will build.

Run from app/ (the bridge must be able to reach the server):
    python3 generators/f1_plot_markers.py [CODE ...]
It reads generators/f1_plots.json (see f1_plots.py), loads each plot's chunks for a
moment, and puts each marker with `bridge put`, so each is in the build list (`go`, `undo`).
"""

import json
import subprocess
import sys
from pathlib import Path

MARK_Y = 312
SCALE = 3  # blocks per font pixel
MARGIN = 2 * SCALE

FONT = {  # 5 x 7, rows top to bottom
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
}


def marker(code: str, cx: int, cz: int) -> dict:
    """{(x, y, z): block}: the plate and its letters, centred on (cx, cz)."""
    w = len(code) * 5 * SCALE + (len(code) - 1) * SCALE + 2 * MARGIN
    d = 7 * SCALE + 2 * MARGIN
    x0, z0 = cx - w // 2, cz - d // 2
    cells = {(x, MARK_Y, z): "white_concrete" for x in range(x0, x0 + w) for z in range(z0, z0 + d)}
    for k, ch in enumerate(code):
        lx = x0 + MARGIN + k * 6 * SCALE
        for row, line in enumerate(FONT[ch]):
            for col, px in enumerate(line):
                if px == "#":
                    for i in range(SCALE):
                        for j in range(SCALE):
                            cells[lx + col * SCALE + i, MARK_Y, z0 + MARGIN + row * SCALE + j] = "black_concrete"
    return cells


def grid(cells: dict, name: str) -> tuple[dict, list[int]]:
    """A south-facing grid of world cells (right is west), and the --at origin."""
    sys.path.insert(0, ".")
    from bridge.cube import to_grid
    xs, zs = [c[0] for c in cells], [c[2] for c in cells]
    w, d = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
    ox, z0 = min(xs) + w // 2, min(zs)
    local = {(ox - x, y - MARK_Y, z - z0): b for (x, y, z), b in cells.items()}
    return to_grid((w, 1, d), local, name=name), [ox, MARK_Y, z0]


def main(only=()) -> None:
    sys.path.insert(0, ".")
    from bridge import atlas
    from bridge.common import connect, load_env
    load_env()
    plots = json.loads(Path("generators/f1_plots.json").read_text())["plots"]
    out = Path("builds/f1_markers")
    out.mkdir(parents=True, exist_ok=True)
    for p in plots:
        if only and p["code"] not in only:
            continue
        cx, cz = p["centre"]
        g, at = grid(marker(p["code"], cx, cz), f"plot {p['code']}")
        path = out / f"{p['code']}.grid.json"
        path.write_text(json.dumps(g))
        with connect() as rcon:
            atlas.loaded(rcon, cx - 48, cz - 32, cx + 48, cz + 32)
        done = subprocess.run([sys.executable, "-m", "bridge", "put", str(path), "--at", *map(str, at),
                               "--facing", "south", "--by", "claude",
                               "--say", f"Plot marker {p['code']}: {p['circuit']} ({p['grand_prix']} GP)"],
                              capture_output=True, text=True)
        with connect() as rcon:
            rcon.command(f"forceload remove {cx - 48} {cz - 32} {cx + 48} {cz + 32}")
        print(p["code"], at, (done.stdout.strip().splitlines() or [done.stderr.strip()])[0][:90])


if __name__ == "__main__":
    main(set(sys.argv[1:]))
