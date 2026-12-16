"""LEGO models, designed in real parts: a brick file in, a model and parts list out.

A LEGO build is written as a brick file (`.brick`): each line places a real
part, or fills a rectangle with the fewest parts of one kind. Units are LEGO's
own: x across and z away in studs, y up in plates (a brick is 3 plates, 9.6 mm;
a stud is 8 mm; a plate 3.2 mm). Nothing in it depends on Minecraft.

    # name: Stone tower
    fill plate Dark Bluish Gray 0 0 0 7 7          # an 8 x 8 base: one 8 x 8 plate
    fill brick Light Bluish Gray 0 1 0 7 0 4       # a wall 8 long, 4 bricks high, joints staggered
    part 3039 Red 0 13 0 front                     # a 2 x 2 slope, sloped face to the front
    part tile 2x2 White 2 13 2

`part <part> <colour> <x> <y> <z> [turn]`: the part's footprint starts at stud
(x, z), its bottom at plate y. A part is its number (3001) or its name
(`brick 2x4`, `plate 3x3`, `tile 1x2`, `slope 45 2x2`). `turn` is where a
slope's face or a side stud points: front (toward the viewer, -z, the
default), right, back, left; or 0, 90, 180, 270.

`fill <brick|plate|tile> <colour> <x1> <y> <z1> <x2> <z2> [layers]`: the
rectangle of studs x1..x2 by z1..z2, at plate y, in the fewest parts, `layers`
deep, each layer starting from the other end so the joints overlap.

`bridge lego <file.brick>` checks it (parts and colours known, nothing
overlapping, every part held by studs to the rest) and writes, in app/out/:
`<name>.ldr` (LDraw: BrickLink Studio, LeoCAD and LDView open it, one step a
layer, a `0 // credit:` comment before each part), `<name>.bricklink.xml` (a
BrickLink wanted list), `<name>.parts.csv`, `<name>.credits.json` (who made
each part: see `lego_credit.py`, which also reads the `# source:` lines that
say what a model was made from) and front, side and top pictures
(`<name>.front.png` ...). Not every part is
made in every colour: BrickLink shows what sellers have.

Part numbers, sizes and slope directions are from the LDraw parts library's
own files; units and axes from the LDraw file format; colour codes from
LDraw's LDConfig and BrickLink's colour guide. A Minecraft build can also be
turned into a brick file (`lego_convert.py`), but a model designed in parts
needs far fewer of them.
"""

import csv
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .common import DIRECTOR
from .image import _lab

# (BrickLink name, LDraw code, BrickLink id, RGB) - solid colours in production
SOLID = [
    ("Black", 0, 11, "1B2A34"), ("White", 15, 1, "F4F4F4"), ("Light Bluish Gray", 71, 86, "969696"),
    ("Dark Bluish Gray", 72, 85, "646464"), ("Red", 4, 5, "B40000"), ("Dark Red", 320, 59, "720012"),
    ("Blue", 1, 7, "1E5AA8"), ("Dark Blue", 272, 63, "19325A"), ("Medium Blue", 73, 42, "7396C8"),
    ("Medium Azure", 322, 156, "68C3E2"), ("Yellow", 14, 3, "FAC80A"), ("Bright Light Yellow", 226, 103, "FFEC6C"),
    ("Bright Light Orange", 191, 110, "FCAC00"), ("Orange", 25, 4, "D67923"), ("Dark Orange", 484, 68, "91501C"),
    ("Green", 2, 6, "00852B"), ("Dark Green", 288, 80, "00451A"), ("Bright Green", 10, 36, "58AB41"),
    ("Lime", 27, 34, "A5CA18"), ("Sand Green", 378, 48, "708E7C"), ("Olive Green", 330, 155, "77774E"),
    ("Tan", 19, 2, "D7BA8C"), ("Dark Tan", 28, 69, "897D62"), ("Reddish Brown", 70, 88, "5F3109"),
    ("Dark Brown", 308, 120, "352100"), ("Medium Nougat", 84, 150, "AA7D55"), ("Nougat", 92, 28, "BB805A"),
    ("Bright Pink", 29, 104, "FF9ECD"), ("Dark Pink", 5, 47, "D3359D"), ("Magenta", 26, 71, "901F76"),
    ("Medium Lavender", 30, 157, "A06EB9"), ("Dark Turquoise", 3, 39, "069D9F"), ("Sand Blue", 379, 55, "70819A"),
]
# Transparent colours; their BrickLink ids were read from a summary of BrickLink's guide, not its text.
CLEAR = [
    ("Trans-Clear", 47, 12, "FCFCFC"), ("Trans-Light Blue", 43, 15, "AEE9EF"), ("Trans-Red", 36, 17, "C91A09"),
    ("Trans-Yellow", 46, 19, "F5CD2F"), ("Trans-Orange", 57, 98, "F08F1C"), ("Trans-Green", 34, 20, "237841"),
]
COLOUR = {c[0]: c for c in SOLID + CLEAR}
STUD, PLATE = 20, 8  # LDraw units; -y is up


def _rgb(hexa: str) -> tuple[int, int, int]:
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4))


_LAB = {name: _lab(_rgb(h)) for name, _, _, h in SOLID + CLEAR}


def nearest(rgb, table=SOLID) -> str:
    """The LEGO colour nearest an RGB colour, by perceived difference."""
    lab = _lab(rgb)
    return min(table, key=lambda c: sum((a - b) ** 2 for a, b in zip(_LAB[c[0]], lab)))[0]


@dataclass(frozen=True)
class Part:
    number: str        # BrickLink and LEGO number
    ldraw: str         # the LDraw file
    name: str
    kind: str          # brick, plate, tile, slope, round, jumper, side
    wide: int          # studs along x (the part's own x)
    deep: int          # studs along z
    height: int        # plates
    studs: str = "all"  # studs on top: all, none, back (a slope's high row), centre (one, in the middle)
    shift: int = 0     # LDraw origin's offset along the part's own z, in LDU, from the footprint's centre
    profile: tuple = ()  # a slope's height in plates over each half stud, front (-z) to back; () is full

    def stud_points(self) -> list[tuple[int, int]]:
        """Top studs in half studs from the footprint's low corner, in the part's own frame."""
        if self.studs == "none":
            return []
        if self.studs == "centre":
            return [(self.wide, self.deep)]
        rows = [self.deep - 1] if self.studs == "back" else range(self.deep)
        return [(2 * i + 1, 2 * j + 1) for i in range(self.wide) for j in rows]


def _parts() -> dict[str, Part]:
    out = {}
    bricks = {(1, 1): "3005", (1, 2): "3004", (1, 3): "3622", (1, 4): "3010", (1, 6): "3009", (1, 8): "3008",
              (1, 10): "6111", (1, 12): "6112", (1, 16): "2465", (2, 2): "3003", (2, 3): "3002", (2, 4): "3001",
              (2, 6): "2456", (2, 8): "3007", (2, 10): "3006"}
    plates = {(1, 1): "3024", (1, 2): "3023", (1, 3): "3623", (1, 4): "3710", (1, 6): "3666", (1, 8): "3460",
              (2, 2): "3022", (2, 3): "3021", (2, 4): "3020", (2, 6): "3795", (2, 8): "3034", (3, 3): "11212",
              (4, 4): "3031", (4, 6): "3032", (4, 8): "3035", (4, 10): "3030", (4, 12): "3029", (6, 6): "3958",
              (6, 8): "3036", (6, 10): "3033", (6, 12): "3028", (6, 16): "3027", (8, 8): "41539", (8, 16): "92438"}
    tiles = {(1, 1): "3070b", (1, 2): "3069b", (1, 3): "63864", (1, 4): "2431", (1, 6): "6636", (1, 8): "4162",
             (2, 2): "3068b", (2, 4): "87079"}
    for table, kind, height, studs in ((bricks, "brick", 3, "all"), (plates, "plate", 1, "all"),
                                       (tiles, "tile", 1, "none")):
        for (short, long), number in table.items():  # the long side lies along the part's own x
            out[number] = Part(number, number, f"{kind.capitalize()} {short} x {long}", kind, long, short, height, studs)
    # 45-degree slopes: the high side, with its row of studs, at the part's back (+z); body 2 studs deep
    for width, number, ldraw in ((1, "3040", "3040b"), (2, "3039", "3039"), (3, "3038", "3038"), (4, "3037", "3037")):
        out[number] = Part(number, ldraw, f"Slope 45 2 x {width}", "slope", width, 2, 3, "back", 10, (1, 2, 3, 3))
    # 30-degree slopes: one stud deep, the face toward the front, the high edge at the back
    out["85984"] = Part("85984", "85984", "Slope 30 1 x 2 x 2/3", "slope", 2, 1, 2, "none", 0, (1, 2))
    out["54200"] = Part("54200", "54200", "Slope 30 1 x 1 x 2/3", "slope", 1, 1, 2, "none", 0, (1, 2))
    out["3062b"] = Part("3062b", "3062b", "Brick 1 x 1 Round", "round", 1, 1, 3)
    out["4073"] = Part("4073", "6141", "Plate 1 x 1 Round", "round", 1, 1, 1)
    # jumpers: one stud in the middle, so what stands on them sits half a stud over
    out["3794b"] = Part("3794b", "3794b", "Plate 1 x 2 with 1 Centre Stud (jumper)", "jumper", 2, 1, 1, "centre")
    out["87580"] = Part("87580", "87580", "Plate 2 x 2 with 1 Centre Stud (jumper)", "jumper", 2, 2, 1, "centre")
    out["87087"] = Part("87087", "87087", "Brick 1 x 1 with Stud on 1 Side", "side", 1, 1, 3)
    return out


PARTS = _parts()
FILLS = {"brick": "brick", "plate": "plate", "tile": "tile"}
TURNS = {"front": 0, "right": 270, "back": 180, "left": 90, "0": 0, "90": 90, "180": 180, "270": 270}
# LDraw rotation for each turn: where the part's own +z (a slope's high back) goes
MATRIX = {0: "1 0 0 0 1 0 0 0 1", 90: "0 0 1 0 1 0 -1 0 0", 180: "-1 0 0 0 1 0 0 0 -1", 270: "0 0 -1 0 1 0 1 0 0"}
NUMBER = r"-?\d+(?:\.5)?"


def find_part(words: str) -> Part | None:
    """A part by number (3001) or name (`brick 2x4`, `plate 3 x 3`, `slope 45 2x2`, `jumper 2x2`)."""
    w = re.sub(r"\s*x\s*", " x ", words.strip().lower())
    w = re.sub(r"\s+", " ", w).strip()
    if w in PARTS:
        return PARTS[w]
    named = {re.sub(r"\s+", " ", p.name.lower()): p for p in PARTS.values()}
    if w in named:
        return named[w]
    w = w.replace(" x ", "x")
    m = re.fullmatch(r"(brick|plate|tile|jumper|slope 45|slope 30)\s+(\d+)\s*x\s*(\d+)", w)
    if not m:
        return None
    kind, a, b = m[1], int(m[2]), int(m[3])
    for p in PARTS.values():
        if kind.startswith("slope 45") and p.kind == "slope" and p.shift and {p.wide, p.deep} == {a, b}:
            return p
        if kind == "slope 30" and p.kind == "slope" and not p.shift and p.height == 2 and {p.wide, p.deep} == {a, b}:
            return p
        if p.kind == kind and {p.wide, p.deep} == {a, b}:
            return p
    return None


def find_colour(words: str) -> str | None:
    w = re.sub(r"[\s_-]+", " ", words.strip().lower())
    for name, ldraw, _, _ in SOLID + CLEAR:
        if w in (re.sub(r"[\s_-]+", " ", name.lower()), str(ldraw)):
            return name
    return None


@dataclass(frozen=True)
class Placed:
    """A part in the model. x and z are studs (half studs allowed: 2.5), the
    footprint's low corner; y is the plate its bottom sits on. Geometry below
    works in half studs."""
    part: Part
    colour: str
    x: float
    y: int
    z: float
    turn: int
    line: int = 0
    section: str = ""
    credit: str = ""  # who made it, from its line's `# credit:` comment (see lego_credit)

    @property
    def size(self) -> tuple[int, int]:
        """Footprint (along x, along z) in studs, after turning."""
        return (self.part.deep, self.part.wide) if self.turn in (90, 270) else (self.part.wide, self.part.deep)

    def _world(self, u: float, v: float) -> tuple[float, float]:
        """A point in half studs from the part's own low corner, turned, in half studs from the model's origin."""
        W, D = 2 * self.part.wide, 2 * self.part.deep
        X, Z = {0: (u, v), 180: (W - u, D - v), 90: (v, W - u), 270: (D - v, u)}[self.turn]
        return round(2 * self.x) + X, round(2 * self.z) + Z

    def foot(self) -> set:
        """The half-stud squares it covers."""
        dx, dz = self.size
        hx, hz = round(2 * self.x), round(2 * self.z)
        return {(hx + i, hz + j) for i in range(2 * dx) for j in range(2 * dz)}

    def cells(self):
        return [(x, self.y + k, z) for x, z in self.foot() for k in range(self.part.height)]

    def shape(self):
        """The cells it fills, with a slope's face cut away (for pictures)."""
        if not self.part.profile:
            return self.cells()
        out = []
        for a in range(2 * self.part.wide):
            for b in range(2 * self.part.deep):
                X, Z = self._world(a + .5, b + .5)
                out += [(math.floor(X), self.y + k, math.floor(Z)) for k in range(self.part.profile[b])]
        return out

    def top_studs(self) -> list[tuple[float, float]]:
        return [self._world(u, v) for u, v in self.part.stud_points()]


def merge(studs: set, kind: str, reverse: bool = False, cross: bool = False) -> list[tuple]:
    """Cover the studs with the fewest parts of a kind: [(part, x, z, dx, dz)].
    `reverse` starts from the far corner (so joints move from layer to
    layer), `cross` lays long sides along z first."""
    if not studs:
        return []
    if reverse:
        hx, hz = max(x for x, _ in studs), max(z for _, z in studs)
        flipped = merge({(hx - x, hz - z) for x, z in studs}, kind, cross=cross)
        return [(p, hx - x - dx + 1, hz - z - dz + 1, dx, dz) for p, x, z, dx, dz in flipped]
    sizes = sorted(((p.deep, p.wide, p) for p in PARTS.values() if p.kind == kind), key=lambda s: -s[0] * s[1])
    free = set(studs)
    out = []
    for x, z in sorted(studs, key=(lambda c: c) if cross else (lambda c: (c[1], c[0]))):
        if (x, z) not in free:
            continue
        for short, long, part in sizes:
            shapes = [(short, long), (long, short)] if cross else [(long, short), (short, long)]
            done = False
            for dx, dz in dict.fromkeys(shapes):
                spot = {(x + i, z + j) for i in range(dx) for j in range(dz)}
                if spot <= free:
                    free -= spot
                    out.append((part, x, z, dx, dz))
                    done = True
                    break
            if done:
                break
    return out


def placed_from(part: Part, colour: str, x: float, y: int, z: float, dx: int, dz: int, line: int = 0,
                section: str = "", credit: str = "") -> Placed:
    turn = 0 if (dx, dz) == (part.wide, part.deep) else 90
    return Placed(part, colour, x, y, z, turn, line, section, credit)


class BrickError(ValueError):
    pass


def _num(w: str) -> float:
    v = float(w)
    return int(v) if v == int(v) else v


def parse(text: str, extras: list | None = None) -> tuple[str | None, list[Placed], list[str]]:
    """(name, placed parts, problems) from a brick file. `extra` lines (parts
    the bridge cannot place: wheels, tyres, minifigures...) go into `extras`
    as (number, description, colour, count)."""
    name, out, problems = None, [], []
    fill_count, section = 0, ""
    for n, raw in enumerate(text.splitlines(), 1):
        if raw.lstrip().startswith("# name:"):
            name = raw.split(":", 1)[1].strip()
            continue
        line, _, comment = raw.partition("#")
        line = line.strip()
        if not line:
            continue
        credit = comment.strip()[len("credit:"):].strip() if comment.strip().lower().startswith("credit:") else ""
        words = line.split()
        try:
            if words[0] == "extra":
                if len(words) < 4 or not re.fullmatch(r"[0-9a-z][0-9a-z.-]*", words[1].lower()) \
                        or not re.fullmatch(r"\d+", words[-1]):
                    raise BrickError("extra needs a part number, a colour and a count: extra 55981 Black 4")
                colour = find_colour(" ".join(words[2:-1]))
                if colour is None:
                    raise BrickError(f"no colour '{' '.join(words[2:-1])}'")
                desc = raw.split("#", 1)[1].strip() if "#" in raw else "extra part"
                if extras is not None:
                    extras.append((words[1], desc, colour, int(words[-1])))
            elif words[0] == "section":
                section = " ".join(words[1:]) or f"line {n}"
            elif words[0] == "part":
                at = next(i for i in range(2, len(words) - 2) if all(re.fullmatch(NUMBER, w) for w in words[i:i + 3]))
                split = next((k for k in range(2, at) if find_part(" ".join(words[1:k]))
                              and find_colour(" ".join(words[k:at]))), None)
                if split is None:
                    if not any(find_part(" ".join(words[1:k])) for k in range(2, at + 1)):
                        raise BrickError(f"no part '{' '.join(words[1:at])}' in the catalogue (see `brick-model`)")
                    raise BrickError(f"'{' '.join(words[1:at])}' is not a part followed by a LEGO colour")
                part, colour = find_part(" ".join(words[1:split])), find_colour(" ".join(words[split:at]))
                x, y, z = (_num(w) for w in words[at:at + 3])
                if y != int(y):
                    raise BrickError("y is a whole number of plates")
                rest = words[at + 3:]
                turn = TURNS.get(rest[0].lower()) if rest else 0
                if turn is None:
                    raise BrickError(f"'{rest[0]}' is not front, right, back, left, 0, 90, 180 or 270")
                out.append(Placed(part, colour, x, int(y), z, turn, n, section, credit))
            elif words[0] == "fill":
                kind = words[1].lower()
                if kind not in FILLS:
                    raise BrickError(f"fill makes brick, plate or tile, not '{words[1]}'")
                nums_at = next(i for i in range(2, len(words)) if re.fullmatch(NUMBER, words[i]))
                colour = find_colour(" ".join(words[2:nums_at]))
                if colour is None:
                    raise BrickError(f"no colour '{' '.join(words[2:nums_at])}'")
                vals = [_num(w) for w in words[nums_at:]]
                if len(vals) not in (5, 6):
                    raise BrickError("fill needs x1 y z1 x2 z2 and optionally layers")
                x1, y, z1, x2, z2 = vals[:5]
                layers = int(vals[5]) if len(vals) == 6 else 1
                (x1, x2), (z1, z2) = sorted((x1, x2)), sorted((z1, z2))
                if (x2 - x1) % 1 or (z2 - z1) % 1 or y != int(y):
                    raise BrickError("a fill's corners are a whole number of studs apart, and y is whole plates")
                studs = {(x, z) for x in range(int(x2 - x1) + 1) for z in range(int(z2 - z1) + 1)}
                h = 3 if kind == "brick" else 1
                for k in range(layers):
                    odd = (fill_count + k) % 2 == 1
                    for part, x, z, dx, dz in merge(studs, kind, reverse=odd, cross=odd):
                        out.append(placed_from(part, colour, x1 + x, int(y) + k * h, z1 + z, dx, dz, n, section,
                                               credit))
                fill_count += layers
            else:
                raise BrickError(f"a line starts with part, fill, section or extra, not '{words[0]}'")
        except BrickError as e:
            problems.append(f"line {n}: {e}")
        except (StopIteration, ValueError, IndexError):
            problems.append(f"line {n}: can't read '{line}' (part <part> <colour> <x> <y> <z> [turn], "
                            "fill <brick|plate|tile> <colour> <x1> <y> <z1> <x2> <z2> [layers], or section <name>)")
    return name, out, problems


def check(parts: list[Placed]) -> tuple[list[str], list[list[Placed]]]:
    """(problems, pieces): parts sharing space or sitting on studs that hit
    their walls, and the model split into the groups of parts held together
    (one group when it holds). A stud under a part holds it where the part
    can take a stud: under one of its own studs' places, in the tube between
    four of them (parts 2 wide or more both ways), or between two along a
    1-wide part. A stud anywhere else under it, edges included, hits a wall:
    the part cannot sit there. A section (`section` in the file) is built to
    lift off: it holds to what is below by resting on it, studs or not."""
    owner, overlaps = {}, []
    for i, p in enumerate(parts):
        for c in p.cells():
            if c in owner:
                q = parts[owner[c]]
                overlaps.append(f"line {p.line} ({p.part.name}) overlaps line {q.line} ({q.part.name}) "
                                f"at stud {c[0] / 2:g} {c[2] / 2:g}, plate {c[1]}")
                break
            owner[c] = i
    parent = list(range(len(parts)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    studs = {}
    for i, p in enumerate(parts):
        for s in p.top_studs():
            studs[(p.y + p.part.height, s[0], s[1])] = i
    tops = {}
    for i, p in enumerate(parts):
        for x, z in p.foot():
            tops[(p.y + p.part.height, x, z)] = i
    for i, p in enumerate(parts):
        hx, hz = round(2 * p.x), round(2 * p.z)
        dx, dz = p.size
        W, D = 2 * dx, 2 * dz
        clash = None
        for X in range(hx, hx + W + 1):          # every point under the footprint, edges too, in half studs
            for Z in range(hz, hz + D + 1):
                j = studs.get((p.y, X, Z))
                if j is None:
                    continue
                u, v = X - hx, Z - hz
                inside = 0 < u < W and 0 < v < D
                takes = inside and ((u % 2 and v % 2) or (not u % 2 and not v % 2 and dx >= 2 and dz >= 2)
                                    or (dx == 1 and u == 1 and not v % 2) or (dz == 1 and v == 1 and not u % 2))
                if takes:
                    parent[find(i)] = find(j)
                elif clash is None:
                    clash = (j, X, Z)
        if clash:
            q = parts[clash[0]]
            overlaps.append(f"line {p.line} ({p.part.name}) sits on a stud of line {q.line} ({q.part.name}) "
                            f"that hits its wall at stud {clash[1] / 2:g} {clash[2] / 2:g}, plate {p.y}: "
                            "a part half a stud over needs a jumper under it")
        if p.section:  # a section rests on what is under it
            for x, z in p.foot():
                j = tops.get((p.y, x, z))
                if j is not None and parts[j].section != p.section:
                    parent[find(i)] = find(j)
    groups = {}
    for i, p in enumerate(parts):
        groups.setdefault(find(i), []).append(p)
    return overlaps, sorted(groups.values(), key=len, reverse=True)


def ldraw(parts: list[Placed], name: str, note: str = "", credits: list[str] | None = None,
          head: list[str] = ()) -> str:
    """The model as LDraw, one step for each plate level a part starts at. `credits`, one per
    part: a `0 // credit: ...` comment before it; `head`: comment lines at the top (source, director)."""
    lines = [f"0 {name}", f"0 Name: {name}.ldr", "0 Author: Craft with Claude (bridge lego)"]
    if note:
        lines.append(f"0 // {note}")
    lines += [f"0 // {h}" for h in head]
    lines.append("")
    who = {id(p): c for p, c in zip(parts, credits)} if credits else {}
    for y in sorted({p.y for p in parts}):
        for p in sorted((p for p in parts if p.y == y), key=lambda p: (p.z, p.x)):
            if who.get(id(p)):
                lines.append(f"0 // credit: {who[id(p)]}")
            dx, dz = p.size
            cx, cz = (p.x + dx / 2) * STUD, (p.z + dz / 2) * STUD
            if p.part.shift:  # the origin sits off the footprint's centre, along the part's own z
                sx, sz = {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}[p.turn]
                cx, cz = cx + sx * p.part.shift, cz + sz * p.part.shift
            top = -(p.y + p.part.height) * PLATE
            lines.append(f"1 {COLOUR[p.colour][1]} {cx:g} {top} {cz:g} {MATRIX[p.turn]} {p.part.ldraw}.dat")
        lines.append("0 STEP")
    return "\n".join(lines) + "\n"


def parts_list(parts: list[Placed], extras=()) -> list[tuple]:
    """[(number, name, colour, count)], most first, extras included."""
    count = {}
    for p in parts:
        key = (p.part.number, p.part.name, p.colour)
        count[key] = count.get(key, 0) + 1
    for number, desc, colour, n in extras:
        key = (number, desc, colour)
        count[key] = count.get(key, 0) + n
    return sorted(((a, b, c, q) for (a, b, c), q in count.items()), key=lambda t: (-t[3], t[0], t[2]))


def bricklink_xml(rows) -> str:
    items = "".join(f"<ITEM><ITEMTYPE>P</ITEMTYPE><ITEMID>{n}</ITEMID><COLOR>{COLOUR[c][2]}</COLOR>"
                    f"<MINQTY>{q}</MINQTY></ITEM>\n" for n, _, c, q in rows)
    return f"<INVENTORY>\n{items}</INVENTORY>\n"


def bounds(parts: list[Placed]) -> tuple:
    """Lowest and highest cell, in half studs and plates."""
    cells = [c for p in parts for c in p.cells()]
    lo = tuple(min(c[i] for c in cells) for i in range(3))
    hi = tuple(max(c[i] for c in cells) for i in range(3))
    return lo, hi


def size_mm(parts: list[Placed]) -> tuple[float, float, float]:
    (x0, y0, z0), (x1, y1, z1) = bounds(parts)
    return (x1 - x0 + 1) * 4.0, (z1 - z0 + 1) * 4.0, round((y1 - y0 + 1) * 3.2, 1)


def pictures(parts: list[Placed]) -> dict[str, list]:
    """Front (from -z), side (from +x) and top views as rows of RGB: a stud is
    10 pixels wide, a plate 4 pixels high, true to the parts' proportions;
    slopes are drawn with their faces cut away."""
    (x0, y0, z0), (x1, y1, z1) = bounds(parts)
    cell = {}
    for p in parts:
        for c in p.shape():
            cell[c] = _rgb(COLOUR[p.colour][3])
    sky = (236, 240, 244)
    views = {}
    front = [[next((cell[(x, y, z)] for z in range(z0, z1 + 1) if (x, y, z) in cell), sky) for x in range(x0, x1 + 1)]
             for y in range(y1, y0 - 1, -1)]
    side = [[next((cell[(x, y, z)] for x in range(x1, x0 - 1, -1) if (x, y, z) in cell), sky)
             for z in range(z0, z1 + 1)] for y in range(y1, y0 - 1, -1)]
    top = [[next((cell[(x, y, z)] for y in range(y1, y0 - 1, -1) if (x, y, z) in cell), sky)
            for x in range(x0, x1 + 1)] for z in range(z1, z0 - 1, -1)]
    for name, rows, sy in (("front", front, 4), ("side", side, 4), ("top", top, 5)):
        views[name] = [[px for px in row for _ in range(5)] for row in rows for _ in range(sy)]
    return views


def write(parts: list[Placed], stem: str, out: Path, note: str = "", extras=(), credits=None, head=()) -> dict:
    """Write the model, its lists and pictures; return the figures."""
    from .survey import png
    out.mkdir(parents=True, exist_ok=True)
    rows = parts_list(parts, extras)
    (out / f"{stem}.ldr").write_text(ldraw(parts, stem, note, credits, head))
    (out / f"{stem}.bricklink.xml").write_text(bricklink_xml(rows))
    with (out / f"{stem}.parts.csv").open("w", newline="") as fh:
        table = csv.writer(fh)
        table.writerow(["part", "description", "colour", "ldraw_colour", "bricklink_colour", "quantity"])
        table.writerows([n, d, c, COLOUR[c][1], COLOUR[c][2], q] for n, d, c, q in rows)
    for view, rgb in pictures(parts).items():
        (out / f"{stem}.{view}.png").write_bytes(png(rgb))
    (x0, y0, z0), (x1, y1, z1) = bounds(parts)
    return {"parts": len(parts), "extras": sum(e[3] for e in extras), "lots": len(rows), "colours": len({c for _, _, c, _ in rows}),
            "studs": ((x1 - x0 + 1) / 2, (z1 - z0 + 1) / 2), "plates": y1 - y0 + 1, "mm": size_mm(parts)}


def report(name: str, figures: dict, overlaps: list[str], groups: list[list[Placed]]) -> list[str]:
    w, d, h = figures["mm"]
    lines = [f"{name}: {figures['parts']:,} parts in {figures['lots']} lots, {figures['colours']} colours, "
             f"{figures['studs'][0]:g} x {figures['studs'][1]:g} studs and {figures['plates']} plates high, "
             f"{w / 10:.1f} x {d / 10:.1f} x {h / 10:.1f} cm"]
    if figures.get("extras"):
        lines.append(f"Plus {figures['extras']} extra parts (`extra` lines) on the lists, not placed or checked.")
    if overlaps:
        lines.append(f"{len(overlaps)} overlaps, e.g. " + "; ".join(overlaps[:3]))
    if len(groups) > 1:
        loose = groups[1:]
        lines.append(f"It falls into {len(groups)} separate pieces. Not held to the main one: " + "; ".join(
            f"line {g[0].line} ({len(g)} part{'s' if len(g) > 1 else ''}, {g[0].part.name} at stud "
            f"{g[0].x} {g[0].z}, plate {g[0].y})" for g in loose[:6]) + (" ..." if len(loose) > 6 else ""))
    return lines


# -- the command -------------------------------------------------------------

def cmd_lego(args) -> None:
    """Check a brick file and write its model, parts lists and pictures; or turn
    a Minecraft build into a brick file first (see lego_convert). Either way, write
    who made each part (lego_credit): <name>.credits.json and credit lines in the .ldr."""
    from . import ledger, lego_credit
    from .common import shown
    path = Path(args.file) if args.file else None
    extras: list = []
    if path and path.suffix == ".brick":
        text = path.read_text(encoding="utf-8")
        name, parts, problems = parse(text, extras)
        head, bad = lego_credit.header(text)
        problems += bad
        name = args.name or name or path.stem
        note = f"from {shown(path)}"
        per, chains = lego_credit.designed(head, parts)
        extra = {"file": str(shown(path))}
    else:
        from .lego_convert import from_minecraft
        info: dict = {}
        name, parts, note, notes = from_minecraft(args, info)
        if notes:
            print("\n".join(notes))
        problems = []
        per, chains = lego_credit.conversion(info, parts) if parts else ([], {})
        k, budget = info.get("k", 1), info.get("budget")
        made = {}
        for d in per:
            for m, n in d.items():
                made[m] = made.get(m, 0) + n
        head = {"source": info["source"], "world": info.get("world"),
                "shrink": (f"{k}x each way, to fit {budget:,} parts" if k > 1 else
                           f"none (fits {budget:,} parts at full size)" if budget else "none"),
                "directed by": DIRECTOR,
                "built by": ", ".join(m for m, _ in sorted(made.items(), key=lambda kv: -kv[1]))}
        head = {k: v for k, v in head.items() if v}
        extra = {"scale": info.get("scale"), "hollow": bool(info.get("hollow")), "shrink_k": k, "budget": budget,
                 "converted_by": "bridge lego (no designer: a part per block's worth of studs)"}
        brick = Path("out") / f"{ledger.slug(name)}.brick"
        brick.parent.mkdir(exist_ok=True)
        brick.write_text(brick_text(name, parts, note, head, [lego_credit.credit_text(d) for d in per]))
        print(f"Wrote {shown(brick)}: the parts as a brick file, to refine")
    if problems:
        print("\n".join(problems))
    if not parts:
        raise SystemExit("No parts to build.")
    stem = ledger.slug(name)
    overlaps, groups = check(parts)
    figures = write(parts, stem, Path("out"), note, extras, [lego_credit.credit_text(d) for d in per],
                    [f"{k}: {v}" for k, v in head.items()])
    rec = lego_credit.record(name, parts, per, chains, head, extra)
    lego_credit.write(Path("out") / f"{stem}.credits.json", rec)
    print("\n".join(report(name, figures, overlaps, groups)))
    print(lego_credit.summary(rec))
    print(f"Wrote {shown(Path('out') / (stem + '.ldr'))} (open in BrickLink Studio or LeoCAD), the BrickLink "
          f"wanted list {stem}.bricklink.xml, {stem}.parts.csv, who made each part {stem}.credits.json, and "
          f"pictures {stem}.front.png, .side.png, .top.png. Check each part is made in its colour before ordering.")
    if getattr(args, "credentials", False):
        from . import credentials
        done = credentials.sign(stem)
        if done:
            print(f"Content Credentials on the {len(done)} pictures (read one with `c2patool {shown(done[0])}`). "
                  + credentials.UNTRUSTED)
    if problems or overlaps:
        raise SystemExit(1)


def brick_text(name: str, parts: list[Placed], note: str = "", head: dict | None = None,
               credits: list[str] | None = None) -> str:
    """A brick file that places these parts: its source lines (`# source:` ...) at the top, and
    each part's `# credit:` when given."""
    from .credit_report import HEADER
    turn = {0: "front", 90: "left", 180: "back", 270: "right"}
    lines = [f"# name: {name}"] + ([f"# {HEADER}"] if head else []) + ([f"# {note}"] if note else [])
    lines += [f"# {k}: {v}" for k, v in (head or {}).items()]
    who = {id(p): c for p, c in zip(parts, credits)} if credits else {}
    for p in sorted(parts, key=lambda p: (p.y, p.z, p.x)):
        line = f"part {p.part.number} {p.colour} {p.x:g} {p.y} {p.z:g}" + (f" {turn[p.turn]}" if p.turn else "")
        lines.append(line + (f"  # credit: {who[id(p)]}" if who.get(id(p)) else ""))
    return "\n".join(lines) + "\n"
