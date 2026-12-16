"""Keralis passes on the finished circuit: pit wall stands, grid panels, marshal posts
with light panels, and the podium. Run: python3 kx_furniture.py pitwall|marshals|podium

Frame as zx_*: cells (r, y, f) in world y; r + north, f + west. Reads the circuit as it
stands now from kx_now (app/out/rk_*.grid.json)."""
import math
import sys
from zx_common import write, lap, left_normal
import kx_now

NOW = kx_now.load()
Y = 68  # pit lane and straight top block

# --- 1. pit wall: eleven team stands, grid panels, pit lane marshals ----------
# 2026 order by 2025 constructors' standings, champion nearest the pit exit (+r).
TEAMS = [  # (team, primary, secondary)
    ("Cadillac", "white_concrete", "black_concrete"),
    ("Alpine", "light_blue_concrete", "pink_concrete"),
    ("Audi", "light_gray_concrete", "red_concrete"),
    ("Haas", "white_concrete", "red_concrete"),
    ("Aston Martin", "green_concrete", "lime_concrete"),
    ("Racing Bulls", "white_concrete", "blue_concrete"),
    ("Williams", "blue_concrete", "light_blue_concrete"),
    ("Ferrari", "red_concrete", "white_concrete"),
    ("Red Bull", "blue_concrete", "red_concrete"),
    ("Mercedes", "black_concrete", "light_gray_concrete"),
    ("McLaren", "orange_concrete", "black_concrete"),
]
STAND_R0, STAND_STEP, STAND_LEN = -35, 6, 5   # r -35..-31, -29..-25 ... 25..29; gaps fall on -30+6i


def pitwall():
    c = {}
    for i, (_, prim, sec) in enumerate(TEAMS):
        a = STAND_R0 + STAND_STEP * i
        for r in range(a, a + STAND_LEN):
            end = r in (a, a + STAND_LEN - 1)
            # deck cantilevered from the wall over the fast lane, 3 clear below
            c[(r, Y + 4, 21)] = "smooth_quartz"
            c[(r, Y + 4, 22)] = "smooth_quartz_slab[type=top]"
            # wall side: team-colour desk, screens above it; quartz columns at the ends
            c[(r, Y + 5, 21)] = "smooth_quartz" if end else prim
            c[(r, Y + 6, 21)] = "smooth_quartz" if end else "black_stained_glass"
            # bench: five seats facing the screens and the track
            c[(r, Y + 5, 22)] = "polished_blackstone_stairs[facing=west]"
            c[(r, Y + 6, 22)] = "air"
            # roof: secondary colour band on the track edge, white over the bench
            c[(r, Y + 7, 21)] = sec
            c[(r, Y + 7, 22)] = "smooth_quartz_slab[type=bottom]"
        # rail at the open pit-lane side ends
        for r in (a, a + STAND_LEN - 1):
            c[(r, Y + 6, 22)] = "white_stained_glass_pane[east=true,west=true]"
    # grid light panels on the wall, one per grid row (dark: no start sequence running)
    for r in (0, -18, -30):
        c[(r, Y + 2, 21)] = "black_concrete"
        c[(r, Y + 3, 21)] = "redstone_lamp[lit=false]"
        c[(r, Y + 4, 21)] = "black_concrete"
    # pit entry and exit marshal posts on the grass at the lane's ends
    for r in (-38, 33):
        c[(r, Y + 1, 25)] = "smooth_quartz"
        c[(r, Y + 2, 25)] = "smooth_quartz"
        c[(r, Y + 3, 25)] = "orange_concrete"
        c[(r, Y + 4, 25)] = "smooth_quartz_slab[type=bottom]"
        c[(r, Y + 1, 24)] = "red_candle[candles=3,lit=false]"   # extinguishers
    return c


# --- 2. marshal posts with light panels, outside every corner -------------------
S, _ = lap()
# (label, sample index of the apex) - found from curvature peaks and the brief's waypoints
CORNERS = [("T1", 100), ("T2 dip", None), ("T3", None), ("T4", 237), ("T5", 263),
           ("hairpin", 371), ("double right", 463), ("esses in", 506), ("esses out", 538),
           ("final curve", 575)]
SOFT = ("air", "cave_air", "short_grass", "tall_grass", "fern", "bush", "leaf_litter", "wildflowers",
        "sugar_cane", "poppy", "dandelion", "large_fern", "firefly_bush", "short_dry_grass",
        "tall_dry_grass", "dead_bush")
GROUND = ("grass_block", "dirt", "coarse_dirt", "rooted_dirt", "dirt_path", "packed_mud", "mud",
          "sand", "red_sand", "terracotta", "red_terracotta", "brown_terracotta", "smooth_sandstone",
          "cut_sandstone", "sandstone", "podzol", "moss_block", "gravel", "hay_block",
          "yellow_terracotta", "stone", "andesite", "tuff", "calcite")


def soft(b):
    return b is None or "leaves" in b or any(b.startswith(s) for s in SOFT)


def top(r, f):
    for y in range(89, 59, -1):
        b = NOW.get((r, y, f))
        if not soft(b):
            return y, b.split("[")[0]
    return None, None


def is_barrier(b):
    return b and ("wall" in b or "iron_bars" in b or "wool" in b)


def nearest(r, f):
    """Distance to the nearest centre-line sample."""
    return min(math.hypot(p["r"] - r, p["f"] - f) for p in S[::3])


def find_k(label):
    targets = {"T2 dip": (42, 57), "T3": (22, 77)}
    tr, tf = targets[label]
    return min(range(len(S)), key=lambda k: math.hypot(S[k]["r"] - tr, S[k]["f"] - tf))


def hut_ok(cr, cf):
    ys = []
    for dr in (-1, 0, 1):
        for df in (-1, 0, 1):
            y, b = top(cr + dr, cf + df)
            if y is None or b not in GROUND:
                return None
            if nearest(cr + dr, cf + df) < 7.0:
                return None
            # nothing built above (a barrier, a stand, a fence) within the hut's height
            for yy in range(y + 1, y + 6):
                bb = NOW.get((cr + dr, yy, cf + df))
                if not soft(bb):
                    return None
            ys.append(y)
    if max(ys) - min(ys) > 1:
        return None
    return max(ys)


def axis(vr, vf):
    """Dominant axis direction of a vector: one of (1,0),(-1,0),(0,1),(0,-1)."""
    if abs(vr) >= abs(vf):
        return (1 if vr > 0 else -1, 0)
    return (0, 1 if vf > 0 else -1)


def site_post(label, k):
    p = S[k]
    nr, nf = left_normal(p)
    sgn = -1 if p["kappa"] > 0 else 1          # outside of the turn
    for side in (sgn, -sgn):                   # inside only where the outside is sea or lake
        got = site_side(k, nr * side, nf * side)
        if got:
            return got
    return None


def site_side(k, orr, of):
    p = S[k]
    bar = None
    for d in range(5, 20):
        r, f = round(p["r"] + orr * d), round(p["f"] + of * d)
        col = [NOW.get((r, y, f)) for y in range(64, 80)]
        if any(is_barrier(b) for b in col):
            bar = d
            break
    start = (bar + 3) if bar else 9
    for d in range(start, start + 8):
        for shift in (0, -4, 4, -8, 8, -14, 14):
            q = S[(k + shift) % len(S)]
            cr, cf = round(q["r"] + orr * d), round(q["f"] + of * d)
            g = hut_ok(cr, cf)
            if g is not None:
                return cr, cf, g, k + shift
    return None


def marshals():
    c = {}
    log = []
    for label, k in CORNERS:
        if k is None:
            k = find_k(label)
        got = site_post(label, k)
        if not got:
            log.append(f"{label}: no site found")
            continue
        cr, cf, g, kk = got
        apex, back = S[kk], S[(kk - 18) % len(S)]
        tdir = axis(apex["r"] - cr, apex["f"] - cf)          # face toward the track
        pdir = axis(back["r"] - cr, back["f"] - cf)          # panel faces oncoming cars
        if pdir == tdir:
            vr, vf = back["r"] - cr, back["f"] - cf
            pdir = (0, 1 if vf > 0 else -1) if tdir[0] else (1 if vr > 0 else -1, 0)
        for dr in (-1, 0, 1):
            for df in (-1, 0, 1):
                r, f = cr + dr, cf + df
                y0, _ = top(r, f)
                for y in range(y0 + 1, g):
                    c[(r, y, f)] = "packed_mud"
                c[(r, g, f)] = "smooth_stone"
                for y in range(g + 1, g + 6):
                    c[(r, y, f)] = "air"
                corner = dr != 0 and df != 0
                on_t = (dr, df) == tdir
                on_p = (dr, df) == pdir
                if corner:
                    for y in (g + 1, g + 2, g + 3):
                        c[(r, y, f)] = "smooth_quartz"
                    # frame sides of the panel on the two posts of its face
                    if (pdir[0] and dr == pdir[0]) or (pdir[1] and df == pdir[1]):
                        c[(r, g + 3, f)] = "black_concrete"
                elif on_t:
                    c[(r, g + 1, f)] = "white_concrete"            # low protective wall
                elif on_p:
                    c[(r, g + 2, f)] = "black_concrete"
                    c[(r, g + 3, f)] = "verdant_froglight"        # the light panel, green
                # roof with an orange band on the track side
                band = (tdir[0] and dr == tdir[0]) or (tdir[1] and df == tdir[1])
                c[(r, g + 4, f)] = "orange_concrete" if band else ("white_concrete" if (dr, df) == (0, 0) else "smooth_quartz")
                if on_p:
                    c[(r, g + 4, f)] = "black_concrete"
                c[(r, g + 5, f)] = "smooth_quartz_slab[type=bottom]"
        # three extinguishers in the back corner, away from the track
        br, bf = cr - tdir[0] - (pdir[0] or 0) * 0, cf - tdir[1]
        c[(br, g + 1, bf)] = "red_candle[candles=3,lit=false]"
        log.append(f"{label}: centre r{cr} f{cf} ground y{g} -> world X{-648 - cf} Z{426 - cr}; track {tdir} panel {pdir}")
    print("\n".join(log))
    return c


# --- 3. podium: a balcony from the pit building roof over the pit lane, at the line --
def podium():
    c = {}
    R0, R1 = -1, 11            # deck r; the start/finish line is r 4..5
    DY = Y + 8                 # deck y76, level with the pit building roof
    # sketch left on the roof: clear it
    for r in range(2, 9):
        for f in range(30, 35):
            c[(r, Y + 10, f)] = "air"
    # deck f23..27 over the inner lane and part of the fast lane (7 clear above the lane)
    for r in range(R0, R1 + 1):
        for f in range(23, 28):
            edge = f == 23 or r in (R0, R1)
            c[(r, DY, f)] = "smooth_quartz" if edge else "white_concrete"
        # brackets under the deck's front, upside-down stairs against the stand roofs
    for r in (R0, 5, R1):
        c[(r, DY - 1, 24)] = "smooth_quartz_stairs[facing=west,half=top]"
    # glass rail at the front and sides; green carpet on the floor
    for r in range(R0, R1 + 1):
        st = "north=true,south=true"
        if r == R0:
            st = "north=true,west=true"
        if r == R1:
            st = "south=true,west=true"
        c[(r, DY + 1, 23)] = f"white_stained_glass_pane[{st}]"
    for f in range(24, 28):
        for r in (R0, R1):
            c[(r, DY + 1, f)] = "white_stained_glass_pane[east=true,west=true]"
    for r in range(R0 + 1, R1):
        for f in range(24, 28):
            c[(r, DY + 1, f)] = "green_carpet"
    # three steps f26..27: second on the winner's right (south, -r), third on the left
    steps = {(1, 3): 2, (4, 6): 3, (7, 9): 1}
    for (a, b), h in steps.items():
        for r in range(a, b + 1):
            for f in (26, 27):
                for y in range(DY + 1, DY + 1 + h):
                    c[(r, y, f)] = "green_wool"
                c[(r, DY + 1 + h, f)] = "air"
    # a bottle on each step, at the back corner
    for r, h in ((1, 2), (6, 3), (9, 1)):
        c[(r, DY + 1 + h, 27)] = "green_candle[candles=1,lit=false]"
    # table of four cups at the north end: two tall (bells), two short (candles)
    for r in (10,):
        for f in (26, 27):
            c[(r, DY + 1, f)] = "smooth_quartz_slab[type=top]"
    c[(10, DY + 2, 27)] = "bell[attachment=floor,facing=east]"
    c[(10, DY + 2, 26)] = "yellow_candle[candles=2,lit=false]"
    # backdrop on the building's front line f28, air behind it (f29)
    BT = DY + 8                # backdrop top y84
    for r in range(0, 11):
        for y in range(DY + 1, BT + 1):
            frame = r in (0, 10) or y in (DY + 1, BT)
            c[(r, y, 28)] = "smooth_quartz" if frame else "black_concrete"
            c[(r, y, 29)] = "air"
    # three flags flat on it, left to right as seen from the track (south to north)
    def flag(r0, y0, rows):     # rows top to bottom, each 3 cells south->north
        for j, row in enumerate(rows):
            for i, b in enumerate(row):
                c[(r0 + i, y0 + len(rows) - 1 - j, 28)] = b + "_concrete"
    it = ["green", "white", "red"]
    flag(1, DY + 4, [it, it, it])                                   # second: Italy
    flag(4, DY + 5, [["red"] * 3, ["white"] * 3, ["blue"] * 3])    # winner: Netherlands
    flag(7, DY + 3, [["red"] * 3, ["yellow"] * 3, ["red"] * 3])    # third: Spain
    # canopy: a thin white roof with a curved front edge
    front = {**{r: 25 for r in (R0, 0, 10, R1)}, **{r: 24 for r in (1, 2, 8, 9)},
             **{r: 23 for r in range(3, 8)}}
    for r in range(R0, R1 + 1):
        for f in range(front[r], 29):
            c[(r, BT + 1, f)] = "smooth_quartz_slab[type=bottom]"
    for r in (R0, R1):
        for y in range(DY + 1, BT + 1):
            c[(r, y, 28)] = "smooth_quartz"
    return c


if __name__ == "__main__":
    what = sys.argv[1]
    if what == "pitwall":
        write(pitwall(), "x2_pitwall", "Rwanda: pit wall stands and grid panels")
    elif what == "marshals":
        write(marshals(), "x1_marshals", "Rwanda: marshal posts and light panels")
    elif what == "podium":
        write(podium(), "x3_podium", "Rwanda: podium")
