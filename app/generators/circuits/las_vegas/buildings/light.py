"""Las Vegas buildings: the light (keralis-las_vegas), after mead's LIGHTING.md.

Every source is a real block. Colour is stained glass over a light block (the
façade cell is the glass, the cell behind it the source), so a field reads as
one glowing colour. Change the light here and re-put the tiles: every other
module asks this one.

  Sphere     the whole skin lit: glass bands over sea lantern, top to bottom
             blue, cyan, light blue, a magenta ring at the equator 4 m deep;
             the bottom 6 m dark.
  Podiums    on the faces to the Strip and the boulevards: colour fields 8-30 m
             wide in the casino's own colours, edge-lit; marquee pylons 6 x 25 m.
  Towers     about 1 window in 3 lit, in clusters and whole-floor bands, ochre
             2 : pearlescent 1; a 6 m crown band in the hotel's colour (y 310-315
             on the cut towers).
  Eiffel     lattice lines, a gold light every 3 m up each leg edge, gold arches,
             a sea lantern under white glass at the top.
  Pits       roof edge and canopy one white line; every bay of the glass front lit.
  Back       car parks: one lantern every 10 m on the outer deck edge; the low
             city dark (a few warm windows).
"""
import random

WARM = "ochre_froglight"
COOL = "pearlescent_froglight"
WHITE = "sea_lantern"
GOLD = "shroomlight"

# A casino's colour field: (glass, source) pairs, used in turn along its fronts.
SETS = {
    "gold": [("yellow_stained_glass", WARM), ("white_stained_glass", "glowstone"), ("orange_stained_glass", GOLD)],
    "warm": [("white_stained_glass", "glowstone"), ("white_stained_glass", WHITE)],
    "caesars": [("yellow_stained_glass", WARM), ("orange_stained_glass", GOLD)],
    "red": [("red_stained_glass", WHITE), ("yellow_stained_glass", WARM)],
    "paris": [("yellow_stained_glass", WARM), ("pink_stained_glass", WHITE)],
    "led": [("magenta_stained_glass", WHITE), ("cyan_stained_glass", WHITE)],
    "cyan": [("cyan_stained_glass", WHITE), ("magenta_stained_glass", WHITE)],
    "pink": [("magenta_stained_glass", WHITE), ("pink_stained_glass", WHITE), ("orange_stained_glass", GOLD)],
    "multi": [("magenta_stained_glass", WHITE), ("cyan_stained_glass", WHITE), ("yellow_stained_glass", WARM)],
    "amber": [("orange_stained_glass", GOLD), ("red_stained_glass", WHITE)],
    "blue": [("blue_stained_glass", WHITE), ("cyan_stained_glass", WHITE)],
    "white": [("white_stained_glass", WHITE), ("light_blue_stained_glass", WHITE)],
    "magenta": [("magenta_stained_glass", WHITE), ("purple_stained_glass", WHITE)],
}
DEFAULT_SETS = ["magenta", "cyan", "amber"]  # the sign family, for podiums the map does not name


def neon_set(name, seed):
    if name in SETS:
        return SETS[name]
    return SETS[DEFAULT_SETS[seed % len(DEFAULT_SETS)]]


def crown(name, seed):
    """The tower crown band's (glass, source)."""
    return neon_set(name, seed)[0]


# -- windows ------------------------------------------------------------------------------

LIT_FRACTION = 1 / 3


def _h(*v):
    n = 0
    for a in v:
        n = (n * 1000003 + int(a) * 7919 + 17) & 0xFFFFFFFF
    n ^= n >> 13
    n = (n * 0x5BD1E995) & 0xFFFFFFFF
    n ^= n >> 15
    return n / 0xFFFFFFFF


def window_light(bid, floor, bay, side):
    """Clusters and whole-floor bands, about one in three: the source behind a lit
    window, or None."""
    if _h(bid, floor, 99) < 0.10:  # a whole floor lit
        pass
    elif _h(bid, floor // 2, bay // 3, side) >= 0.30:  # a cluster of rooms
        return None
    return WARM if _h(bid, floor, bay, side, 5) < 2 / 3 else COOL


def low_window_light(bid, floor, bay):
    """The low city behind the show: a few warm rooms, one in eight."""
    return "glowstone" if _h(bid, floor, bay, 3) < 1 / 8 else None


# -- the Sphere -----------------------------------------------------------------------------

def sphere_glass(h_rel, frac):
    """h_rel: block height above the sphere's centre; frac: 0 at the top of the dark foot,
    1 at the crown. Three equal bands of the lit height and a magenta ring at the equator."""
    if abs(h_rel) <= 2:  # 4 m deep ring at the equator
        return "magenta_stained_glass"
    if frac > 2 / 3:
        return "blue_stained_glass"
    if frac > 1 / 3:
        return "cyan_stained_glass"
    return "light_blue_stained_glass"


SPHERE_SOURCE = WHITE
SPHERE_DARK_BASE = 6  # metres of black at the foot
SPHERE_DARK = "black_concrete"

# -- car parks, Eiffel, pits ----------------------------------------------------------------

PARK_LANTERN = "lantern"
PARK_SPACING = 10
EIFFEL_LINE = "iron_bars"
EIFFEL_EDGE = "polished_blackstone_wall"
EIFFEL_GOLD = (WARM, GOLD)
EIFFEL_TOP = ("white_stained_glass", WHITE)
PITS_LINE = WHITE
PITS_ROOM = WHITE


def rng(seed):
    return random.Random(seed)
