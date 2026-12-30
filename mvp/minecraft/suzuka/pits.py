"""The pit building of Suzuka, its pit wall stands and the paddock behind it: layer `pits`.

  pits.py            the whole layer
Sizes: data/heights/suzuka/heights.json and the 2009 drawings as read in noribento-suzuka-3d (PIT_BUILDING, PADDOCK_BUILDINGS ...).
Its `s` (metres past the finish line of the lap, minus = before it) is x = 480 + 2 s here; its lateral is z = -2 lateral.
Heights `h` below are blocks above a part's own ground floor: h 1 is the first block a person stands in.
"""
import os, sys
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit import CLS, OWN, SURROUND, Layer, Site, features, inside

S, L, rng = Site(), Layer("pits", "keralis"), np.random.default_rng(1962)
CIRC = {p["id"]: g for p, g in features()}
SUR = {p["id"]: g for p, g in features(SURROUND) if p.get("id")}
top = lambda x, z: S.at("top", x, z).astype(int)
own = lambda x, z: S.at("own", x, z)
X = lambda s: 480 + 2 * (s - 5807 if s > 2900 else s)

# ---------------------------------------------------------------- blocks
WHITE, PANEL, GREY, DARK, BLACK = "smooth_quartz", "clay", "smooth_stone", "gray_concrete", "black_concrete"
SILVER, APRON, ASPHALT, LINE = "iron_block", "light_gray_concrete", "cyan_terracotta", "calcite"
GLASS, TINT, PANE, LAMP = "light_gray_stained_glass", "gray_stained_glass", "light_gray_stained_glass_pane", "sea_lantern"
ROOF, ROOFS, WHITES = "smooth_stone", "smooth_stone_slab", "smooth_quartz_slab"
SEAT = "polished_blackstone_stairs"
stair = lambda n, f, half="bottom": f"{n}[facing={f},half={half}]"
slab = lambda n, t="bottom": f"{n}[type={t}]"
RED, BLUE = "red_concrete", "blue_concrete"

# ---------------------------------------------------------------- lettering: a 5-row face, 4 wide
FONT = {k: v.split("/") for k, v in dict(
    A=".##./#..#/####/#..#/#..#", B="###./#..#/###./#..#/###.", C=".###/#.../#.../#.../.###", D="###./#..#/#..#/#..#/###.", E="####/#.../###./#.../####",
    F="####/#.../###./#.../#...", G=".###/#.../#.##/#..#/.###", H="#..#/#..#/####/#..#/#..#", I="#/#/#/#/#", J="...#/...#/...#/#..#/.##.", K="#..#/#.#./##../#.#./#..#",
    L="#.../#.../#.../#.../####", M="#...#/##.##/#.#.#/#...#/#...#", N="#..#/##.#/#.##/#..#/#..#", O=".##./#..#/#..#/#..#/.##.", P="###./#..#/###./#.../#...", R="###./#..#/###./#.#./#..#",
    S=".###/#.../.##./...#/###.", T="#####/..#../..#../..#../..#..", U="#..#/#..#/#..#/#..#/.##.", V="#...#/#...#/#...#/.#.#./..#..", W="#...#/#...#/#.#.#/##.##/#...#",
    X="#..#/#..#/.##./#..#/#..#", Y="#...#/.#.#./..#../..#../..#..", Z="####/..#./.#../#.../####").items()}
FONT.update({k: v.split("/") for k, v in {"0": "###/#.#/#.#/#.#/###", "1": ".#./##./.#./.#./###", "2": "###/..#/###/#../###", "3": "###/..#/###/..#/###", "4": "#.#/#.#/###/..#/..#", "5": "###/#../###/..#/###",
             "6": "###/#../###/#.#/###", "7": "###/..#/..#/.#./.#.", "8": "###/#.#/###/#.#/###", "9": "###/#.#/###/..#/###", " ": "../../../../.."}.items()})

def word(s):
    rows = [".".join(FONT[c][r] for c in s) for r in range(5)]
    return np.array([[c == "#" for c in r] for r in rows])

def write(s, x, y, z, block, seen="pit", mid=True, rows=None):
    """Lettering on a wall across z. x: its middle (or its left end), y: its top row. seen='pit': read from -z; 'paddock': from +z."""
    m = word(s) if isinstance(s, str) else s
    r, c = np.nonzero(m); w = m.shape[1]; d = -1 if seen == "pit" else 1
    x0 = x - d * (w - 1) / 2 if mid else x
    L.put(np.floor(x0 + 0.5) + d * c, y - r, z, block)
    return w

def paint(s, x, y, z, block, d=-1):
    """Lettering on the ground, read by someone looking to +z (d=-1) or -z (d=1); x its middle, z its row nearest the reader's feet."""
    m = word(s) if isinstance(s, str) else s
    r, c = np.nonzero(m); h, w = m.shape
    xx, zz = int(np.floor(x - d * (w - 1) / 2 + 0.5)) + d * c, z - d * (h - 1 - r)
    L.put(xx, y if y is not None else top(xx, zz), zz, block)

# ---------------------------------------------------------------- ground helpers
def pave(x, z, block, y=None):
    L.put(x, top(x, z) if y is None else y, z, block)

def grid(x0, x1, z0, z1):
    g = np.mgrid[int(x0):int(x1) + 1, int(z0):int(z1) + 1]; return g[0].ravel(), g[1].ravel()

def plinth(x, z, F, block=GREY, floor=None, deep=3):
    """A level floor at F over the ground: filled below, cleared above."""
    t = top(x, z)
    L.columns(x, z, np.minimum(t, F) - deep, F - 1, block)
    m = t > F
    if m.any(): L.columns(x[m], z[m], F + 1, t[m] + 2, "air")
    L.put(x, F, z, floor or block)

def ramp(x0, x1, z0, d, F, block=APRON, sl="smooth_stone_slab", reach=30):
    """From a door sill at height F (its first outside row z0) out over the ground along z in direction d, half a block a row."""
    for x in range(x0, x1 + 1):
        h = 2 * F
        for i in range(reach):
            z = z0 + d * i; t = int(top(x, z)); gap = 2 * t - h
            if i:
                if abs(gap) == 0: break
                h += int(np.sign(gap))
            y = h // 2
            if t > y: L.columns(x, z, y + 1, t + 2, "air")
            L.columns(x, z, min(t, y) - 2, y, block)
            if h % 2: L.put(x, y + 1, z, slab(sl))
            if h == 2 * t and i: break

def tree(x, z, y, kind="cherry", r=3, h=5):
    L.columns(x, z, y + 1, y + h, f"{kind}_log[axis=y]")
    g = np.mgrid[-r:r + 1, -2:3, -r:r + 1].reshape(3, -1)
    m = (g[0] ** 2 + g[2] ** 2) / (r + 0.3) ** 2 + (g[1] / 2.4) ** 2 < 1 - 0.25 * rng.random(g.shape[1])
    m &= ~((g[0] == 0) & (g[2] == 0) & (g[1] < 1))
    L.put(x + g[0][m], y + h + g[1][m], z + g[2][m], f"{kind}_leaves[persistent=true]")

def lamp(x, z, d=1, h=16, y=None):
    """The paddock's street lamp: an 8 m pole with a cobra head, reaching along z."""
    y = int(top(x, z)) if y is None else y
    L.put(x, y + 1, z, GREY); L.columns(x, z, y + 2, y + h, "andesite_wall")
    L.put(x, y + h + 1, [z, z + d, z + 2 * d], GREY); L.put(x, y + h, z + 2 * d, LAMP)

# ================================================================ the pit building
# Stretches of the building along x, each on its own level floor F (the ground falls 2.8 %).
lane = lambda x: top(x, 49)
TEAMS = [  # from the pit exit (Turn 1 end), last season's order: name on the garage wall, wall colour, trim, letters
    ("MCLAREN", "orange_concrete", BLACK, BLACK), ("MERCEDES", BLACK, "cyan_concrete", "light_gray_concrete"), ("RED BULL", BLUE, RED, "yellow_concrete"),
    ("FERRARI", RED, "yellow_concrete", WHITE), ("WILLIAMS", BLUE, "light_blue_concrete", WHITE), ("VCARB", WHITE, BLUE, BLUE),
    ("ASTON", "green_concrete", "lime_concrete", WHITE), ("HAAS", WHITE, RED, BLACK), ("AUDI", "light_gray_concrete", RED, BLACK),
    ("ALPINE", "light_blue_concrete", "pink_concrete", WHITE), ("CADILLAC", BLACK, WHITE, WHITE), None]
SEG = [dict(kind="pod", x0=-26, x1=29), dict(kind="core", x0=30, x1=45), dict(kind="media", x0=46, x1=115)]
_x, _b = 116, 11
for n in "bc bb c bb c bb c bb c bb c b i n".replace(" ", ""):
    if n == "b" and _b >= 0:
        SEG.append(dict(kind="bay", x0=_x, x1=_x + 37, team=_b)); _x += 38; _b -= 1
    elif n == "c":
        SEG.append(dict(kind="core", x0=_x, x1=_x + 13)); _x += 14
    elif n == "i":
        SEG.append(dict(kind="info", x0=_x, x1=663)); _x = 664
    elif n == "n":
        SEG.append(dict(kind="nose", x0=_x, x1=687))
for g in SEG:
    g["F"] = int(np.rint(np.mean(lane(np.arange(max(g["x0"], -20), min(g["x1"], 678) + 1)))))
SEG[1]["F"] = SEG[0]["F"] = 75; SEG[2]["F"] = 74
for a, b in zip(SEG[3:], SEG[2:]): a["F"] = max(min(a["F"], b["F"]), b["F"] - 1)
SEG[-1]["F"] = SEG[-2]["F"]
at_x = lambda x: next(g for g in SEG if g["x0"] <= x <= g["x1"])

def B(g, x0, h0, z0, x1, h1, z1, block):
    L.box(x0, g["F"] + h0, z0, x1, g["F"] + h1, z1, block)

FRONT, DOOR, BACK, REAR = 50, 57, 103, 112         # the terrace edge, the shutter line, the garages' back wall, the rear gallery's edge

# ---- floors, stepped terraces and galleries: the same section all along
def section(g, x0, x1, terrace=True):
    x, z = grid(x0, x1, DOOR - 1, BACK + 1)
    plinth(x, z, g["F"], GREY)
    B(g, x0, 10, FRONT, x1, 10, REAR, GREY)                                       # second floor, terrace and rear gallery
    B(g, x0, 9, REAR, x1, 12, REAR, WHITE)                                        # the lower white band of the back
    B(g, x0, 9, FRONT + 1, x1, 9, DOOR - 1, WHITE)
    if terrace:
        for i, z in enumerate(range(DOOR, DOOR + 8, 2)):                          # third floor: five stepped rows, then the deck
            B(g, x0, 15 + i, z, x1, 16 + i, z + 1, GREY)
        B(g, x0, 19, DOOR + 8, x1, 19, DOOR + 8, GREY)
        B(g, x0, 20, DOOR + 8, x1, 20, BACK + 5, GREY)
        B(g, x0, 15, DOOR - 1, x1, 19, DOOR - 1, WHITE)
    B(g, x0, 19, BACK + 5, x1, 22, BACK + 5, WHITE)                               # the upper white band
    B(g, x0, 20, BACK + 1, x1, 20, BACK + 5, GREY)

def step_down(g, n, bands):
    """Where the next stretch lies a block lower: a half step on its first column, for every floor people walk."""
    if g["F"] - n["F"] < 1: return
    for h, z0, z1 in bands: L.box(n["x0"], n["F"] + h + 1, z0, n["x0"], n["F"] + h + 1, z1, ROOFS + "[type=bottom]")

def table(x, y, z, seat="gray", top_="birch"):
    L.put(x, y, z, "spruce_fence"); L.put(x, y + 1, z, "white_carpet")
    L.put(x - 1, y, z, stair("quartz_stairs", "west")); L.put(x + 1, y, z, stair("quartz_stairs", "east"))

def ceiling(g, x0, x1, z0, z1, h, dx=8, dz=8):
    xx, zz = np.meshgrid(np.arange(x0 + dx // 2, x1, dx), np.arange(z0 + dz // 2, z1, dz)); L.put(xx, g["F"] + h, zz, LAMP)

def seats(g, x0, x1, h, z, aisles, up=False):
    x = np.arange(x0, x1 + 1); a = np.isin(x, aisles)
    L.put(x[~a], g["F"] + h, z, stair(SEAT, "south"))
    if up: L.put(x[a], g["F"] + h, z, stair("smooth_quartz_stairs", "south"))

# ---- one garage block: four pits, a hospitality room and its terraces
ORANGE, GREEN = "orange_concrete", "green_concrete"
LOWER = [  # the boards from the Turn 1 end, names and colours from photographs 8, 13 (2020s) and 60, 58 (2009): letters, ground, ink
    ("POKKA SAPPORO", WHITE, RED), ("NGK", RED, WHITE), ("STANLEY", ORANGE, WHITE), ("DENSO", WHITE, RED), ("NIPPO", GREEN, WHITE), ("NGK", RED, WHITE), ("KOCHIRA RACING", DARK, WHITE),
    ("HONDA CARS", WHITE, BLACK), ("NGK", RED, WHITE), ("HONDA", WHITE, RED), ("DREAM", "blue_concrete", WHITE), ("FCC", WHITE, BLUE)]
UPPER = [("MUFG", WHITE, RED), ("RAYS", BLUE, WHITE), ("MID", ORANGE, WHITE), ("HONDA TECHNO FORT", WHITE, BLACK), ("DOCOMO", RED, WHITE), ("SUBARU", BLUE, WHITE), ("SHOWA", WHITE, RED), ("NISSIN", WHITE, BLUE),
         ("MODULO", DARK, WHITE), ("HONDA ACCESS", WHITE, RED), ("SHOWA", RED, WHITE), ("HONDA RACING", WHITE, RED), ("NISMO", BLACK, WHITE)]

def boards(names, x1, x0, z, low, letters, top_):
    """A run of lettered boards from x1 down to x0. Each hangs level; low, letters, top_: its lowest row, its letters' top row and its own top, above the floor."""
    w = [word(n).shape[1] for n, _, _ in names]; spare = x1 - x0 + 1 - sum(w); assert spare >= 3 * len(w), (spare, len(w))
    pad = [spare // len(w) + (i < spare % len(w)) for i in range(len(w))]; x = x1
    for (n, ground, ink), k, q in zip(names, w, pad):
        a = x - k - q + 1; F = max(at_x(v)["F"] for v in (a, x))
        for v in range(a, x + 1): L.box(v, at_x(v)["F"] + low, z, v, F + top_, z, ground if v > a else GREY)
        write(n, (a + 1 + x) / 2, F + letters, z, ink); x = a - 1

PIERS = (0, 9, 19, 28, 37)

def garage(g):
    x0, x1, F = g["x0"], g["x1"], g["F"]; t = TEAMS[g["team"]]; b = g["team"]
    wall, trim, ink = (t[1], t[2], t[3]) if t else (WHITE, PANEL, DARK)
    lo, hi = x0, x1
    B(g, x0, 0, DOOR, x1, 0, BACK, WHITE if t else GREY)                          # a clean pale floor
    B(g, x0 + 1, 0, DOOR, x1 - 1, 0, DOOR + 1, wall if wall != WHITE else trim)   # the team's band along its front edge
    for x in (x0, x1): B(g, x, 1, DOOR, x, 9, BACK, WHITE)
    for p in PIERS:
        B(g, x0 + p, 1, DOOR, x0 + p, 9, DOOR, GREY); L.put(x0 + p, F + 4, DOOR - 1, BLACK)
    B(g, x0, 7, DOOR, x1, 9, DOOR, PANEL)                                         # the shutter boxes over the doors
    B(g, x0, 7, DOOR, x1, 7, DOOR, GREY)
    # numbers of the pits: 1 at the Turn 1 end
    for i, (p, q) in enumerate(zip(PIERS, PIERS[1:])):
        n = 4 * b + 4 - i; m = x0 + (p + q) / 2
        paint(str(n), m, F, DOOR + 7, DARK if t else BLACK)
    if t is None: B(g, x0 + 1, 3, DOOR, x0 + 8, 6, DOOR, "light_gray_concrete")    # one shutter of the empty block half down
    # the working room and the shop behind it
    P = 82
    B(g, x0 + 1, 1, P, x1 - 1, 9, P, wall); B(g, x0 + 1, 1, P, x1 - 1, 1, P, trim)
    for d in (x0 + 5, x1 - 7): B(g, d, 1, P, d + 2, 3, P, "air")
    if t: write(t[0], (x0 + x1) / 2, F + 9, P, ink)
    for h, zz in ((9, (61, 66, 72, 78, 88, 95)),):
        for z in zz: B(g, x0 + 3, h, z, x1 - 3, h, z, WHITE); B(g, x0 + 5, h, z, x0 + 15, h, z, LAMP); B(g, x1 - 15, h, z, x1 - 5, h, z, LAMP)
    B(g, x0 + 1, 9, DOOR + 1, x1 - 1, 9, DOOR + 1, WHITE)
    if t:
        for sx, f in ((x0 + 1, 1), (x1 - 1, -1)):                                 # tool cabinets, screens and tyre racks along the walls
            B(g, sx, 1, 63, sx, 2, 72, wall if wall != WHITE else DARK); B(g, sx, 3, 63, sx, 3, 72, GREY)
            B(g, sx, 5, 65, sx, 6, 70, BLACK); B(g, sx, 1, 74, sx, 1, 80, BLACK); B(g, sx, 2, 74, sx, 2, 80, slab(GREY + "_slab"))
            B(g, sx, 3, 74, sx, 3, 80, BLACK); L.put(sx, F + 3, [75, 78], "red_wool"); L.put(sx, F + 3, [76, 79], "yellow_wool")
            B(g, sx, 4, 63, sx, 8, 63, wall)
            L.put(sx, F + 1, 60, RED); L.put(sx, F + 2, 60, "iron_bars")
        m = (x0 + x1) // 2                                                         # the engineers' island between the two cars
        B(g, m - 1, 1, 66, m + 2, 1, 76, DARK); B(g, m, 2, 67, m + 1, 3, 75, BLACK); B(g, m - 1, 2, 66, m + 2, 2, 66, GREY)
        L.put(m - 2, F + 1, [68, 71, 74], stair("quartz_stairs", "west")); L.put(m + 3, F + 1, [68, 71, 74], stair("quartz_stairs", "east"))
        for c in (x0 + 10, x1 - 10):                                               # over each car: the boom with lights and hoses; under it the mat and jacks
            B(g, c - 3, 8, 65, c + 3, 8, 65, GREY); B(g, c - 3, 8, 73, c + 3, 8, 73, GREY); B(g, c, 8, 66, c, 8, 72, GREY)
            B(g, c - 3, 7, 65, c + 3, 7, 65, LAMP); B(g, c - 3, 7, 73, c + 3, 7, 73, LAMP); L.put([c - 3, c + 3], F + 9, 65, GREY); L.put([c - 3, c + 3], F + 9, 73, GREY); L.put(c, F + 9, 66, GREY)
            B(g, c - 2, 0, 64, c + 2, 0, 74, trim if trim != WHITE else DARK); B(g, c - 1, 0, 65, c + 1, 0, 73, "light_gray_concrete")
            L.put([c - 4, c + 4], F + 1, 76, BLACK); L.put([c - 4, c + 4], F + 2, 76, "gray_wool" if b % 2 else "white_wool")
        # the shop: benches, spares, a wing rack, four chairs
        B(g, x0 + 2, 1, 101, x0 + 14, 1, 101, "spruce_planks"); B(g, x0 + 2, 2, 101, x0 + 14, 2, 101, slab(GREY + "_slab"))
        for x in range(x1 - 14, x1 - 1, 3): B(g, x, 1, 100, x + 1, 1 + (x // 3) % 3, 101, (wall, trim, GREY)[(x // 3) % 3])
        B(g, m - 4, 1, 90, m + 4, 1, 92, GREY); B(g, m - 4, 2, 91, m + 4, 2, 91, BLACK); L.put([m - 3, m, m + 3], F + 1, 93, stair("quartz_stairs", "south"))
        B(g, x0 + 1, 1, 85, x0 + 1, 4, 97, BLACK); L.put(x0 + 1, F + 2, np.arange(85, 98, 2), "red_wool"); L.put(x0 + 1, F + 4, np.arange(86, 98, 3), "yellow_wool")
    else:
        for x in (x0 + 5, x0 + 14, x0 + 24): B(g, x, 1, 74, x + 3, 1, 76, "spruce_planks")
    # the back wall: four roller doors to the paddock
    B(g, x0, 1, BACK, x1, 9, BACK, PANEL)
    for i, (p, q) in enumerate(zip(PIERS, PIERS[1:])):
        open_ = (i + b) % 4 in (0, 2) if t else i == 3
        B(g, x0 + p + 1, 1, BACK, x0 + q - 1, 6, BACK, "air" if open_ else "light_gray_concrete")
        if open_: B(g, x0 + p + 1, 6, BACK, x0 + q - 1, 6, BACK, "light_gray_concrete")
        else: B(g, x0 + p + 1, 3, BACK, x0 + q - 1, 3, BACK, GREY)
    for p in (9, 28): B(g, x0 + p, 1, REAR - 1, x0 + p, 9, REAR - 1, "diorite_wall")
    L.put([x0 + 4, x0 + 23, x0 + 33], F + 9, 108, LAMP)

def lounge(g):
    """Second floor: seats on the terrace, a glass front, the hospitality room, the corridor, rooms on the paddock side."""
    x0, x1, F, b = g["x0"], g["x1"], g["F"], g["team"]
    aisles = [x0 + p + d for p in (0, 1, 18, 19, 36, 37) for d in (0,)]
    podium = TEAMS[b] is None
    if not podium:
        for z in (52, 54): seats(g, x0 + 2, x1 - 1, 11, z, aisles)
    B(g, x0, 11, DOOR, x1, 14, DOOR, TINT)
    for p in PIERS: B(g, x0 + p, 11, DOOR, x0 + p, 14, DOOR, GREY)
    for d in (x0 + 16, x0 + 31): B(g, d, 11, DOOR, d + 1, 14, DOOR, "air")
    carpet = ("gray_wool", "light_gray_wool", "brown_wool", "blue_wool")[b % 4]
    B(g, x0, 10, DOOR + 1, x1, 10, 87, carpet)
    B(g, x0, 10, 89, x1, 10, 92, GREY)
    for z in (88, 93): B(g, x0, 11, z, x1, 19, z, WHITE)
    for x in (x0, x1): B(g, x, 11, DOOR + 1, x, 19, 88, WHITE); B(g, x, 11, 93, x, 19, BACK, WHITE)
    for d in (x0 + 8, x0 + 28): B(g, d, 11, 88, d + 1, 14, 88, "air"); B(g, d, 11, 93, d + 1, 14, 93, "air")
    ceiling(g, x0, x1, 65, 88, 20, 6, 6); B(g, x0 + 3, 20, 90, x1 - 3, 20, 90, LAMP); ceiling(g, x0, x1, 93, 103, 20, 9, 6)
    y = F + 11
    # each room its own arrangement: round tables, long tables, sofas and a bar
    if b % 3 == 0:
        for x in range(x0 + 4, x1 - 3, 6):
            for z in range(62, 80, 5): table(x, y, z)
    elif b % 3 == 1:
        for x in range(x0 + 5, x1 - 4, 9):
            L.box(x, y, 62, x, y, 74, "spruce_planks"); L.box(x - 1, y, 62, x - 1, y, 74, stair("quartz_stairs", "west")); L.box(x + 1, y, 62, x + 1, y, 74, stair("quartz_stairs", "east"))
    else:
        for x in range(x0 + 3, x1 - 7, 11):
            for z in (61, 70):
                L.box(x, y, z + 4, x + 5, y, z + 4, stair("dark_oak_stairs", "south")); L.box(x, y, z, x + 5, y, z, stair("dark_oak_stairs", "north")); L.box(x + 1, y, z + 2, x + 4, y, z + 2, slab("smooth_quartz_slab"))
    bx = x0 + 13 if b % 2 else x1 - 24
    L.box(bx, y, 84, bx + 11, y, 84, "polished_blackstone"); L.box(bx, y + 1, 84, bx + 11, y + 1, 84, slab("smooth_quartz_slab")); L.box(bx + 1, y, 87, bx + 10, y + 2, 87, "dark_oak_planks"); L.put(np.arange(bx + 1, bx + 11, 2), y + 1, 87, LAMP)
    # the paddock side: windows, a door to the gallery; meeting rooms and a kitchen
    B(g, x0, 11, BACK, x1, 19, BACK, PANEL)
    for a in ([2, 14, 24] if b % 2 else [4, 13, 22, 31]):
        w = 8 if b % 2 else 4; B(g, x0 + a, 13, BACK, x0 + a + w, 16, BACK, TINT); L.box(x0 + a + w // 2, F + 13, BACK, x0 + a + w // 2, F + 16, BACK, GREY)
    B(g, x0 + 11, 11, BACK, x0 + 12, 14, BACK, "air"); B(g, x0 + 18, 11, 94, x0 + 18, 19, 102, WHITE); B(g, x0 + 18, 11, 97, x0 + 18, 14, 98, "air")
    L.box(x0 + 22, y, 98, x0 + 33, y, 99, "birch_planks"); L.put(np.arange(x0 + 23, x0 + 33, 2), y, 97, stair("quartz_stairs", "north")); L.put(np.arange(x0 + 23, x0 + 33, 2), y, 100, stair("quartz_stairs", "south"))
    L.box(x0 + 2, y, 102, x0 + 9, y, 102, GREY); L.box(x0 + 1, y, 95, x0 + 1, y + 2, 101, WHITE); L.put(x0 + 1, y + 1, [96, 98, 100], BLACK)

def upper(g):
    """Third floor: the stepped seats, the open deck under the roof, some of it glazed in since 2025."""
    x0, x1, F, b = g["x0"], g["x1"], g["F"], g["team"]
    aisles = [x0, x0 + 1, x0 + 18, x0 + 19, x1 - 1, x1]
    for i, z in enumerate(range(DOOR + 1, DOOR + 8, 2)):
        seats(g, x0, x1, 17 + i, z, aisles, up=True)
    if b in (6, 5, 4, 7):                                                         # rooms on the third floor (a guess where)
        for x in range(x0, x1 + 1): B(g, x, 21, 68, x, 27, 68, GREY if (x - x0) % 6 == 0 else GLASS)
        B(g, x0, 21, 98, x1, 26, 98, PANEL); B(g, x0 + 4, 22, 98, x0 + 12, 24, 98, TINT); B(g, x0 + 24, 22, 98, x0 + 32, 24, 98, TINT)
        B(g, x0, 20, 69, x1, 20, 97, "light_gray_wool")
        for d in (x0 + 7, x0 + 25): B(g, d, 21, 68, d + 1, 24, 68, "air"); B(g, d + 9, 21, 98, d + 10, 24, 98, "air")
        for x in range(x0 + 5, x1 - 3, 7):
            for z in (74, 81, 88): table(x, F + 21, z)
        if b in (7, 4): x = x0 if b == 7 else x1; B(g, x, 21, 69, x, 27, 97, PANEL); B(g, x, 21, 80, x, 24, 83, "air")
    else:
        for x in range(x0 + 6, x1 - 3, 8):
            for z in ((72, 80, 90) if b % 2 else (76, 87)): table(x, F + 21, z)
        for x in (x0 + 3, x0 + 17, x0 + 31): L.box(x, F + 21, 96, x + 3, F + 21, 96, GREY); L.box(x, F + 22, 96, x + 3, F + 22, 96, "azalea_leaves[persistent=true]")

def core(g):
    """Stairs, lift and passage between two groups of garages; from pit lane to paddock on the ground, and up to every floor."""
    x0, x1, F = g["x0"], g["x1"], g["F"]
    w = x1 - x0
    for x in (x0, x1): B(g, x, 1, DOOR, x, 9, BACK, WHITE); B(g, x, 11, DOOR + 1, x, 19, BACK, WHITE)
    B(g, x0, 1, DOOR, x1, 9, DOOR, PANEL); B(g, x0, 1, BACK, x1, 9, BACK, PANEL)
    B(g, x0, 11, DOOR, x1, 14, DOOR, TINT); B(g, x0, 11, BACK, x1, 19, BACK, PANEL)
    p0, p1 = x0 + 9, x0 + 12
    for z in (DOOR, BACK): B(g, p0, 1, z, p1, 5, z, "air")
    B(g, p0, 11, DOOR, p1, 14, DOOR, "air"); B(g, p0, 11, BACK, p1, 14, BACK, "air")
    B(g, p0 - 1, 1, DOOR + 1, p0 - 1, 9, 66, PANEL); B(g, p0 - 1, 1, 62, p0 - 1, 4, 63, "air"); B(g, x0 + 1, 1, 66, p0 - 1, 9, 66, PANEL)       # the pit room
    L.box(x0 + 1, F + 1, 60, x0 + 1, F + 1, 64, "birch_planks"); L.box(x0 + 1, F + 2, 60, x0 + 1, F + 3, 64, BLACK)
    B(g, x0 + 3, 2, DOOR, x0 + 6, 5, DOOR, GLASS)
    # flights: first to second at x0+1..3, second to third at x0+5..7, both climbing towards the paddock
    for a, h0 in ((x0 + 1, 0), (x0 + 5, 10)):
        B(g, a, h0 + 10, 68, a + 2, h0 + 10, 77, "air")
        for k in range(1, 11):
            L.box(a, F + h0 + k, 67 + k, a + 2, F + h0 + k, 67 + k, stair("polished_andesite_stairs", "south"))
            if k > 1: L.box(a, F + h0 + k - 1, 67 + k, a + 2, F + h0 + k - 1, 67 + k, "polished_andesite")
        B(g, a + 3, h0 + 11, 67, a + 3, h0 + 11, 77, "iron_bars")
        B(g, a - (h0 > 0), h0 + 11, 67, a + 2, h0 + 11, 67, "iron_bars")
    B(g, x0 + 4, 21, 68, x0 + 4, 21, 77, "iron_bars")
    # doors from the core to the corridor on both sides
    for x in (x0, x1): B(g, x, 11, 89, x, 14, 92, "air"); B(g, x, 11, 80, x, 13, 80, GLASS)
    # lift and washrooms
    B(g, x0 + 1, 1, 96, x0 + 6, 9, 102, WHITE); B(g, x0 + 2, 1, 97, x0 + 5, 9, 101, "air"); B(g, x0 + 3, 1, 96, x0 + 4, 4, 96, "air")
    B(g, x0 + 1, 11, 96, x0 + 6, 19, 102, WHITE); B(g, x0 + 2, 11, 97, x0 + 5, 19, 101, "air"); B(g, x0 + 3, 11, 96, x0 + 4, 14, 96, "air")
    L.put([x0 + 2, x0 + 5], F + 1, 101, "cauldron"); L.put([x0 + 2, x0 + 5], F + 11, 101, "cauldron")
    for h in (9, 19): L.put([x0 + 5, p1 - 1], F + h, 62, LAMP) if h == 9 else None
    for z in (62, 72, 82, 92, 100): L.put(p0 + 1, F + 9, z, LAMP)
    B(g, p0, 9, DOOR + 1, p1, 9, BACK - 1, WHITE)
    for z in (62, 72, 82, 92, 100): L.put(p0 + 1, F + 9, z, LAMP)
    for z in (66, 73, 80, 87, 95): L.put(p0 + 1, F + 20, z, LAMP)
    B(g, x0, 10, 89, x1, 10, 92, GREY)

def core_top(g, letters):
    """The stair tower above the terraces: a pale box to 17 m at the back, the plant deck sunk into the roof before it."""
    x0, x1, F = g["x0"], g["x1"], g["F"]
    B(g, x0, 21, 66, x1, 28, BACK, WHITE); B(g, x0 + 1, 21, 67, x1 - 1, 26, BACK - 1, "air")
    B(g, x0, 28, 80, x1, 34, BACK + 1, WHITE); B(g, x0 + 1, 28, 81, x1 - 1, 33, BACK, "air")
    B(g, x0, 27, 66, x1, 27, 80, GREY); B(g, x0 + 1, 27, 80, x1 - 1, 27, BACK, GREY)
    B(g, x0, 27, BACK + 1, x1, 28, BACK + 1, WHITE)
    for x in (x0, x1): B(g, x, 21, 83, x, 24, 86, "air"); B(g, x, 28, 66, x, 31, 80, WHITE)
    B(g, x0, 28, 66, x1, 31, 66, WHITE); B(g, x0 + 1, 28, 67, x1 - 1, 31, 79, "air")
    for z in (69, 73, 77): L.box(x0 + 3, F + 28, z, x0 + 5, F + 29, z + 1, "light_gray_concrete"); L.box(x1 - 5, F + 28, z, x1 - 3, F + 29, z + 1, "light_gray_concrete"); L.put([x0 + 4, x1 - 4], F + 30, z, "iron_trapdoor[half=bottom,open=false]")
    for z in (72, 82, 92): L.put((x0 + x1) // 2, F + 27, z, LAMP)
    # the big coloured board on its face, over the seats
    ground, ink, s = letters; m = (x0 + x1) / 2
    B(g, x0 + 1, 21, 65, x1 - 1, 27, 65, ground)
    if s: write(s, m, F + 26, 65, ink)
    for x in (x0 + 2, x1 - 2): B(g, x, 21, 88, x, 21, 100, "air")
    B(g, x0 + 2, 21, 96, x1 - 2, 21, 96, stair("dark_oak_stairs", "south"))
    for z in (84, 94): B(g, x0, 30, z, x0, 31, z + 3, PANEL); B(g, x1, 30, z, x1, 31, z + 3, PANEL)

for g, n in zip(SEG, SEG[1:]):
    pass
for g in SEG:
    if g["kind"] in ("bay", "core") and g["x0"] > 60: section(g, g["x0"], g["x1"])
for g in SEG:
    if g["kind"] == "bay": garage(g); lounge(g); upper(g)
CORE_BOARD = [(RED, WHITE, "H"), (WHITE, RED, "GR"), (RED, WHITE, "NGK"), (WHITE, BLUE, "S"), (RED, WHITE, "H"), (WHITE, RED, "FCC"), (RED, WHITE, "H")]
cores = [g for g in SEG if g["kind"] == "core" and g["x0"] > 60]
for g, c in zip(cores, CORE_BOARD):
    core(g); core_top(g, c)
    B(g, g["x0"], 6, FRONT, g["x1"], 12, FRONT, PANEL); B(g, g["x0"], 15, DOOR - 1, g["x1"], 19, DOOR - 1, PANEL)
    B(g, g["x0"], 6, FRONT, g["x0"], 12, FRONT, WHITE)

# ---- steps between the levels
WALKS = [(10, FRONT + 1, DOOR - 1), (10, 89, 92), (10, BACK + 1, REAR - 1), (20, DOOR + 8, BACK + 4)]
# ================================================================ the ends: control pod, media centre, information box, Turn 1 nose
def curve_dist(pts, x, z):
    p = np.array(LineString(pts).segmentize(0.4).coords); return cKDTree(p).query(np.c_[x + 0.5, z + 0.5])[0]

def hull(g, pts, xr, zr, h0, h1, depth, body, deck, lean=0.0):
    """A bullet of bright metal round the end of the building: in plan the mapped outline, in section a half ellipse from h0 to h1."""
    x, z = grid(*xr, *zr); m = inside(body, x + 0.5, z + 0.5); x, z = x[m], z[m]; d = curve_dist(pts, x, z)
    hm, hh = (h0 + h1) / 2, (h1 - h0) / 2 + 0.35
    ins = lambda h: depth * (1 - np.sqrt(np.maximum(0, 1 - ((h - hm) / hh) ** 2)))
    for h in range(h0, h1 + 1):
        a = ins(h); b = max(ins(h - 1) if h > hm else ins(h + 1), a) if h0 < h < h1 else a + 2.2
        t = max(ins(h + 1) if h > hm and h < h1 else (ins(h - 1) if h < hm and h > h0 else a), a) - a + 1.6
        s = (d >= a) & (d < a + t); L.put(x[s], g["F"] + h, z[s], SILVER)
        r = (d >= a + t) & (d < depth + 4); L.put(x[r], g["F"] + h, z[r], "air")
    return x, z, d, ins

def flat_floor(g, x, z, h, block): L.put(x, g["F"] + h, z, block)

# ---- west: the control pod (medical centre below, race control on the first floor), the control core and the media centre
g0, gc, gm = SEG[0], SEG[1], SEG[2]
WPTS = [(-14, 48), (-20, 51), (-25, 56), (-26, 67), (-25, 76), (-21, 90), (-16, 100), (-12, 107), (-7, 113)]
WBODY = Polygon(WPTS + [(30, 113), (30, 48)])
section(gc, gc["x0"], gc["x1"], False); section(gm, gm["x0"], gm["x1"], False)
x, z = grid(-28, 29, 48, 112); m = inside(WBODY, x + 0.5, z + 0.5); x, z = x[m], z[m]; d = curve_dist(WPTS, x, z)
low = (d >= 7) & (z >= 57) & (z <= 103); plinth(x[low], z[low], g0["F"], GREY)
hx, hz, hd, hins = hull(g0, WPTS, (-28, 29), (52, 112), 6, 25, 9, WBODY, 20)
up = (hd >= 6); flat_floor(g0, hx[up], hz[up], 10, GREY); up = (hd >= 8) ; flat_floor(g0, hx[up], hz[up], 20, GREY)
s = (hd >= 3) & (hd < 9.2); flat_floor(g0, hx[s], hz[s], 9, SILVER)
s = (hd >= 9) & (hd < 10.2)
for h in range(21, 26): L.put(hx[s], g0["F"] + h, hz[s], WHITE)                    # the rim round the terrace
s = (hd >= 5) & (hd < 10); flat_floor(g0, hx[s], hz[s], 25, SILVER)
s = (hd < 2.6) & (hz > 62) & (hz < 92)                                             # the long slit window
for h in (15, 16): L.put(hx[s], g0["F"] + h, hz[s], BLACK)
s = (hd >= 7) & (hd < 8.05) & (hz >= 57) & (hz <= 103)
for h in range(1, 10): L.put(hx[s], g0["F"] + h, hz[s], PANEL)                     # the ground floor, set back under the hull
xs0 = int(hx[(hd >= 7) & (hz == 103)].min()); xs1 = int(hx[(hd >= 7) & (hz == 57)].min())
B(g0, xs0, 1, 103, 29, 9, 103, PANEL); B(g0, xs1, 1, 57, 29, 9, 57, PANEL)
# the cut face to the pit lane: a glass oval in a silver rim
fx = hx[hz == 53]; fd = hd[hz == 53]
for h in range(7, 26):
    a = hins(h); q = (fd >= a) & (fx <= 4)
    u = ((fx + 6) / 8.0) ** 2 + ((h - 15.5) / 6.0) ** 2
    for zz in (52, 53): L.put(fx[q], g0["F"] + h, zz, np.where(u[q] < 1, "light_blue_stained_glass" if zz == 52 else "air", SILVER))
# race control: a glazed box standing forward over the pit lane apron, then the media centre's long window
for g, a, b_ in ((g0, 5, 29), (gc, 30, 45), (gm, 46, 115)):
    B(g, a, 10, FRONT, b_, 10, DOOR, GREY); B(g, a, 6, FRONT, b_, 10, FRONT, DARK); B(g, a, 9, FRONT + 1, b_, 9, DOOR - 1, WHITE)
    B(g, a, 11, FRONT, b_, 16, FRONT, TINT); B(g, a, 17, FRONT, b_, 22, FRONT, PANEL); B(g, a, 20, FRONT + 1, b_, 20, BACK + 5, GREY)
    B(g, a, 17, FRONT, b_, 17, FRONT, WHITE); B(g, a, 22, FRONT, b_, 22, FRONT, WHITE)
    for x_ in range(a, b_ + 1, 8): B(g, x_, 11, FRONT, x_, 16, FRONT, GREY)
B(g0, 5, 6, FRONT, 5, 22, DOOR, SILVER); B(gm, 115, 11, FRONT, 115, 22, DOOR + 1, PANEL)
B(gm, 92, 11, FRONT, 115, 22, FRONT, "air"); B(gm, 92, 11, FRONT, 115, 12, FRONT, GLASS)   # the last part stands back behind a balcony
B(gm, 92, 20, FRONT, 115, 20, DOOR - 2, "air"); B(gm, 91, 11, FRONT, 91, 22, DOOR - 1, PANEL)
B(gm, 92, 11, DOOR - 1, 115, 16, DOOR - 1, TINT); B(gm, 92, 17, DOOR - 1, 115, 22, DOOR - 1, PANEL); B(gm, 115, 11, FRONT, 115, 22, DOOR - 2, "air"); B(gm, 115, 11, FRONT, 115, 12, FRONT, GLASS)
for x_ in range(92, 116, 4): B(gm, x_, 11, DOOR - 1, x_, 16, DOOR - 1, GREY)
B(gm, 98, 11, DOOR - 1, 99, 14, DOOR - 1, "air")
B(gm, 46, 6, FRONT, 115, 6, FRONT, DARK); B(gm, 46, 11, FRONT, 91, 11, FRONT, DARK)
LOGO = np.array([[c == "#" for c in r] for r in ("...##......##....", "..#..#....#..#...", ".#....#..#....##.", "#......##.......#", "................#")])
# ground floor of both: roller doors to the pit lane (scrutineering), the medical centre
for g, a, b_ in ((g0, 0, 29), (gc, 30, 45), (gm, 46, 115)):
    if g is gc: continue
    B(g, a, 1, DOOR, b_, 9, DOOR, PANEL); B(g, max(a, xs0), 1, BACK, b_, 9, BACK, PANEL); B(g, a, 11, BACK, b_, 19, BACK, PANEL)
for i, a in enumerate(range(50, 112, 10)):
    B(gm, a, 1, DOOR, a + 7, 6, DOOR, "air" if i in (1, 2, 5) else "light_gray_concrete"); B(gm, a, 1, BACK, a + 7, 6, BACK, "air" if i in (2, 5) else "light_gray_concrete")
B(g0, 14, 1, DOOR, 17, 5, DOOR, "air"); B(g0, 4, 2, DOOR, 9, 4, DOOR, GLASS); B(g0, 14, 1, BACK, 17, 5, BACK, "air"); B(g0, 3, 1, BACK, 10, 6, BACK, "light_gray_concrete"); B(g0, 21, 3, BACK, 26, 5, BACK, TINT)
B(gm, 46, 0, DOOR, 115, 0, BACK, "light_gray_concrete"); B(gm, 46, 1, DOOR, 46, 9, BACK, WHITE); B(gm, 80, 1, DOOR + 1, 80, 9, BACK - 1, WHITE); B(gm, 80, 1, 76, 80, 4, 78, "air")
B(gm, 47, 1, 82, 79, 9, 82, WHITE); B(gm, 60, 1, 82, 65, 5, 82, "air")
for z_ in (63, 70, 77, 88, 96): B(gm, 50, 9, z_, 112, 9, z_, WHITE); [B(gm, a, 9, z_, a + 8, 9, z_, LAMP) for a in (52, 66, 86, 100)]; B(g0, -4, 9, z_, 26, 9, z_, WHITE); L.put([0, 8, 16, 24], g0["F"] + 9, z_, LAMP)
B(gm, 86, 1, 66, 92, 1, 80, DARK); B(gm, 87, 1, 67, 91, 1, 79, "yellow_concrete"); B(gm, 100, 1, 70, 104, 2, 71, BLACK)                       # the scrutineers' scales and a bench
B(g0, 11, 1, 70, 11, 9, 95, WHITE); B(g0, 11, 1, 80, 11, 4, 82, "air")
for z_ in (72, 77, 86, 91): L.box(4, g0["F"] + 1, z_, 6, g0["F"] + 1, z_, "white_wool"); L.put(3, g0["F"] + 1, z_, "light_blue_wool")               # beds of the medical centre
# upstairs: race control's wall of screens, desks; the press room's rows of desks facing the straight
for g, a, b_ in ((g0, 6, 29), (gm, 46, 114)):
    B(g, a, 10, FRONT + 1, b_, 10, 87, "gray_wool"); B(g, a, 11, 88, b_, 19, 88, WHITE)
    ceiling(g, a, b_, 54, 88, 20); ceiling(g, a, b_, 90, 103, 20)
B(g0, 8, 11, 72, 27, 19, 72, BLACK)
for h in (13, 15, 17): L.put(np.arange(9, 27), g0["F"] + h, 71, np.where(np.arange(9, 27) % 3 == 0, BLACK, "light_blue_concrete")); L.put(np.arange(9, 27), g0["F"] + h + 1, 71, np.where(np.arange(9, 27) % 3 == 0, BLACK, "green_concrete" if h % 4 == 1 else "light_blue_concrete"))
B(g0, 9, 12, 71, 26, 12, 71, BLACK); B(g0, 6, 11, 72, 7, 14, 72, "air")
for z_ in (57, 63): B(g0, 9, 11, z_, 26, 11, z_, WHITE); L.put(np.arange(10, 26, 3), g0["F"] + 12, z_, "black_carpet"); L.put(np.arange(10, 26, 3), g0["F"] + 11, z_ - 1, stair("quartz_stairs", "north"))
for z_ in range(60, 86, 4): B(gm, 50, 11, z_, 86, 11, z_, "birch_planks"); L.put(np.arange(51, 86, 3), gm["F"] + 12, z_, "gray_carpet"); L.put(np.arange(51, 86, 3), gm["F"] + 11, z_ + 1, stair("quartz_stairs", "south"))
for z_ in range(62, 86, 6): [table(a, gm["F"] + 11, z_) for a in (95, 102, 109)]
B(gm, 89, 11, DOOR, 89, 19, 88, WHITE); B(gm, 89, 11, 70, 89, 14, 72, "air")
for a in (56, 84, 104): B(gm, a, 11, 88, a + 1, 14, 88, "air"); B(gm, a, 11, BACK, a + 1, 14, BACK, "air")
B(g0, 20, 11, 88, 21, 14, 88, "air"); B(g0, 26, 11, BACK, 27, 14, BACK, "air")
for a in (60, 70, 92): B(gm, a, 13, BACK, a + 6, 16, BACK, TINT)
# the pod's rear: a silver wall with five black windows
B(g0, 0, 8, REAR, 29, 22, REAR, SILVER); B(g0, 0, 20, REAR, 29, 20, REAR, SILVER); B(gc, 30, 9, REAR, 45, 22, REAR, SILVER); B(gc, 30, 20, BACK + 1, 45, 20, REAR, GREY); B(g0, 0, 20, BACK, 29, 20, REAR, GREY)
B(gc, 30, 19, BACK + 5, 45, 22, BACK + 5, "air"); B(gc, 30, 20, BACK + 5, 45, 20, BACK + 5, GREY)
for a in (-1, 8, 17, 26, 35): L.box(a, g0["F"] + 12, REAR, a + 4, g0["F"] + 17, REAR, TINT)
core(gc); core_top(gc, (RED, WHITE, "H")); B(gc, 30, 11, FRONT, 45, 16, FRONT, TINT); [B(gc, a, 11, FRONT, a, 16, FRONT, WHITE) for a in (30, 38, 45)]
B(gc, 39, 11, DOOR, 42, 14, DOOR, "air"); B(gc, 30, 11, 53, 30, 14, 55, "air")
B(gc, 30, 15, DOOR, 45, 19, DOOR, PANEL)
# terrace rails over the ends
for g, a, b_ in ((g0, 5, 29), (gc, 30, 45), (gm, 46, 91)): B(g, a, 21, FRONT + 1, b_, 21, FRONT + 1, GREY); 
for g, a, b_ in ((g0, 2, 28), (gm, 52, 112)):
    for x_ in range(a + 4, b_, 8):
        for z_ in (62, 74, 86): table(x_, g["F"] + 21, z_)
# flat third floor before the media centre's deck joins the seats of the first garage block
B(gm, 92, 20, DOOR - 1, 115, 20, DOOR - 1, GREY)

for g, a, b_ in ((g0, 6, 29), (gc, 30, 45), (gm, 46, 115)): B(g, a, 6, FRONT, b_, 12, FRONT, DARK); B(g, a, 12, FRONT, b_, 12, FRONT, WHITE)
write("SUZUKA CIRCUIT", 81, gm["F"] + 11, FRONT, WHITE); write(LOGO, 22, g0["F"] + 11, FRONT, WHITE)

# ---- the podium, over pits 45 to 47: blue-carpeted steps before a chequered wall
gp = next(g for g in SEG if g.get("team") == 11); F = gp["F"]; c = 130
xx, hh = np.meshgrid(np.arange(c - 9, c + 11), np.arange(11, 19)); L.put(xx, F + hh, DOOR - 1, np.where((xx // 2 + hh // 2) % 2, WHITE, BLACK))
B(gp, c - 9, 10, FRONT + 1, c + 10, 10, DOOR - 1, "blue_wool")                         # blue carpet on the floor and the steps, three clear rows before them
for a, h in ((c - 1, 3), (c + 3, 2), (c - 5, 1)): B(gp, a, 11, DOOR - 3, a + 3, 10 + h, DOOR - 2, WHITE); B(gp, a, 10 + h, DOOR - 3, a + 3, 10 + h, DOOR - 2, "blue_wool")
L.box(c + 9, F + 11, DOOR - 3, c + 10, F + 11, DOOR - 2, WHITE); L.put([c + 9, c + 10], F + 12, DOOR - 3, "yellow_candle[candles=1,lit=false]")
B(gp, c - 9, 11, DOOR - 2, c - 9, 11, DOOR - 2, "air")

# ---- east: the paddock information box and the Turn 1 nose
gi, gn = SEG[-2], SEG[-1]
section(gi, 656, 663); gi["team"] = 0
EPTS = [(675, 48), (679, 49), (684, 55), (687, 63), (687.6, 72), (684, 84), (678, 96), (671, 106), (664, 114)]
EBODY = Polygon(EPTS + [(664, 48)])
x, z = grid(664, 688, 48, 113); m = inside(EBODY, x + 0.5, z + 0.5); x, z = x[m], z[m]; d = curve_dist(EPTS, x, z)
low = (d >= 6) & (z >= 57) & (z <= 103); plinth(x[low], z[low], gn["F"], GREY, deep=6)
x, z = grid(660, 700, 52, 116); o_ = own(x, z)
near = ~inside(EBODY, x + 0.5, z + 0.5) & np.isin(o_, (0, 2)) & (x > 671) & (top(x, z) <= gn["F"])                                       # the level yard round the nose, on a stone retaining wall (photograph 19)
x, z = x[near], z[near]; L.columns(x, z, top(x, z) - 3, gn["F"] - 1, "stone_bricks"); L.put(x, gn["F"], z, ASPHALT); L.columns(x, z, gn["F"] + 1, gn["F"] + 8, "air")
s_ = set(zip(x.tolist(), z.tolist()))
for i, j in list(s_):                                                                                                                  # a white rail where it drops; a stone cap line below it
    for u, v in ((i + 1, j), (i, j - 1), (i, j + 1)):
        if (u, v) not in s_ and not inside(EBODY, u + .5, v + .5) and int(top(u, v)) < gn["F"] - 1: L.put(i, gn["F"], j, WHITE); L.put(i, gn["F"] + 1, j, "iron_bars"); L.put(i, gn["F"] + 2, j, "iron_bars"); break
x, z = grid(701, 711, 56, 122); q = np.isin(own(x, z), (0,)); x, z = x[q], z[q]; t = top(x, z); L.put(x, t, z, "grass_block"); L.columns(x, z, t + 1, t + 4, "air")     # planting at its foot
n = np.sin(x * 0.7) + np.sin(z * 0.45 + 1) + np.sin((x + z) * 0.3); k = (n > 0.2) | (x < 703); L.put(x[k], t[k] + 1, z[k], "azalea_leaves[persistent=true]"); k = (n > 1.2) | (x < 702); L.put(x[k], t[k] + 2, z[k], "flowering_azalea_leaves[persistent=true]")
L.put(x[low[:0].size:0], 0, z[:0], "air")
x, z = grid(664, 688, 48, 113); m = inside(EBODY, x + 0.5, z + 0.5); x, z = x[m], z[m]; d = curve_dist(EPTS, x, z); low = (d >= 6) & (z >= 57) & (z <= 103); L.put(x[low], gn["F"], z[low], GREY)
hx, hz, hd, hins = hull(gn, EPTS, (664, 688), (52, 112), 5, 22, 8, EBODY, 20)
s = hd >= 5; flat_floor(gn, hx[s], hz[s], 10, GREY); s = hd >= 7; flat_floor(gn, hx[s], hz[s], 20, GREY)
s = (hd >= 3) & (hd < 8.2); flat_floor(gn, hx[s], hz[s], 8, SILVER); s = (hd >= 5) & (hd < 8.2); flat_floor(gn, hx[s], hz[s], 9, SILVER)
s = (hd >= 7.5) & (hd < 8.8)
for h in (21, 22): L.put(hx[s], gn["F"] + h, hz[s], WHITE)
s = (hd >= 4) & (hd < 8.8); flat_floor(gn, hx[s], hz[s], 22, SILVER)
s = (hd < 2.4) & (hz > 60) & (hz < 92)
for h in (13, 14): L.put(hx[s], gn["F"] + h, hz[s], TINT)
s = (hd >= 6) & (hd < 7.05) & (hz >= 57) & (hz <= 103)
for h in range(1, 10): L.put(hx[s], gn["F"] + h, hz[s], PANEL)
xe0, xe1 = int(hx[(hd >= 6) & (hz == 57)].max()), int(hx[(hd >= 6) & (hz == 103)].max())
B(gn, 664, 1, 57, xe0, 9, 57, PANEL); B(gn, 664, 1, 103, xe1, 9, 103, PANEL); B(gn, 664, 11, 103, xe1 + 2, 19, 103, PANEL)
B(gn, 667, 1, 57, 670, 5, 57, "air"); B(gn, 665, 1, 103, 667, 5, 103, "air")
fx = hx[hz == 53]; fd = hd[hz == 53]
for h in range(6, 23):
    q = fd >= hins(h); u = ((fx - 671) / 9.0) ** 2 + ((h - 14) / 5.4) ** 2
    for zz in (52, 53): L.put(fx[q], gn["F"] + h, zz, np.where(u[q] < 1, "light_blue_stained_glass" if zz == 52 else "air", SILVER))
B(gn, 664, 6, FRONT, 674, 9, FRONT + 1, WHITE); B(gn, 664, 10, FRONT, 673, 10, 53, GREY)                                             # the white band that runs out of the hull
B(gi, 656, 6, FRONT, 663, 12, FRONT, WHITE); B(gi, 656, 11, DOOR, 663, 14, DOOR, GLASS); B(gi, 656, 1, DOOR, 663, 9, DOOR, PANEL); B(gi, 656, 1, BACK, 663, 9, BACK, PANEL); B(gi, 656, 11, BACK, 663, 19, BACK, PANEL)
B(gi, 659, 1, DOOR, 660, 4, DOOR, "air"); B(gi, 658, 1, BACK, 661, 5, BACK, "air"); B(gi, 658, 11, BACK, 661, 14, BACK, "air"); B(gi, 658, 11, DOOR, 661, 14, DOOR, "air")
B(gi, 656, 15, DOOR - 1, 663, 19, DOOR - 1, WHITE); B(gn, 664, 15, 54, 664, 19, 60, WHITE); B(gi, 663, 11, 51, 663, 19, 56, WHITE); B(gi, 663, 11, 53, 663, 14, 55, "air")
B(gi, 656, 9, 65, 663, 9, 65, LAMP); B(gi, 656, 9, 85, 663, 9, 85, LAMP); B(gi, 657, 20, 70, 662, 20, 70, LAMP); B(gi, 657, 20, 90, 662, 20, 90, LAMP)
for z_ in (66, 76, 86): table(669, gn["F"] + 11, z_); L.put(673, gn["F"] + 20, z_, LAMP); L.put(670, gn["F"] + 9, z_, WHITE); L.put(670, gn["F"] + 9, z_, LAMP)
for z_ in (64, 74, 84): table(660, gi["F"] + 21, z_)
B(gn, 664, 9, 58, 672, 9, 58, WHITE)
for a, zz in ((664, REAR),):                                                                                                         # the rear galleries end in a wall
    B(gn, 664, 9, BACK + 1, 664, 22, REAR, WHITE)

# ================================================================ the roof: one long thin blade, higher at the front, following the straight's slope
lvl = lambda x: 76.5 - 0.02794 * (np.asarray(x, float) + 29) + 1
RZ, RV = np.array([44, 56, 80, 104]), np.array([30.6, 29.6, 27.8, 26.8])
ROOFP = Polygon([(-15, 44), (-14, 66), (-8, 80), (2, 92), (20, 100), (45, 105), (620, 105), (640, 99), (653, 91), (660, 76), (663, 60), (663, 44)])
x, z = grid(-16, 664, 44, 105); m = inside(ROOFP, x + 0.5, z + 0.5)
for g in [gc] + cores: m &= ~((x >= g["x0"]) & (x <= g["x1"]) & (z >= 66))
x, z = x[m], z[m]
half = np.rint(2 * (lvl(x) + np.interp(z, RZ, RV))).astype(int)                   # the roof's top in half blocks
rim = (z <= 46) | (ROOFP.boundary.distance(Polygon([(0, 0), (1, 0), (1, 1)])) < 0)
rim |= cKDTree(np.array(ROOFP.exterior.segmentize(0.5).coords)).query(np.c_[x + 0.5, z + 0.5])[0] < 1.6
full = half % 2 == 0; y = half // 2
a = full; L.put(x[a], y[a] - 1, z[a], np.where(rim[a], WHITE, ROOF)); b = a & ~rim; L.put(x[b], y[b] - 2, z[b], slab(WHITES, "top"))
a = ~full; L.put(x[a], y[a], z[a], np.where(rim[a], slab(WHITES), slab(ROOFS))); L.put(x[a], y[a] - 1, z[a], np.where(rim[a], slab(WHITES, "top"), WHITE))
under = {}
for xx, zz, yy in zip(x, z, np.where(full, y - 2, y - 1) + rim * full): under[(int(xx), int(zz))] = int(yy)    # lowest roof block of a column

def post(px, pz, y0, block="diorite_wall"):
    if (px, pz) in under and under[(px, pz)] > y0: L.box(px, y0, pz, px, under[(px, pz)] - 1, pz, block); return True

for g in SEG:                                                                      # slim columns: a close row over the seats, an open one at the back
    F = g["F"]
    if g["kind"] in ("bay", "info"):
        for p in (PIERS[:4] if g["kind"] == "bay" else (0,)): post(g["x0"] + p, DOOR - 1, F + 20); post(g["x0"] + p, 100, F + 21)
        for p in ((4, 14, 23, 32) if g["kind"] == "bay" else (4,)): post(g["x0"] + p, DOOR + 8, F + 21, "polished_blackstone_wall")
    elif g["kind"] == "core": post(g["x0"], DOOR - 1, F + 20); post(g["x1"], DOOR - 1, F + 20)
    elif g["kind"] == "media":
        for px in range(48, 116, 9): post(px, DOOR + 1, F + 21); post(px, 100, F + 21)
    elif g["kind"] == "pod":
        for px in range(-4, 30, 9): post(px, DOOR + 1, F + 21); post(px, 92, F + 21)
for g in SEG:                                                                      # side walls of the third floor's glazed rooms go up to the roof
    if g.get("team") in (4, 5, 6, 7) and g["kind"] == "bay":
        for x_ in range(g["x0"], g["x1"] + 1):
            for z_ in (68, 98):
                if (x_, z_) in under: L.box(x_, g["F"] + 26, z_, x_, max(under[(x_, z_)] - 1, g["F"] + 26), z_, PANEL if z_ == 98 else GREY)
for px in range(-8, 660, 19):                                                      # lamps under the roof's front edge
    if (px, 48) in under: L.put(px, under[(px, 48)] - 1, 48, "lantern[hanging=true]")
for px in range(4, 656, 13):
    if (px, 84) in under and not any(g["kind"] == "core" and g["x0"] - 1 <= px <= g["x1"] + 1 for g in SEG): L.put(px, under[(px, 84)] - 1, 84, "lantern[hanging=true]")

# ---- on the roof: dark steel tables for the three big screens (the screens are the `landmarks` layer's), aerials, plant
SCREENS = {}
for s_ in (5652, 5742, 23):
    c = int(X(s_)); F = at_x(c)["F"]; y = F + 34; SCREENS[c] = y + 1
    for a in (c - 9, c + 9):
        for b in (55, 63):
            r = next((under[k] for k in ((a, b),) if k in under), None); L.box(a, r + 1, b, a, y - 1, b, DARK)
    L.box(c - 11, y, 54, c + 11, y, 64, DARK); L.box(c - 11, y + 1, 54, c + 11, y + 1, 54, "iron_bars"); L.box(c - 11, y + 1, 64, c + 11, y + 1, 64, "iron_bars")
print("screen tables: x and first free y", SCREENS)
for i in range(4):
    a = 62 + 4 * i; L.box(a, under[(a, 80)] + 1, 80, a, under[(a, 80)] + 13, 80, "end_rod[facing=up]")
for a in (90, 200, 236, 300, 395, 470, 560, 630):
    r = under[(a, 88)]; L.box(a, r + 1, 87, a + 4, r + 3, 89, "light_gray_concrete"); L.box(a + 1, r + 4, 88, a + 3, r + 4, 88, slab(ROOFS))

for g, n in zip(SEG, SEG[1:]):
    if g["kind"] != "pod" and n["kind"] != "nose": step_down(g, n, WALKS)

# ---- aprons: from the garages out to the pit lane, and from the back doors to the paddock
x, z = grid(-22, 690, 34, DOOR - 1); m = (own(x, z) != OWN["track"]) | ((z >= 34) & (S.at("cls", x, z) != CLS["pit"])); pave(x[m], z[m], APRON)
q = m & (top(x - 1, z) == top(x, z) + 1) & (z < 48); L.put(x[q], top(x[q], z[q]) + 1, z[q], ROOFS + "[type=bottom]")      # half steps where the ground drops
for g in SEG:
    if g["kind"] == "nose": continue
    a, b = max(g["x0"], -12), g["x1"]
    ramp(a, b, DOOR - 1, -1, g["F"], APRON, reach=14)
x, z = grid(-18, 663, BACK + 1, 117); pave(x, z, ASPHALT)
for g in SEG:
    if g["kind"] != "nose": ramp(max(g["x0"], -4), g["x1"], BACK + 1, 1, g["F"], ASPHALT, "cobbled_deepslate_slab", reach=14)
for g in SEG:                                                                      # the numbers again, large on the apron before each door
    if g["kind"] == "bay":
        for i, (p, q) in enumerate(zip(PIERS, PIERS[1:])): paint(str(4 * g["team"] + 4 - i), g["x0"] + (p + q) / 2, None, 47, LINE)
        for p in (0, 37): xx, zz = grid(g["x0"] + p, g["x0"] + p, 40, 48); pave(xx, zz, LINE)

boards(LOWER, 655, 210, FRONT, 6, 11, 12); boards(UPPER, 655, 154, DOOR - 1, 14, 18, 19)
B(gi, 656, 6, FRONT, 663, 12, FRONT, WHITE)
boards([("F1 JAPANESE", WHITE, RED)], 209, 154, FRONT, 6, 11, 12)                 # the race's own banner, ending under the podium
B(gp, 116, 11, FRONT, 153, 12, FRONT, "air"); B(gp, 116, 12, FRONT, 153, 12, FRONT, PANE); B(gp, 116, 6, FRONT, 153, 11, FRONT, WHITE); write("GP 2026", 134.5, gp["F"] + 11, FRONT, RED)
B(gp, 140, 14, DOOR - 1, 153, 19, DOOR - 1, WHITE); B(gp, 116, 14, DOOR - 1, 120, 19, DOOR - 1, WHITE); B(gp, 121, 19, DOOR - 1, 140, 19, DOOR - 1, WHITE)
for g in SEG:                                                                      # five clear blocks under the boards where the apron lies higher than the floor behind
    for a in range(max(g["x0"], -13), min(g["x1"], 674) + 1):
        if top(a, FRONT) > g["F"]: L.box(a, g["F"] + 6, FRONT, a, g["F"] + 6, FRONT + (1 if g["kind"] == "nose" else 0), "air")

# ================================================================ the pit wall
w0, w1 = -22, 670
xw = np.arange(w0, w1 + 1); yw = top(xw, 20)
wz = np.rint(np.interp(xw, [-22, 114, 282, 526, 662, 670], [18, 18, 19, 18, 19, 20])).astype(int)      # the mapped line of the wall
for k in range(1, 6): L.put(xw, yw + k, wz, WHITE)
j = np.nonzero(np.diff(wz))[0]                                                     # no slit where the wall's line shifts
for k in range(1, 6): L.put(xw[j], yw[j] + k, wz[j + 1], WHITE)
L.put(xw, yw + 6, wz, "iron_bars"); L.put(xw[::8], yw[::8] + 6, wz[::8], "andesite_wall")
x = w1; tyres = [("BRIDGESTONE", WHITE, "black_wool"), ("POTENZA", "black_wool", WHITE), ("BRIDGESTONE", WHITE, "black_wool"), ("BATTLAX", "black_wool", WHITE)]
for i in range(40):                                                                # the track face: white and black panels by turns (photographs 8 and 13)
    n, ground, ink = tyres[i % 4]; m = word(n); a = x - m.shape[1] - 4
    if a < w0: break
    k = np.arange(a - w0, x - w0 + 1); y = int(yw[k].max())                        # hung level from its higher end
    for v in k: L.box(xw[v], yw[v] + 1, wz[v], xw[v], y + 5, wz[v], ground)
    rr, cc = np.nonzero(m); v = x - 2 - cc - w0; L.put(xw[v], y + 5 - rr, wz[v], ink); x = a - 1

for k in (1, 2, 3): L.put(xw, yw + 1, wz + k, GREY if k < 3 else WHITE)            # the walkway behind it and its white kerb
rail = np.ones(len(xw), bool)
for g in SEG:
    if g["kind"] == "core": rail[(xw >= g["x0"] + 5) & (xw <= g["x0"] + 8)] = False
    if g["kind"] == "bay": rail[((xw >= g["x0"] + 2) & (xw <= g["x0"] + 4)) | ((xw >= g["x1"] - 4) & (xw <= g["x1"] - 2))] = False
L.put(xw[rail], yw[rail] + 2, wz[rail] + 3, "iron_bars")
L.put(xw[~rail], yw[~rail] + 1, wz[~rail] + 3, ROOFS + "[type=bottom]")
for g in SEG:                                                                      # one stand for each team, opposite its garage
    if g["kind"] != "bay" or not TEAMS[g["team"]]: continue
    _, col, trim, _ = TEAMS[g["team"]]; c = (g["x0"] + g["x1"]) // 2 + (14 if g["x0"] < 491 < g["x1"] else 0); zc = int(wz[c - w0 - 7:c - w0 + 8].max()); y = int(top(c, 20)) + 1
    n = 7 if g["team"] % 3 else 6
    L.box(c - n, y + 1, zc + 1, c + n, y + 6, zc + 3, "air"); L.box(c - n, y, zc + 1, c + n, y, zc + 3, GREY)
    L.box(c - n, y + 1, zc + 1, c + n, y + 1, zc + 2, DARK); L.box(c - n, y + 1, zc + 3, c + n, y + 1, zc + 3, stair("smooth_quartz_stairs", "north"))
    L.box(c - n, y + 2, zc + 1, c + n, y + 2, zc + 1, trim); L.box(c - n + 1, y + 3, zc + 1, c + n - 1, y + 3, zc + 1, BLACK)         # the desk and the bank of screens
    L.put(np.arange(c - n + 2, c + n - 1, 2), y + 2, zc + 2, stair("quartz_stairs", "south"))
    for a in (c - n, c + n): L.box(a, y + 2, zc + 1, a, y + 6, zc + 1, col); L.box(a, y + 5, zc + 2, a, y + 6, zc + 2, col)
    L.box(c - n, y + 6, zc + 1, c + n, y + 6, zc + 3, col); L.box(c - n, y + 7, zc + 1, c + n, y + 7, zc + 2, slab(ROOFS)); L.box(c - n, y + 6, zc + 3, c + n, y + 6, zc + 3, trim)
    L.put([c - 3, c + 3], y + 5, zc + 2, "lantern[hanging=true]")
# the starter's cabin on four legs, and the officials' platform
c = int(X(5.5)); y = int(top(c, 20)); zc = int(wz[c - w0 - 3:c - w0 + 11].max())
for a in (c - 3, c + 3): L.box(a, y + 2, zc + 1, a, y + 6, zc + 1, DARK); L.box(a, y + 2, zc + 3, a, y + 6, zc + 3, DARK)
L.box(c - 3, y + 7, zc + 1, c + 3, y + 7, zc + 3, DARK); L.box(c - 3, y + 8, zc + 1, c + 3, y + 10, zc + 3, GLASS); L.box(c - 2, y + 8, zc + 2, c + 2, y + 10, zc + 2, "air")
for a in (c - 3, c + 3): L.box(a, y + 8, zc + 1, a, y + 10, zc + 1, DARK); L.box(a, y + 8, zc + 3, a, y + 10, zc + 3, DARK)
L.box(c - 3, y + 11, zc + 1, c + 3, y + 11, zc + 3, DARK); L.put(c, y + 10, zc + 2, "lantern[hanging=true]")
for k in range(1, 7): L.box(c + 10 - k, y + 1 + k, zc + 2, c + 10 - k, y + 1 + k, zc + 2, stair("stone_brick_stairs", "west")); k > 1 and L.box(c + 10 - k, y + k, zc + 2, c + 10 - k, y + k, zc + 2, GREY)
L.box(c + 3, y + 8, zc + 2, c + 3, y + 10, zc + 2, "air"); L.put(c + 3, y + 7, zc + 2, GREY)
# ================================================================ the paddock's ground
BAYF = lambda x: at_x(x)["F"]
pad = Polygon([(-44, 114), (664, 114), (664, 150), (655, 162), (655, 190), (574, 196), (574, 282), (468, 284), (62, 284), (62, 250), (30, 215), (-10, 196), (-44, 190)])
x, z = S.cells(pad); m = np.isin(own(x, z), (0, 2, 4)) & (S.at("top", x, z) > 44); x, z = x[m], z[m]
green = np.isin(S.at("cls", x, z), (CLS["wood"], CLS["water"])); pave(x[~green], z[~green], ASPHALT)

def lines(x0, x1, z0, z1, pitch=5, mid=None, block=LINE):
    """Parking bays: a white line every `pitch` blocks along x, a spine along `mid`."""
    for a in range(x0, x1 + 1, pitch): xx, zz = grid(a, a, z0, z1); q = np.isin(own(xx, zz), (0, 2, 4)); pave(xx[q], zz[q], block)
    if mid is not None: xx, zz = grid(x0, x1, mid, mid); q = np.isin(own(xx, zz), (0, 2, 4)); pave(xx[q], zz[q], block)

for a, b in ((82, 147), (160, 250), (261, 341)):                                   # the A lot, as the photograph from the air shows it
    lines(a, b, 193, 204); lines(a, b, 217, 242, mid=230); lines(a, b, 255, 280, mid=267)
lines(481, 531, 217, 241, mid=229); lines(481, 551, 254, 266, mid=266)
xx, zz = grid(-28, 58, 114, 194); e = (((zz == 114) | (xx == -28) | (xx == 58)) & (own(xx, zz) == 0)); pave(xx[e], zz[e], LINE)            # helipad: its box, square, ring and H
r = np.hypot(xx - 2, zz - 158); q = (abs(r - 8) < 0.6) | ((np.maximum(abs(xx - 2), abs(zz - 158)) == 15)) | ((abs(xx - 2) == 3) & (abs(zz - 158) <= 4)) | ((zz == 158) & (abs(xx - 2) < 3))
q &= own(xx, zz) == 0; pave(xx[q], zz[q], LINE)
for a in range(70, 340, 6): pave(np.arange(a, a + 3), np.full(3, 150), LINE)       # the paddock road's broken middle line, zebra crossings
for a in range(430, 650, 6): pave(np.arange(a, a + 3), np.full(3, 150), LINE)
for zc in (154, 206):
    for a in range(346, 362, 2): xx, zz = grid(a, a, zc, zc + 6); pave(xx, zz, LINE)

def bed(poly, tall=True):
    """A planting strip: kerb, grass, hedge and flowers in groups."""
    x, z = S.cells(poly); q = own(x, z) != OWN["road"]; x, z = x[q], z[q]
    d = np.array([poly.boundary.distance(__import__("shapely").Point(a + .5, b + .5)) for a, b in zip(x, z)]); t = top(x, z)
    L.put(x, t, z, np.where(d < 1, WHITE, "grass_block")); i = d >= 1
    n = np.sin(x * 0.7) + np.sin(z * 0.9 + 1) + np.sin((x + z) * 0.35)
    k = i & (n > 0.7); L.put(x[k], t[k] + 1, z[k], "azalea_leaves[persistent=true]"); k2 = i & (n > 1.5) & tall; L.put(x[k2], t[k2] + 2, z[k2], "flowering_azalea_leaves[persistent=true]")
    k = i & (n < -1.2); L.put(x[k], t[k] + 1, z[k], "short_grass")
for p_ in ([(368, 164), (379, 164), (379, 232), (368, 232)], [(368, 238), (386, 238), (398, 252), (398, 276), (368, 276)], [(446, 236), (459, 226), (459, 276), (440, 276), (438, 254)], [(478, 271), (536, 271), (536, 279), (478, 279)]): bed(Polygon(p_))
bed(LineString([(412, 268), (412.1, 268)]).buffer(8), False); 
for a, b, h_ in ((373, 246, 7), (381, 262, 6), (390, 270, 7), (452, 240, 6), (450, 262, 7), (412, 268, 6), (373, 176, 5), (374, 214, 6), (492, 275, 5), (524, 275, 6)): tree(a, b, int(top(a, b)), h=h_)

# ================================================================ small buildings
def cells_of(poly): x, z = S.cells(poly); return x, z

def shell(poly, F, h1, wall, roof, floor=GREY, deep=3, base=PANEL):
    """Walls round an outline from h 1 to h1 - 1, a flat roof with an upstand at h1. Returns its cells and which of them are wall."""
    x, z = cells_of(poly); plinth(x, z, F, base, floor, deep); L.columns(x, z, np.minimum(top(x, z), F) - 2, F - 1, base)
    s = set(zip(x.tolist(), z.tolist())); w = np.array([not {(a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)} <= s for a, b in zip(x.tolist(), z.tolist())])
    L.columns(x[w], z[w], F + 1, F + h1 - 1, wall); L.columns(x[~w], z[~w], F + 1, F + h1 - 1, "air"); L.put(x, F + h1, z, roof); L.put(x[w], F + h1 + 1, z[w], WHITES + "[type=bottom]")
    return x, z, w

def openings(poly, F, x, z, w, doors=(), windows=(), glass=TINT, door="air"):
    """Openings in the walls of a turned building. Sides are 0..3 by which side of its long axis; (side, from, to, h0, h1) in blocks along it."""
    c = np.array(poly.minimum_rotated_rectangle.exterior.coords)[:4]; e = [np.hypot(*(c[(i + 1) % 4] - c[i])) for i in range(4)]
    i = int(np.argmax(e[:2])); o, u = c[i], (c[i + 1] - c[i]) / e[i]; v = (c[(i + 2) % 4] - c[i + 1]); W_ = np.hypot(*v); v = v / W_; LN = e[i]
    p = np.c_[x + 0.5 - o[0], z + 0.5 - o[1]]; a, b = p @ u, p @ v
    side = np.where(b < 1.6, 0, np.where(b > W_ - 1.6, 1, np.where(a < 1.6, 2, np.where(a > LN - 1.6, 3, 9))))
    along = np.where(side < 2, a, b)
    for group, what in ((windows, glass), (doors, door)):
        for (sd, f, t, h0, h1) in group:
            q = w & (side == sd) & (along >= f) & (along <= t)
            for h in range(h0, h1 + 1): L.put(x[q], F + h, z[q], what)
    return LN, W_, a, b

# ---- the team offices: E, D, C and the washrooms in one row, then B; single storey, three rooms a module
OFF = (164, 185)
def office_row(x0, modules, letter, tint):
    for m in range(modules):
        a, b = x0 + 23 * m, x0 + 23 * m + 22; xx, zz = grid(a, b, OFF[0] - 2, OFF[1] + 3); F = int(np.rint(np.median(top(xx, zz))))
        plinth(xx, zz, F, GREY)
        P_ = dict(F=F)
        B(P_, a, 1, OFF[0], b, 6, OFF[1], PANEL); B(P_, a + 1, 1, OFF[0] + 1, b - 1, 6, OFF[1] - 1, "air"); B(P_, a, 7, OFF[0] - 1, b, 7, OFF[1] + 1, GREY); B(P_, a, 7, OFF[0] - 2, b, 7, OFF[0] - 2, WHITE); B(P_, a, 7, OFF[1] + 2, b, 7, OFF[1] + 2, WHITE)
        B(P_, a, 8, OFF[0], a, 8, OFF[1], ROOFS + "[type=bottom]")
        for zz_ in range(OFF[0], OFF[1] + 1): L.put([a, b], F + 3, zz_, "light_gray_concrete")
        for r_ in range(3):
            q = a + 1 + 7 * r_; n = (m * 3 + r_ + ord(letter)) % 5
            if r_: B(P_, q - 1, 1, OFF[0] + 1, q - 1, 6, OFF[1] - 1, WHITE)
            B(P_, q, 1, OFF[0], q + 3, 5, OFF[0], "air" if n in (0, 3) else "light_gray_concrete"); B(P_, q + 5, 3, OFF[0], q + 5, 4, OFF[0], TINT)
            B(P_, q, 1, OFF[1], q + 1, 4, OFF[1], "air"); B(P_, q + 3, 3, OFF[1], q + 4, 4, OFF[1], TINT)
            B(P_, q, 0, OFF[0] + 1, q + 5, 0, OFF[1] - 1, ("gray_wool", "light_gray_wool", "birch_planks", GREY, "blue_wool")[n])
            L.put(q + 2, F + 7, [169, 179], LAMP)
            y = F + 1                                                              # desks, a sofa, spares or a meeting table
            if n in (1, 2): B(P_, q + 5, 1, 169, q + 5, 1, 178, "birch_planks"); L.put(q + 5, y + 1, [171, 175], BLACK); L.put(q + 4, y, [171, 175], stair("quartz_stairs", "west"))
            elif n == 3: B(P_, q + 4, 1, 168, q + 5, 2, 173, tint); B(P_, q + 4, 1, 176, q + 5, 1, 179, "spruce_planks")
            elif n == 0: B(P_, q + 5, 1, 170, q + 5, 1, 176, stair("dark_oak_stairs", "east")); B(P_, q + 3, 1, 172, q + 3, 1, 174, slab(WHITES))
            else: B(P_, q + 3, 1, 171, q + 4, 1, 177, "spruce_planks"); L.put(q + 5, y, [172, 174, 176], stair("quartz_stairs", "east"))
            L.box(q + 5, y, OFF[1] + 1, q + 5, y + 1, OFF[1] + 1, "light_gray_concrete")                                                       # one cooling unit a room
            for k in range(3): pave(np.arange(q, q + 4), np.full(4, OFF[0] - 5 - k), "yellow_terracotta" if k % 2 == 0 else ASPHALT)
        ramp(a, b, OFF[0] - 3, -1, F, ASPHALT, "cobbled_deepslate_slab", 8); ramp(a, b, OFF[1] + 4, 1, F, ASPHALT, "cobbled_deepslate_slab", 8)
        if m == 0: write(letter, a + 9, F + 6, OFF[1] + 1, DARK, "paddock") if False else None
        ex = a if m == 0 else None
        if ex is not None:                                                         # the letter on the end wall
            lm = word(letter); r_, c_ = np.nonzero(lm); L.put(ex, F + 6 - r_, OFF[0] + 9 + c_, DARK)
office_row(76, 3, "E", "red_concrete"); office_row(158, 4, "D", "blue_concrete"); office_row(257, 3, "C", "orange_concrete"); office_row(496, 3, "B", "green_concrete")
# the washrooms at the end of the row
xx, zz = grid(328, 344, 162, 188); F = int(np.rint(np.median(top(xx, zz)))); W_ = dict(F=F); plinth(xx, zz, F, GREY)
B(W_, 328, 1, 164, 344, 6, 185, WHITE); B(W_, 329, 1, 165, 343, 6, 184, "air"); B(W_, 328, 7, 162, 344, 7, 187, GREY); B(W_, 336, 1, 165, 336, 6, 184, PANEL)
for a, c_ in ((331, "blue_concrete"), (340, "red_concrete")):
    B(W_, a, 1, 164, a + 1, 4, 164, "air"); B(W_, a - 1, 5, 164, a + 2, 5, 164, c_); B(W_, a, 1, 185, a + 1, 4, 185, "air"); B(W_, a - 2, 5, 164, a - 2, 5, 164, TINT)
    L.box(a - 2 if a < 336 else a + 3, F + 1, 170, a - 2 if a < 336 else a + 3, F + 1, 180, "quartz_block"); L.put(a, F + 7, [170, 179], LAMP)
    for zz_ in range(170, 181, 3): L.put(a - 2 if a < 336 else a + 3, F + 2, zz_, WHITE)
ramp(328, 344, 161, -1, F, ASPHALT, "cobbled_deepslate_slab", 8); ramp(328, 344, 189, 1, F, ASPHALT, "cobbled_deepslate_slab", 8)

# ---- office A, the older white block of two storeys at the brink of the lower lot
F = BAYF(630); A = dict(F=F); a0, a1 = 580, 652
xx, zz = grid(a0 - 2, a1 + 2, 152, 190); plinth(xx, zz, F, GREY); L.columns(xx, zz, np.minimum(top(xx, zz), F) - 2, F - 1, "stone_bricks")
B(A, a0, 1, 162, a1, 12, 186, WHITE); B(A, a0 + 1, 1, 163, a1 - 1, 6, 185, "air"); B(A, a0 + 1, 8, 163, a1 - 1, 12, 185, "air"); B(A, a0 - 1, 13, 161, a1 + 1, 13, 190, GREY); B(A, a0 - 1, 14, 161, a1 + 1, 14, 161, WHITES + "[type=bottom]")
B(A, a0, 7, 187, a1, 7, 190, GREY); B(A, a0, 8, 190, a1, 9, 190, "iron_bars")                                                                 # the balcony on the far side
for a in range(a0, a1 + 1, 12): B(A, a, 1, 190, a, 6, 190, WHITE); B(A, a, 8, 190, a, 12, 190, WHITE)
B(A, a0, 1, 174, a1, 6, 174, PANEL); B(A, a0, 8, 174, a1, 12, 174, PANEL)
for i, a in enumerate(range(a0 + 2, a1 - 10, 12)):
    for h in (1, 8):
        B(A, a, h, 162, a + 1, h + 3, 162, "air" if h == 1 else TINT); B(A, a + 4, h + 1, 162, a + 8, h + 3, 162, TINT); B(A, a, h, 186, a + 1, h + 3, 186, "air"); B(A, a + 4, h + 1, 186, a + 8, h + 3, 186, TINT)
        B(A, a, h, 174, a + 1, h + 3, 174, "air"); L.put(a + 4, F + h + (6 if h == 1 else 5), [168, 180], LAMP)
        if i: B(A, a - 2, h, 163, a - 2, h + (5 if h == 1 else 4), 173, WHITE); B(A, a - 2, h, 175, a - 2, h + (5 if h == 1 else 4), 185, WHITE)
        B(A, a + 5, h, 166, a + 7, h, 167, "birch_planks"); L.put(a + 6, F + h + 1, 167, "gray_carpet"); L.put(a + 6, F + h, 168, stair("quartz_stairs", "south")); B(A, a + 5, h, 182, a + 8, h, 182, "spruce_planks") if (i + h) % 2 else B(A, a + 5, h, 178, a + 8, h, 178, stair("dark_oak_stairs", "south"))
def flight(x, z, F, n, axis="x", d=1, wide=3, block="polished_andesite", h0=0):
    """n steps up from floor F + h0, `wide` across, solid beneath each tread."""
    f = {("x", 1): "east", ("x", -1): "west", ("z", 1): "south", ("z", -1): "north"}[(axis, d)]
    for k in range(1, n + 1):
        for w_ in range(wide):
            a, b = (x + d * (k - 1), z + w_) if axis == "x" else (x + w_, z + d * (k - 1))
            L.put(a, F + h0 + k, b, stair(block + "_stairs", f)); k > 1 and L.put(a, F + h0 + k - 1, b, block); L.columns(a, b, F + h0 + k + 1, F + h0 + k + 4, "air")
flight(a1 - 9, 187, F, 7, wide=3); L.box(a1 - 9, F + 8, 190, a1, F + 9, 190, "iron_bars"); L.box(a1 - 10, F + 8, 187, a1 - 10, F + 9, 189, "iron_bars")
B(A, a1 - 2, 7, 187, a1, 7, 190, GREY); B(A, a1 - 2, 8, 186, a1 - 1, 11, 186, "air")
ramp(a0, a1, 151, -1, F, ASPHALT, "cobbled_deepslate_slab", 10)
low = int(top(a1 + 6, 184))                                                         # down to the lower lot
n = F - low; X0 = a1 + 2 + n
for k in range(n):
    L.box(a1 + 3 + k, F - k, 183, a1 + 3 + k, F - k, 187, stair("stone_brick_stairs", "west")); L.columns(np.full(5, a1 + 3 + k), np.arange(183, 188), top(np.full(5, a1 + 3 + k), np.arange(183, 188)) - 1, F - k - 1, "stone_bricks")
    xx, zz = grid(a1 + 3 + k, a1 + 3 + k, 183, 187); t = top(xx, zz); L.columns(xx, zz, F - k + 1, np.maximum(t, F - k + 1) + 2, "air")
for a in range(a0 + 4, a1 - 4, 9): L.box(a, F - 5, 190, a + 4, F - 3, 190, TINT)

# ---- the centre house: a D with its flat side to the pits, a deep roof on slim columns, restaurant below, lounge above
cseg = at_x(415); F = cseg["F"]; C = dict(F=F); D_ = CIRC["building-5"].buffer(0)
x, z = cells_of(D_.buffer(1)); plinth(x, z, F, GREY)
x, z = cells_of(D_); dd = cKDTree(np.array(D_.exterior.segmentize(0.4).coords)).query(np.c_[x + 0.5, z + 0.5])[0]
inn, ring = dd >= 7, (dd >= 7) & (dd < 8.05)
L.put(x[inn], F, z[inn], "polished_diorite"); L.put(x, F + 10, z, GREY); L.put(x[inn], F + 10, z[inn], "brown_wool"); L.put(x, F + 18, z, ROOF); r1 = dd < 1.6; L.put(x[r1], F + 18, z[r1], WHITE); L.put(x[dd < 1.05], F + 19, z[dd < 1.05], slab(WHITES)); r2 = dd < 1.05; L.put(x[r2], F + 11, z[r2], PANE); L.put(x[r2], F + 10, z[r2], WHITE)
ang = np.arctan2(z[ring] - 205, x[ring] - 416); mull = np.floor(ang * 34 / (2 * np.pi) * 2).astype(int) % 4 == 0
for h in list(range(1, 10)) + list(range(11, 18)): L.put(x[ring], F + h, z[ring], np.where(mull | (h in (1, 9, 17)), WHITE, GLASS))
for px, pz in [(int(p.x), int(p.y)) for p in (D_.buffer(-3).exterior.interpolate(t, normalized=True) for t in np.linspace(0, 1, 17)[:-1])]:
    for h0, h1 in ((1, 9), (11, 17)): L.box(px, F + h0, pz, px, F + h1, pz, "diorite_wall")
for a, b, h in ((414, 419, 1),): L.box(a, F + h, 171, b, F + h + 4, 173, "air")    # doors: to the pits, to the garden side
q = ring & (z > 230) & (abs(x - 414) < 3); [L.put(x[q], F + h, z[q], "air") for h in range(1, 6)]; q = ring & (z > 230) & (abs(x - 404) < 2); [L.put(x[q], F + h, z[q], "air") for h in range(11, 15)]
B(C, 409, 11, 171, 422, 16, 173, "air")
flight(396, 180, F, 10, "z", 1, 4); L.box(396, F + 10, 180, 399, F + 10, 189, "air"); 
for k in range(1, 11): L.put(np.arange(396, 400), F + k, 179 + k, stair("polished_andesite_stairs", "south")); k > 1 and L.put(np.arange(396, 400), F + k - 1, 179 + k, "polished_andesite")
L.box(400, F + 11, 179, 400, F + 12, 189, PANE); L.box(396, F + 11, 179, 399, F + 12, 179, PANE); L.box(395, F + 11, 180, 395, F + 12, 189, PANE)
B(C, 404, 1, 184, 404, 9, 206, WHITE); B(C, 404, 1, 206, 436, 9, 206, WHITE); B(C, 404, 1, 192, 404, 4, 194, "air"); B(C, 424, 1, 206, 427, 5, 206, "air")        # kitchen inside, tables all round
B(C, 405, 1, 184, 436, 9, 184, WHITE); B(C, 436, 1, 184, 436, 9, 206, WHITE); B(C, 418, 1, 184, 420, 4, 184, "air")
B(C, 408, 1, 204, 434, 1, 205, "polished_diorite"); L.put(np.arange(408, 434, 4), F + 1, 205, "smoker"); L.put(np.arange(410, 434, 4), F + 1, 205, "cauldron"); B(C, 408, 1, 194, 430, 1, 195, "quartz_block")
for a in range(394, 442, 6):
    for b in (212, 219, 226):
        if inside(D_.buffer(-11), a, b): table(a, F + 1, b)
for a in range(392, 444, 7):
    for b in range(180, 228, 8):
        if inside(D_.buffer(-11), a, b) and not (393 <= a <= 403 and b < 194): table(a, F + 11, b) if (a + b) % 3 else (L.box(a, F + 11, b, a + 2, F + 11, b, stair("dark_oak_stairs", "south")), L.box(a, F + 11, b - 2, a + 2, F + 11, b - 2, slab(WHITES)))
B(C, 424, 11, 200, 436, 11, 200, "polished_blackstone"); B(C, 424, 12, 200, 436, 12, 200, slab(WHITES)); B(C, 424, 11, 203, 436, 14, 203, "dark_oak_planks"); L.put(np.arange(425, 436, 2), F + 12, 203, LAMP)
for a in range(392, 446, 8):
    for b in range(178, 240, 8):
        if inside(D_.buffer(-8), a, b): L.put(a, F + 9, b, WHITE); L.put(a, F + 9, b, LAMP); L.put(a, F + 17, b, "lantern[hanging=true]")
L.box(405, F + 19, 168, 441, F + 20, 202, PANEL); L.box(406, F + 19, 169, 440, F + 20, 201, "air")                                             # the plant deck behind its screen
for a in (409, 418, 427, 435):
    for b in (173, 182, 191): L.box(a, F + 19, b, a + 4, F + 21, b + 4, "light_gray_concrete"); L.box(a + 1, F + 22, b + 1, a + 3, F + 22, b + 3, slab(ROOFS))
ramp(383, 449, 163, -1, F, ASPHALT, "cobbled_deepslate_slab", 10)
# the closed bridge to the pit building's first floor
B(C, 409, 10, REAR, 422, 10, 171, GREY); B(C, 409, 11, REAR + 1, 409, 17, 170, PANEL); B(C, 422, 11, REAR + 1, 422, 17, 170, PANEL); B(C, 409, 13, REAR + 3, 409, 15, 160, TINT); B(C, 422, 13, REAR + 3, 422, 15, 160, TINT)
B(C, 410, 11, REAR - 1, 421, 16, 170, "air"); B(C, 409, 18, BACK + 6, 422, 18, 170, WHITE); B(C, 409, 17, BACK + 6, 422, 17, REAR, PANEL); B(C, 410, 17, REAR, 421, 17, 170, "air"); B(C, 409, 9, REAR + 1, 422, 9, 163, WHITE)
for b in (120, 132, 145, 157): B(C, 413, 17, b, 418, 17, b, WHITE); B(C, 414, 17, b, 417, 17, b, LAMP); B(C, 411, 9, b, 420, 9, b, LAMP) if b in (132, 157) else None
for b in (127, 146): 
    for a in (410, 421): L.columns(a, b, int(top(a, b)), F + 8, "diorite_wall"); L.put(a, int(top(a, b)), b, GREY); B(C, a, 8, b, a, 8, b, WHITE)

# ---- the SMSC office on the edge of the B lot: one storey, all glass to the lower lot, under a deep flat slab on round columns
F, up_ = int(np.median(top(np.full(60, 594), np.arange(200, 260)))), 60; M = dict(F=F)
x, z = grid(545, 573, 197, 267); t = top(x, z); L.columns(x, z, np.minimum(t, up_) - 1, up_ - 1, "stone_bricks"); L.put(x, np.maximum(t, up_), z, ASPHALT)
L.box(552, up_ + 1, 267, 573, up_ + 1, 267, WHITE)
x, z = grid(574, 596, 196, 268); plinth(x, z, F, GREY)
B(M, 574, 1, 197, 590, 8, 267, PANEL); B(M, 575, 1, 198, 589, 8, 266, "air"); B(M, 590, 1, 199, 590, 8, 265, GLASS)
B(M, 573, 9, 196, 596, 9, 268, GREY); B(M, 596, 9, 196, 596, 9, 268, WHITE); B(M, 573, 9, 196, 596, 9, 196, WHITE); B(M, 573, 9, 268, 596, 9, 268, WHITE); B(M, 573, 10, 196, 596, 10, 268, ROOFS + "[type=bottom]"); B(M, 580, 10, 206, 584, 12, 209, "light_gray_concrete"); B(M, 580, 10, 236, 584, 12, 239, "light_gray_concrete")
for b in range(199, 267, 6): B(M, 590, 1, b, 590, 8, b, WHITE)
for b in range(201, 266, 10): B(M, 595, 1, b, 595, 8, b, "diorite_wall")
B(M, 590, 1, 230, 590, 5, 232, "air"); B(M, 575, 0, 198, 589, 0, 266, "polished_diorite")
for b in range(202, 264, 8): L.box(577, F + 1, b, 577, F + 1, b + 4, "birch_planks"); L.put(577, F + 2, b + 2, BLACK); L.put(578, F + 1, b + 2, stair("quartz_stairs", "east")); L.put([582, 593], F + 9, b, LAMP)
B(M, 584, 1, 226, 584, 1, 236, "polished_blackstone"); B(M, 575, 1, 219, 583, 8, 219, WHITE); B(M, 575, 1, 245, 583, 8, 245, WHITE)
for a_ in range(196, 269):                                                          # its forecourt meets the lower lot in half steps
    h = 2 * F
    for x_ in range(597, 620):
        t = int(top(x_, a_)); g_ = 2 * t - h
        if g_ == 0: break
        h += int(np.sign(g_)); y = h // 2; t > y and L.columns(x_, a_, y + 1, t + 2, "air"); L.columns(x_, a_, min(t, y) - 2, y, ASPHALT); h % 2 and L.put(x_, y + 1, a_, slab("cobbled_deepslate_slab"))

# ---- the fuel station on its concrete pad by the pond road
pad_ = Polygon([(719, 125), (731, 128), (716, 170), (706, 186), (700, 182)]); x, z = S.cells(pad_); F = int(np.median(top(x, z))); q = own(x, z) != OWN["road"]; x, z = x[q], z[q]; t = top(x, z)
F = 45; L.columns(x, z, np.minimum(t, F) - 3, F, GREY); q = t > F; L.columns(x[q], z[q], F + 1, t[q] + 1, "air")
L.box(717, F + 10, 127, 728, F + 10, 150, WHITE); L.box(716, F + 10, 126, 729, F + 11, 126, RED); L.box(716, F + 10, 151, 729, F + 11, 151, RED); L.box(716, F + 10, 126, 716, F + 11, 151, RED); L.box(729, F + 10, 126, 729, F + 11, 151, RED)
for a in (719, 726):
    for b in (130, 147): L.columns(a, b, int(top(a, b)) - 2, F + 9, WHITE)
for b in (134, 141): L.box(721, F, b, 724, F + 1, b + 3, WHITE); L.box(722, F + 2, b, 722, F + 4, b, RED); L.box(722, F + 2, b + 3, 722, F + 4, b + 3, RED); L.put(722, F + 4, [b, b + 3], BLACK); L.put(722, F + 10, b + 1, LAMP)
L.columns(*grid(712, 718, 156, 161), F - 3, F, GREY); L.box(712, F + 1, 156, 718, F + 6, 161, WHITE); L.box(713, F + 1, 157, 717, F + 6, 160, "air"); L.box(711, F + 7, 155, 719, F + 7, 162, GREY); L.box(714, F + 1, 156, 715, F + 4, 156, "air"); L.box(718, F + 2, 157, 718, F + 4, 160, GLASS); L.put(715, F + 7, 158, LAMP); L.box(713, F + 1, 160, 717, F + 1, 160, "birch_planks")

# ---- the service house (two storeys) and the tyre service garage, standing askew in the S lot
g_ = SUR["building-69"]; F = int(np.median(top(*cells_of(g_)))); x, z, w = shell(g_, F, 15, "light_gray_concrete", GREY)
LN, WD, a, b = openings(g_, F, x, z, w)
wd = [(s_, f, f + 4, h, h + 2) for s_ in (0, 1) for f in np.arange(4, LN - 6, 8) for h in (3, 10)]
openings(g_, F, x, z, w, windows=wd, doors=[(0, LN / 2 - 2, LN / 2 + 2, 1, 5), (1, LN / 2 - 2, LN / 2 + 2, 1, 5), (2, 4, 7, 1, 4)])
L.put(x[~w], F + 7, z[~w], GREY); L.put(x[w], F + 7, z[w], WHITE)
cx, cz = int(g_.centroid.x), int(g_.centroid.y); flight(cx - 4, cz - 1, F, 7, "x", 1, 3); L.box(cx - 4, F + 7, cz - 1, cx + 1, F + 7, cz + 1, "air"); [L.put(cx - 5 + k, F + k, [cz - 1, cz, cz + 1], stair("polished_andesite_stairs", "east")) for k in (5, 6, 7)]
L.box(cx - 4, F + 8, cz - 2, cx + 1, F + 8, cz - 2, "iron_bars"); L.box(cx - 4, F + 8, cz + 2, cx + 1, F + 8, cz + 2, "iron_bars")
for k in ((-10, 9), (8, -8), (-5, 5), (12, -12)):
    if inside(g_.buffer(-4), cx + k[0], cz + k[1]): [table(cx + k[0], F + h, cz + k[1]) for h in (1, 8)]; L.put(cx + k[0] + 2, F + 7, cz + k[1] + 2, LAMP); L.put(cx + k[0] + 2, F + 15, cz + k[1] + 2, LAMP)
g_ = SUR["building-71"]; F = int(np.median(top(*cells_of(g_)))); x, z, w = shell(g_, F, 12, PANEL, GREY)
LN, WD, a, b = openings(g_, F, x, z, w)
s0 = 0 if (np.mean(z[(b < 2)]) < np.mean(z[b > WD - 2])) else 1                     # the roller doors look to the service house
dr = [(s0, 5 + 13 * i, 11 + 13 * i, 1, 8) for i in range(6)]
openings(g_, F, x, z, w, windows=[(1 - s0, f, f + 5, 7, 9) for f in np.arange(5, LN - 8, 11)], doors=[d for i, d in enumerate(dr) if i in (1, 2, 4)])
openings(g_, F, x, z, w, windows=[d for i, d in enumerate(dr) if i not in (1, 2, 4)], glass="light_gray_concrete", doors=[(2, 6, 8, 1, 4)])
ins_ = ~w; stack = ins_ & ((np.abs(b - WD / 2 - (1 - 2 * (1 - s0)) * 4) < 1.5)) & (np.floor(a / 3) % 3 != 0) & (a > 5) & (a < LN - 5)      # tyres on racks
for h in (1, 2, 3): L.put(x[stack], F + h, z[stack], BLACK if h != 2 else "gray_wool")
q = ins_ & (np.floor(a) % 12 == 6) & (np.abs(b - WD / 2) < 3); L.put(x[q], F + 12, z[q], LAMP)
for poly in (SUR["building-69"], g_):                                              # yards levelled to their floors by half steps
    pass

# ---- the former medical room, now the course vehicles' base, on the pit exit yard
g_ = CIRC["building-4"]; F = 51; x, z, w = shell(g_, F, 10, WHITE, WHITE, deep=5, base="stone_bricks")
LN, WD, a, b = openings(g_, F, x, z, w); fr = 0 if np.mean(z[b < 2]) < np.mean(z[b > WD - 2]) else 1; we = 2 if np.mean(x[a < 2]) < np.mean(x[a > LN - 2]) else 3
openings(g_, F, x, z, w, windows=[(1 - fr, 6, LN - 6, 4, 6)] + [(fr, f, f + 5, 4, 6) for f in (22, 34, 46)], doors=[(we, 3 + 6 * i, 6.5 + 6 * i, 1, 6) for i in range(3)] + [(fr, 10, 14, 1, 5), (fr, 56, 58, 1, 4)])
q = ~w & (np.abs(a - LN / 2) < 0.6); [L.put(x[q], F + h, z[q], WHITE) for h in range(1, 10)]; q &= np.abs(b - WD / 2) < 2; [L.put(x[q], F + h, z[q], "air") for h in range(1, 5)]
q = ~w & (np.floor(a) % 10 == 5) & (np.abs(b - WD / 2) < 2); L.put(x[q], F + 10, z[q], LAMP)
c_ = np.array(["#..#", "#..#", "####", "#..#", "#..#"])
xx, zz = grid(700, 765, 38, 68); q = (own(xx, zz) == 0) & (top(xx, zz) >= 48); pave(xx[q], zz[q], ASPHALT)
for h in (8, 9): L.put(x[w], F + h, z[w], BLUE if h == 8 else WHITE)
xx, zz = grid(766, 850, 40, 92); q = (own(xx, zz) == 0) & ~inside(g_.buffer(1), xx + .5, zz + .5) & (zz < 76); xx, zz = xx[q], zz[q]; t = top(xx, zz); L.columns(xx, zz, np.minimum(t, F) - 1, np.maximum(t, F), ASPHALT)

hi = a < 18; L.put(x[hi & w], F + 11, z[hi & w], WHITE); L.put(x[hi], F + 12, z[hi], GREY); L.put(x[hi & w], F + 13, z[hi & w], WHITES + "[type=bottom]"); L.put(x[hi & w], F + 12, z[hi & w], WHITE)          # its higher end
L.put(x[hi & ~w], F + 11, z[hi & ~w], "light_gray_concrete")
for f in range(24, int(LN) - 4, 9):                                                # roof lights and vents, as the photograph from the air shows
    q = (np.abs(a - f) < 1.6) & (np.abs(b - WD / 2) < 1.6); L.put(x[q], F + 11, z[q], "light_gray_concrete"); q &= np.abs(a - f) < 1; L.put(x[q], F + 12, z[q], slab(ROOFS))
def van(x0, z0, stripe, col=WHITE, light=RED):
    """A course vehicle along x: 11 by 5."""
    xx, zz = grid(x0, x0 + 10, z0, z0 + 4)
    y = int(np.maximum(top(xx, zz), F).max())
    for i in (x0 + 2, x0 + 8):
        for j in (z0, z0 + 4): L.columns(i, j, int(top(i, j)) + 1, y + 1, BLACK)
    L.box(x0, y + 2, z0, x0 + 10, y + 5, z0 + 4, col); L.box(x0, y + 3, z0, x0 + 10, y + 3, z0, stripe); L.box(x0, y + 3, z0 + 4, x0 + 10, y + 3, z0 + 4, stripe); L.box(x0 + 9, y + 4, z0, x0 + 10, y + 4, z0 + 4, BLACK); L.box(x0 + 10, y + 5, z0, x0 + 10, y + 5, z0 + 4, "air")
    L.box(x0 + 7, y + 6, z0 + 1, x0 + 7, y + 6, z0 + 3, light)
for i, (c_, st, li) in enumerate(((WHITE, RED, RED), (WHITE, RED, RED), (RED, WHITE, RED), ("yellow_concrete", BLACK, "orange_concrete"))): van(790 + 14 * i, 60, st, c_, li)

# ---- the west course's control tower
g_ = CIRC["building-1"].buffer(0); F = 95; x, z, w = shell(g_, F, 18, WHITE, GREY)
L.put(x[~w], F + 9, z[~w], GREY); L.put(x[w], F + 9, z[w], WHITE)
for h in (12, 13, 14, 15): L.put(x[w], F + h, z[w], np.where((x[w] + z[w]) % 6 == 0, WHITE, GLASS))
x2, z2 = cells_of(g_.buffer(3)); q = ~inside(g_, x2 + .5, z2 + .5) & np.isin(own(x2, z2), (0, 4)); L.put(x2[q], F + 9, z2[q], GREY)
s_ = set(zip(x2.tolist(), z2.tolist())); e = np.array([not {(i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)} <= s_ for i, j in zip(x2.tolist(), z2.tolist())]) & q
L.put(x2[e], F + 10, z2[e], "iron_bars"); L.put(x2[e], F + 11, z2[e], "iron_bars")
cx, cz = -1541, 1790; flight(cx - 5, cz - 1, F, 9, "x", 1, 3); L.box(cx - 5, F + 9, cz - 1, cx + 2, F + 9, cz + 1, "air"); [L.put(cx - 6 + k, F + k, [cz - 1, cz, cz + 1], stair("polished_andesite_stairs", "east")) for k in (6, 7, 8, 9)]
E_ = [(int(i), int(j)) for i, j in zip(x[w], z[w])]
sou = max((p for p in E_ if abs(p[0] + 1543) < 2), key=lambda p: p[1]); 
for h in range(1, 5): L.box(sou[0] - 1, F + h, sou[1] - 2, sou[0] + 1, F + h, sou[1] + 1, "air")
for h in range(10, 14): L.box(sou[0] - 1, F + h, sou[1] - 2, sou[0] + 1, F + h, sou[1], "air")
for i in range(0, len(E_), 9): L.box(E_[i][0], F + 4, E_[i][1], E_[i][0], F + 6, E_[i][1], TINT)
L.box(-1540, F + 19, 1789, -1540, F + 30, 1789, "iron_bars"); L.put([-1546, -1537], F + 18, 1792, LAMP); L.put([-1546, -1537], F + 9, 1792, LAMP); L.box(-1548, F + 10, 1793, -1541, F + 10, 1793, "birch_planks"); L.put([-1547, -1544], F + 11, 1793, BLACK)

# ================================================================ life in the paddock: transporters, tents, cars, lamps
def base(x0, x1, z0, z1):
    xx, zz = grid(x0, x1, z0, z1); t = top(xx, zz); return int(t.max()), xx, zz, t

def truck(x0, z0, body, cab, L_=24, stripe=None):
    """A transporter backed up to the garages: 5 wide, its cab away from the building, awning and steps at the side."""
    y, *_ = base(x0, x0 + 4, z0, z0 + L_ + 5)
    for b in (z0 + 2, z0 + 5, z0 + L_ + 1, z0 + L_ - 6):
        for a in (x0, x0 + 4): L.columns(a, b, int(top(a, b)) + 1, y + 1, BLACK)
    L.box(x0, y + 2, z0, x0 + 4, y + 8, z0 + L_, body); L.box(x0, y + 2, z0 + L_ + 1, x0 + 4, y + 2, z0 + L_ + 5, DARK)
    L.box(x0, y + 3, z0 + L_ + 2, x0 + 4, y + 6, z0 + L_ + 5, cab); L.box(x0, y + 5, z0 + L_ + 5, x0 + 4, y + 5, z0 + L_ + 5, BLACK); L.put([x0, x0 + 4], y + 5, z0 + L_ + 4, BLACK); L.put([x0, x0 + 4], y + 3, z0 + L_ + 5, "yellow_concrete")
    if stripe: L.box(x0, y + 4, z0, x0, y + 5, z0 + L_, stripe); L.box(x0 + 4, y + 4, z0, x0 + 4, y + 5, z0 + L_, stripe)
    L.box(x0 + 1, y + 2, z0, x0 + 3, y + 7, z0, GREY)

def tent(x0, x1, z0, z1, colour):
    y, xx, zz, t = base(x0, x1, z0, z1)
    for a in (x0, x1):
        for b in (z0, z1): L.columns(a, b, int(top(a, b)) + 1, y + 6, "andesite_wall")
    m = (x1 - x0) // 2
    for k in range(m + 1): L.box(x0 + k, y + 7 + k // 2, z0, x0 + k, y + 7 + k // 2, z1, colour if k % 4 < 3 else WHITE); L.box(x1 - k, y + 7 + k // 2, z0, x1 - k, y + 7 + k // 2, z1, colour if k % 4 < 3 else WHITE); k % 2 == 0 and k and (L.box(x0 + k, y + 6 + k // 2, z0, x0 + k, y + 6 + k // 2, z1, colour), L.box(x1 - k, y + 6 + k // 2, z0, x1 - k, y + 6 + k // 2, z1, colour))
    for b in range(z0 + 3, z1 - 1, 5):
        for a in range(x0 + 3, x1 - 1, 5): yy = int(top(a, b)); int(top(a - 1, b)) == yy == int(top(a + 1, b)) and table(a, yy + 1, b)

def stack(x0, z0, colours):
    y, xx, zz, t = base(x0, x0 + 11, z0, z0 + 4); L.columns(xx, zz, t + 1, y, GREY) if (t < y).any() else None
    for i, c_ in enumerate(colours): L.box(x0, y + 1 + 5 * i, z0, x0 + 11, y + 5 + 5 * i, z0 + 4, c_); L.box(x0 + 11, y + 2 + 5 * i, z0 + 1, x0 + 11, y + 4 + 5 * i, z0 + 3, GREY)

wool = {"white": "white_wool"}
for g in SEG:
    if g["kind"] != "bay": continue
    b, x0 = g["team"], g["x0"]; t_ = TEAMS[b]
    if not t_: stack(x0 + 4, 122, ["red_terracotta", "blue_terracotta"]); stack(x0 + 20, 122, ["light_gray_concrete"]); stack(x0 + 20, 130, ["orange_terracotta", "white_terracotta"]); continue
    if 380 <= x0 + 20 <= 430: spots = (x0 + 2, None, None)
    else: spots = ((x0 + 3, x0 + 10, x0 + 30), (x0 + 1, x0 + 32, x0 + 22), (x0 + 6, x0 + 27, x0 + 34))[b % 3]
    for i, sx in enumerate(spots):
        if sx is None or (i == 2 and b % 3 == 0 and False): continue
        if (b + i) % 4 == 3: continue
        truck(sx, 119 + (b + i) % 3, WHITE if (i + b) % 2 else t_[1], t_[1] if t_[1] != WHITE else t_[2], 22 + (b * i) % 4, None if (i + b) % 2 == 0 else (t_[2] if t_[1] == WHITE else t_[1]))
    if b % 3 == 0 and not 380 <= x0 + 20 <= 430: tent(x0 + 16, x0 + 27, 121, 142, "white_wool")
    if b % 3 == 1 and not 380 <= x0 + 20 <= 430: tent(x0 + 8, x0 + 19, 121, 138, "red_wool" if b % 2 else "white_wool")
    if b % 3 == 2 and not 380 <= x0 + 20 <= 430: tent(x0 + 13, x0 + 24, 122, 140, "blue_wool" if b % 2 else "white_wool")

def car(x0, z0, colour, d=1):
    """A parked car, 4 by 9, along z."""
    y, xx, zz, t = base(x0, x0 + 3, z0, z0 + 8)
    if t.min() < y - 1 or (own(xx, zz) == OWN["road"]).any(): return
    for a in (x0, x0 + 3):
        for b in (z0 + 1, z0 + 7): L.columns(a, b, int(top(a, b)) + 1, y + 1, BLACK)
    L.box(x0, y + 1, z0 + 2, x0 + 3, y + 1, z0 + 6, colour); L.box(x0 + 1, y + 1, z0, x0 + 2, y + 1, z0 + 8, colour); L.box(x0, y + 2, z0, x0 + 3, y + 2, z0 + 8, colour)
    L.box(x0, y + 3, z0 + 3, x0 + 3, y + 3, z0 + 6, BLACK); L.box(x0, y + 4, z0 + 3, x0 + 3, y + 4, z0 + 6, slab(WHITES if colour == WHITE else ROOFS))
    f = z0 + 8 if d > 0 else z0; L.put([x0, x0 + 3], y + 2, f, WHITE); L.put([x0, x0 + 3], y + 2, z0 if d > 0 else z0 + 8, RED)
paints = [WHITE, WHITE, WHITE, "light_gray_concrete", BLACK, BLACK, DARK, BLUE, RED, "cyan_terracotta"]
for a, b, rows in ((82, 147, (194, 219, 232, 257, 269)), (160, 250, (194, 219, 232, 257, 269)), (261, 341, (194, 219, 232, 257, 269)), (481, 531, (218, 231)), (481, 546, (255,))):
    for r_ in rows:
        for q in range(a, b - 4, 5):
            if rng.random() < (0.45 if r_ == 194 else 0.22): car(q + 1, r_, paints[rng.integers(len(paints))], 1 if rng.random() < 0.6 else -1)
for a in (100, 146, 208, 262, 330, 376, 452, 520, 566, 610): lamp(a, 158, -1)     # lamps along the office fronts and through the lots
for a in (120, 200, 300): lamp(a, 211, 1); lamp(a, 249, 1)
for a, b in ((500, 212), (540, 247), (62, 200), (-34, 128), (60, 120), (464, 200)):
    if own(a, b) == 0: lamp(a, b, 1)
for a, b in ((152, 172), (253, 172), (324, 172), (366, 172), (464, 176), (572, 172)):                                                          # drink machines and bins between the offices
    y = int(top(a, b)); 
    for k, c_ in enumerate((RED, WHITE, BLUE)): yy = int(top(a, b + 2 * k)); L.box(a, yy + 1, b + 2 * k, a, yy + 4, b + 2 * k, c_); L.put(a, yy + 3, b + 2 * k, LAMP); yy2 = int(top(a, b + 2 * k + 1)); L.box(a, yy2 + 1, b + 2 * k + 1, a, yy2 + 4, b + 2 * k + 1, c_)
L.save()
