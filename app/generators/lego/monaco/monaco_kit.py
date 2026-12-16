"""Shared helpers for the modular Monaco LEGO sections (monaco_modular_plan.md).

Same conventions as monaco_hairpin_kobe.py: 1 stud = 2 m, 1 plate = 0.8 m; a cell's
surface part sits at plate y = s (its top at s + 1); hollow terrain on brick courses at
y 2, 5, 8 ... with a deck plate on the course top."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # app/
from bridge.lego import merge  # noqa: E402

NB = ((1, 0), (-1, 0), (0, 1), (0, -1))


class Model:
    def __init__(self):
        self.out: list[str] = []

    def p(self, line=""):
        self.out.append(line)

    def place(self, cells, kind, colour, y, flip=False):
        for part, x, z, dx, dz in merge(set(cells), kind, reverse=flip, cross=flip):
            turn = "" if (dx, dz) == (part.wide, part.deep) else " left"
            self.out.append(f"part {part.number} {colour} {x} {y} {z}{turn}")

    def facade(self, cells, y, colour_fn, flip=False):
        groups = {}
        for c in cells:
            groups.setdefault(colour_fn(*c), []).append(c)
        for colour, cs in groups.items():
            self.place(cs, "brick", colour, y, flip=flip)

    def parts(self):
        return sum(1 for l in self.out if l.startswith("part"))

    def write(self, path):
        open(path, "w").write("\n".join(self.out) + "\n")


def deck_y(s):
    """the top course's deck plate y for a surface at y = s, or None if s is low enough
    for solid plates on the base"""
    if s - 1 < 5:
        return None
    return 2 + 3 * ((s - 1 - 2) // 3)


def terrain(m, S, wall_colour, inner="Dark Tan", columns=()):
    """Hollow terrain under the surface heights S {cell: s}: walls under every cell that
    has a lower neighbour or the model's edge beside it, brick courses from y 2 to its
    deck, a deck plate, then plates up to s - 1. Cells with s <= 5 are solid plates."""
    cells = set(S)
    C = {c: deck_y(s) for c, s in S.items()}

    def lower(c):
        for dx, dz in NB:
            n = (c[0] + dx, c[1] + dz)
            if n not in cells or (C[n] or 0) < C[c]:
                return True
        return False

    walls = {c for c in cells if C[c] and lower(c)}
    cols = {c for c in columns if c in cells and C[c]}
    top = max((v for v in C.values() if v), default=2)
    k = 0
    for y in range(2, top, 3):
        course = {c for c in walls | cols if C[c] >= y + 3}
        m.facade({c for c in course if c in walls}, y, lambda x, z, y=y: wall_colour(x, y, z), flip=k % 2 == 1)
        m.place({c for c in course if c not in walls}, "brick", inner, y, flip=k % 2 == 1)
        k += 1
    for d in sorted({v for v in C.values() if v}):
        m.place({c for c in cells if C[c] == d}, "plate", inner, d, flip=True)
    # plates from the deck (or the base) up to s - 1
    lo = {c: (C[c] + 1 if C[c] else 2) for c in cells}
    for y in range(2, max(S.values())):
        lay = {c for c in cells if lo[c] <= y < S[c]}
        m.place(lay, "plate", inner, y, flip=y % 2 == 0)


def palm(m, x, z, s):
    m.p(f"part brick 1x1 round Reddish Brown {x} {s + 1} {z}")
    m.p(f"part brick 1x1 round Reddish Brown {x} {s + 4} {z}")
    m.p(f"part jumper 2x2 Green {x - .5} {s + 7} {z - .5}")
    m.p(f"part plate 1x1 round Green {x} {s + 8} {z}")


def pine(m, x, z, s):
    m.p(f"part brick 1x1 round Reddish Brown {x} {s + 1} {z}")
    m.p(f"part plate 2x2 Green {x - .5} {s + 4} {z - .5}")
    m.p(f"part jumper 2x2 Green {x - .5} {s + 5} {z - .5}")


def clump(m, x, z, s, top="Green", tall=False):
    """a woodland clump: trunk on (x, z), a 4 x 4 canopy over x-1..x+2, z-1..z+2"""
    m.p(f"part brick 1x1 round Reddish Brown {x} {s + 1} {z}")
    y = s + 4
    if tall:
        m.p(f"part brick 1x1 round Reddish Brown {x} {y} {z}")
        y += 3
    m.p(f"part plate 4x4 Dark Green {x - 1} {y} {z - 1}")
    m.p(f"part plate 2x2 {top} {x} {y + 1} {z}")
    m.p(f"part plate 1x1 round {top} {x} {y + 2} {z}")
