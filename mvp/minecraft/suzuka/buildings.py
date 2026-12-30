"""The other buildings of Suzuka: the amusement park, the gates, the hotel, the kart circuit, the houses and factories. Saves `buildings`.

Every mapped outline (surroundings.geojson, own 4) goes through one of a few rules (hut, office, factory, shop, hotel, canopy);
SPEC says which and what name it carries where the map, a photograph or the aerial picture tells. Run roads.py first."""
import sys
from shapely.geometry import Point, box
from masonry import *

HTS = heights()
NOT_MINE = {184423960, 184423962, 184430909, 184430911, 184423963, 184430907, 184429429, 469650857}     # the paddock: keralis
GLASS, DARK = "light_blue_stained_glass", "gray_stained_glass"
WALLS = dict(house=["smooth_quartz", "white_terracotta", "birch_planks", "calcite", "light_gray_terracotta"], office=["calcite", "smooth_quartz", "light_gray_concrete", "polished_diorite"],
             factory=["light_gray_concrete", "calcite", "polished_diorite", "smooth_sandstone"], shop=["smooth_sandstone", "white_terracotta", "calcite", "yellow_terracotta", "light_blue_terracotta", "pink_terracotta"])


NOSIGN = []


def name_on(h, name, size, y, bg, fg, k=None):
    """Latin letters on the wall at y; Japanese needs twice the height and stands on the roof's front edge, as shop boards there do."""
    if any(ord(c) > 0x2000 for c in name): return h.sign(name, 12, int(h.top.max() if h.M.sum() < 1 else h.board), k, bg=bg, fg=fg, on_roof=True)
    n = h.sign(name, size, y, k, bg=bg, fg=fg)
    if not n and " " in name:                                       # two lines, the board standing up over the eaves
        w = name.split(); cut = min(range(1, len(w)), key=lambda i: max(len(" ".join(w[:i])), len(" ".join(w[i:])))); a, b = " ".join(w[:cut]), " ".join(w[cut:]); kk = h.fk if k is None else k; need = max(lettering(t, 5).shape[1] for t in (a, b))
        if need > h.cap(kk): kk = max(range(len(h.len)), key=h.cap)
        if need <= h.cap(kk):
            c = h.len[kk] / 2; m = h.ring & (h.k == kk) & (np.abs(h.along(kk, c)) <= need / 2 + 1) & (h.dist < 1.6)
            for r in range(-1, 12): h.at(m, y + r, bg)
            h.sign(b, 5, y, kk, c, fg=fg, margin=0); n = h.sign(a, 5, y + 6, kk, c, fg=fg, margin=0)
    if not n: NOSIGN.append(name)
    return n


def goods(h, every=7, stuff=("bookshelf", "barrel", "red_wool", "light_blue_wool", "yellow_wool", "chiseled_bookshelf"), high=2, deep=4):
    """Rows of shelves or stock with ways between them, kept off the walls."""
    r = nd.binary_erosion(h.M, ALL8, deep); u, v = np.floor(h.U).astype(int), np.floor(h.V).astype(int)
    m = r & (v % every < 2) & (u % 16 < 12)
    pick = np.array(stuff)[((u // 4) * 7 + (v // every) * 3) % len(stuff)].astype("<U24")
    for y in range(1, high + 1): h.at(m, h.F + y, pick)
    x = r & (v % every < 2) & (u % 16 == 13)
    return m


def hut(h, name=None, wall=None, roof=None, form=None):
    h.thick = False; h.shell = h.wall                             # a single skin
    r = h.r; F, R = h.F, h.F + max(6, min(h.H, 9)); wall = wall or r.choice(["calcite", "smooth_quartz", "light_gray_concrete"]); roof = roof or "light_gray_concrete"
    h.base(wall, "smooth_stone", "polished_andesite"); h.up(h.wall, F + 1, R - 1, wall); h.at(h.wall, F + 1, "polished_andesite")
    if h.M.sum() > 45: h.bays(F + 3, F + 4, 2 + int(r.integers(2)), 3, DARK, edge=2, minlen=6)
    h.opening(h.fk, h.fs, 2, 4, "gray_concrete", canopy=None)
    if form == "gable": h.roof("gable", R, roof, .35, 1, wall)
    elif form == "mono": h.roof("mono", R, roof, .15, 1, wall)
    else: h.flat(R, roof, over=1); rim = h._joined(nd.binary_dilation(h.M, ALL8) & ~h.no); h.at(rim & ~nd.binary_erosion(rim, ALL8), R, "smooth_stone"); 
    if h.M.sum() > 60: h.lights(R - 1, 5)


def house(h, name=None, wall=None, roof=None, form=None):
    r = h.r; F = h.F; st = 2 if h.H >= 11 or (h.M.sum() < 520 and h.M.sum() > 170 and r.random() < .7) else 1; R = F + 7 * st + 1
    wall = wall or r.choice(WALLS["house"]); lower = r.choice([wall, "light_gray_terracotta", "mud_bricks", "spruce_planks"]); roof = roof or r.choice(["deepslate_tiles", "deepslate_tiles", "mud_bricks", "dark_prismarine"])
    h.base(wall, "stone_bricks", "oak_planks"); h.up(h.shell, F + 1, R, wall); h.up(h.wall, F + 1, F + 2 if lower == wall else F + 4, "stone_bricks" if lower == wall else lower)
    for q in range(st): h.bays(F + 7 * q + 3, F + 7 * q + 5, 4, int(r.integers(4, 7)), GLASS, "smooth_quartz_slab[type=bottom]", None, 4)
    if st > 1:
        h.floors([F + 7], "oak_planks"); band = h.ring & (FOOT[h.sl] == 0); h.at(band & ~h._door_zone(4), F + 7, SLAB.get(roof, "deepslate_tile_slab") + "[type=bottom]")
    h.opening(h.fk, h.fs, 2, 4, "dark_oak_planks", canopy=SLAB.get(roof, "deepslate_tile_slab") + "[type=bottom]")
    h.lights(R - 1); h.at(h.M & ~h.shell, R, "oak_planks"); h.roof(form or ("gable" if h.M.sum() / (4 * h.hu * h.hv) > .8 else "hip"), R + 1, roof, .5, 2, wall, None, roof)


def office(h, name=None, wall=None, roof=None, bandy=True, sign_h=7, glass=GLASS, floor=None, trim="smooth_stone", signbg="calcite", ink="black_concrete", storey=8, plants=None, wide=False):
    r = h.r; F = h.F; st = max(1, int(round(h.H / storey))); R = F + max(h.H, storey, 8 + (sign_h if name and st == 1 else 0)); storey = (R - F) // st
    wall = wall or r.choice(WALLS["office"]); roof = roof or "light_gray_concrete"
    h.base(wall, "smooth_stone", floor or "polished_andesite"); h.up(h.shell, F + 1, R - 1, wall); h.up(h.wall, F + 1, F + 1, trim)
    w, g = (int(r.integers(5, 9)), int(r.integers(1, 3))) if bandy else (3, 3)
    for q in range(st):
        y = F + storey * q; top = min(y + 6, R - 2)
        if name and st == 1: top = min(top, R - sign_h - 2)
        h.bays(y + (2 if wide and q == 0 else 3), top, w, g, glass, trim + "_slab[type=bottom]" if trim in ("smooth_stone",) else None)
        if q: h.at(h.wall, y, trim)
    if st > 1: h.floors([F + storey * q for q in range(1, st)], "smooth_stone")
    h.opening(h.fk, h.fs, 5 if h.M.sum() > 300 else 3, 5, "gray_concrete", canopy="smooth_stone")
    h.lights(R - 1); h.flat(R, roof, wall, TRIM_OF.get(wall, "smooth_stone_slab") + "[type=bottom]", 1 if R - F < 14 else 2)
    if h.M.sum() > 200: h.plant(R, plants, stair=st > 1)
    h.board = R + 1
    if name: name_on(h, name, 7 if sign_h < 14 else 14, R - (8 if sign_h < 14 else 15), signbg, ink)
    if h.M.sum() > 260: desks(h)


def desks(h):
    r = nd.binary_erosion(h.M, ALL8, 4); u, v = np.floor(h.U).astype(int), np.floor(h.V).astype(int)
    h.at(r & (v % 8 < 2) & (u % 10 < 7), h.F + 1, "birch_planks"); h.at(r & (v % 8 == 0) & (u % 10 == 3), h.F + 2, "black_concrete")


def factory(h, name=None, wall=None, roof=None, form=None, stripe=None, shutters=None, sign_h=9, ink="blue_concrete"):
    r = h.r; F = h.F; A_ = h.M.sum(); wall = wall or r.choice(WALLS["factory"]); roof = roof or "light_gray_concrete"; R = F + max(h.H, 12)
    stripe = stripe or r.choice(["light_blue_terracotta", "polished_andesite", "green_terracotta", "cyan_concrete", "smooth_stone"])
    h.base(wall, "gray_concrete", "smooth_stone"); h.up(h.shell, F + 1, R - 1, wall); h.up(h.wall, F + 1, F + 2, "gray_concrete")
    h.at(h.wall, R - 2, stripe); h.at(h.wall, R - 3, stripe)
    h.bays(R - 7, R - 5, 6, 4, DARK, None, None, 5)
    if R - F > 17: h.bays(F + 4, F + 6, 6, 8, DARK, None, None, 6, minlen=30)
    form = form or ("flat" if A_ > 9000 or h.share < .7 else r.choice(["gable", "gable", "flat"]))
    if form == "flat":
        h.flat(R, roof, wall, "smooth_stone_slab[type=bottom]", 1); s = SLAB.get(roof)
        if s and A_ > 1200: h.at(nd.binary_erosion(h.M, ALL8, 3) & (np.floor(h.U).astype(int) % 14 == 0), R + 1, s + "[type=bottom]")
        h.plant(R)
        if A_ > 3000:                                              # rooflights in even rows
            q = nd.binary_erosion(h.M, ALL8, 6) & (np.floor(h.V).astype(int) % 26 < 3) & (np.floor(h.U).astype(int) % 14 > 3) & (np.floor(h.U).astype(int) % 14 < 11); h.at(q, R, "white_stained_glass")
    elif form == "saw": h.roof("saw", R, roof, 1, 0, wall)
    else:
        h.roof("vault" if form == "vault" else "gable", R, roof, 9 if form == "vault" else min(.22, 11 / h.hv), 1, wall, None, "smooth_stone" if form != "vault" else None)
        q = np.floor(h.U).astype(int); vent = h.M & (np.abs(h.V) <= 1.5) & (q % 16 < 6) & (np.abs(h.U) < h.hu - 5); form == "vault" or h.up(vent, h.top + 1, h.top + 2, "smooth_stone")
    h.pilasters(F, R - 4, 14, wall)
    n = 0; hi = 8 if R - F > 14 else 6
    for k in np.argsort(-h.len)[:3]:
        if h.len[k] < 22 or (shutters is not None and k not in shutters): continue
        for s in np.arange(13, h.len[k] - 11, 26 if A_ > 4000 else 20):
            if k == h.fk and abs(s - h.fs) < 9: continue
            p = h.pt(k, s, 5)[0]; a, b = int(p[1]) - Z0, int(p[0]) - X0
            if not (4 < a < D - 4 and 4 < b < W - 4) or np.abs(G[a - 2:a + 3, b - 2:b + 3] - F).max() > 1 or FOOT[a, b] or NOBUILD[a, b]: continue
            h.shutter(k, s, 8, hi, r.choice(["light_gray_concrete", "light_blue_terracotta", "smooth_stone"]) if n == 0 else shut, n % 4 == 1); shut = "light_gray_concrete"; n += 1
            if n > 12: break
    h.opening(h.fk, h.fs, 3, 5, "gray_concrete", canopy="smooth_stone")
    if A_ < 30000: goods(h, 12, ("barrel", "light_blue_terracotta", "smooth_stone", "barrel", "yellow_terracotta", "crafting_table"), 3 if R - F > 11 else 2, 7)
    h.lights(R - 1, 15)
    h.board = R + 1
    if name: name_on(h, name, 7, R - 8, "calcite", ink, h.fk if h.len[h.fk] > 40 else int(np.argmax(h.len)))


def shop(h, name=None, wall=None, roof=None, form="flat", awning=("red_wool", "white_wool"), signbg="blue_concrete", ink="yellow_concrete", sign_h=7, open_front=False, pitch=.5, inside=True, trim="smooth_quartz"):
    """The park's shops, food stands and ride stations: a glazed front under a striped awning, a painted name board, a coloured roof."""
    r = h.r; F = h.F; two = name and " " in name and ord(name[0]) < 0x2000 and max(h.cap(k) for k in range(len(h.len))) < lettering(name, 5).shape[1] + 1; R = F + max(h.H if form == "flat" else h.H - 3, 9 + ((13 if two else sign_h + 1) if name else 0)); wall = wall or r.choice(WALLS["shop"]); roof = roof or "light_gray_concrete"
    h.base(wall, "bricks" if r.random() < .5 else "smooth_stone", "polished_andesite" if r.random() < .5 else "birch_planks"); h.up(h.shell, F + 1, R - 1, wall); h.up(h.wall, F + 1, F + 2, r.choice(["bricks", "stone_bricks", trim]))
    front = lambda k: (k == h.fk) | (h.len[k] > .75 * h.len.max())
    h.bays(F + 2, F + 6, 6, 2, GLASS, None, "dark_oak_planks" if r.random() < .5 else None, 3, front); h.bays(F + 4, F + 6, 3, 5, GLASS, None, None, 4, lambda k: ~front(k))
    if R - F > 17 or (not name and R - F > 11): h.bays(R - 6, R - 4, 3, 5, GLASS, "smooth_quartz_slab[type=bottom]", None, 4)
    if awning:
        z = h.ring | nd.binary_dilation(h.ring | h.M, CARD) & ~h.M & ~h.no; z &= front(h.k) & (h.dist < 2.8) & (FOOT[h.sl] == 0); z = h._joined(z)
        h.at(z, F + 7, np.where((np.floor(h.s).astype(int) // 2) % 2 == 0, awning[0], awning[1]).astype("<U24"))
    if form == "flat": h.flat(R, roof, wall if r.random() < .5 else trim, "smooth_quartz_slab[type=bottom]", 1); h.plant(R, min(3, h.M.sum() // 500))
    else: h.roof(form, R, roof, pitch, 1, wall, None, roof if form == "gable" else None, cap=26)
    h.opening(h.fk, h.fs, 5 if h.len[h.fk] > 12 else 3, 5, trim)
    h.lights(R - 1)
    if inside and h.M.sum() > 180: goods(h)
    h.board = R + (1 if form == 'flat' else 0)
    if name: name_on(h, name, 7, F + 9, signbg, ink)


def canopy(h, name=None, roof="smooth_quartz", form="flat", post="smooth_quartz", step=10, floor=None, fascia=None, high=None, pitch=6, ink="black_concrete", thick=1):
    """A roof on posts: the ground runs on under it."""
    gr = np.maximum(h.gr, 0); M = h.M; R = int(gr[M].max()) + max(high or h.H, 9)
    n = np.maximum(np.floor(h.len[h.k] / step), 1); p = h.len[h.k] / n; q = h.s % p; near = np.minimum(q, p - q)
    lines = h.inner if h.thick else h.wall
    m = lines & (near < .8) & ~TAKEN[h.sl]; lab, k = nd.label(m, ALL8)
    posts = np.zeros_like(M)
    for i in range(1, k + 1):
        a, b = np.nonzero(lab == i); posts[a[0], b[0]] = True
    if floor: h.at(M, gr, floor)
    if form == "flat":
        h.up(M, R, R + thick - 1, roof); top = np.full(M.shape, R); rim = M & ~nd.binary_erosion(M, ALL8); h.up(rim, R, R + (2 if fascia else 1), fascia or roof); under = R
    else:
        top = h.roof(form, R, roof, pitch, 0); under = R
    h.up(posts, gr + 1, top - 1, post); h.up(posts, gr + 1, gr + 1, "smooth_stone")
    h.at(nd.binary_erosion(M, ALL8, 3) & (h.xx % 12 == 0) & (h.zz % 12 == 0), top - (2 if form != "flat" else 1), "sea_lantern")
    if name: h.sign(name, 5, R - 1, k=int(np.argmax(h.len)) if h.fk is None else h.fk, bg=fascia or "calcite", fg=ink)
    return R


def hotel(h, name=None, wall="smooth_sandstone", roof="dark_prismarine", storeys=None, lobby=True):
    r = h.r; F = h.F; st = storeys or max(2, int(round((h.H - 4) / 7))); R = F + 9 + 7 * (st - 1) + 1
    h.base(wall, "stone_bricks", "polished_diorite"); h.up(h.shell, F + 1, R, wall); h.up(h.wall, F + 1, F + 3, "polished_granite")
    h.bays(F + 2, F + 7, 6, 2, GLASS, None, "smooth_quartz")
    for q in range(1, st):
        y = F + 9 + 7 * (q - 1); h.at(h.wall, y, "smooth_quartz"); m = h.bays(y + 2, y + 5, 5, 3, GLASS, "smooth_quartz_slab[type=bottom]", None)
        z = h.ring & nd.binary_dilation(m, CARD) & (FOOT[h.sl] == 0); h.at(z, y + 1, "smooth_quartz"); h.at(z, y + 2, "iron_bars")                              # shallow balconies
    h.floors([F + 9 + 7 * q for q in range(st - 1)], "smooth_quartz"); h.at(h.M & ~h.shell, R, "smooth_quartz"); h.lights(R - 1)
    h.opening(h.fk, h.fs, 8, 6, "polished_granite", canopy="smooth_quartz"); h.roof("hip", R + 1, roof, .5, 2, None, None, None, cap=24)
    desks(h)
    for k in np.flatnonzero(h.len > .9 * h.len.max()):
        if name: h.sign(name, 7, R - 8, k=int(k), fg="gray_concrete", bg="smooth_quartz")


# ---- what each named or well seen building is; the rest follow by size
def P(style, name=None, **k): return style, name, k


SPEC = {
    466813342: P(office, "RACING THEATER", wall="light_gray_concrete", sign_h=9, signbg="black_concrete", ink="smooth_quartz", storey=16),
    466560667: P(office, "INFORMATION & TICKETS", wall="light_gray_concrete", signbg="red_concrete", ink="smooth_quartz", H=16, sign_h=6, storey=16),
    466560666: P(office, "GATE", H=9, sign_h=7), 466813346: P(shop, "GP SQUARE FOOD", H=9, wall="light_gray_concrete", signbg="gray_concrete", ink="smooth_quartz", awning=None, sign_h=6), 466813347: P(canopy, None, roof="light_gray_concrete", post="gray_concrete", H=9), 466813348: P(canopy, None, roof="red_terracotta", post="red_terracotta", H=9),
    466889596: P(canopy, None, roof="light_gray_concrete", H=9), 466889598: P(hut,), 183393706: P(office, None, H=9), 183394064: P(hut, None, wall="calcite"), 183393099: P(hut,), 466684634: P(shop, None, H=8, sign_h=9, wall="light_blue_terracotta"),
    467069657: P(office, "カート", H=13, sign_h=9, wall="calcite", signbg="blue_concrete", ink="smooth_quartz", storey=13), 184103629: P(hut, None, wall="light_gray_concrete", roof="light_blue_terracotta", form="mono", H=9),
    466925741: P(office, "STEC", H=16, sign_h=7, wall="calcite", storey=8, signbg="calcite", ink="blue_concrete"), 184120097: P(canopy, None, roof="light_gray_concrete", form="flat", H=11, post="smooth_stone"),
    466435888: P(shop, "GATE SHOP", wall="polished_diorite", awning=None, signbg="gray_concrete", ink="smooth_quartz", H=11), 1339015274: P(office, "TICKETS", H=11, sign_h=9, wall="polished_diorite", signbg="gray_concrete", ink="smooth_quartz", storey=11), 466596479: P(office, None, H=8),
    465846728: P(canopy, None, form="vault", pitch=9, H=10, step=12), 465846729: P(canopy, None, form="vault", pitch=9, H=10, step=12), 466012472: P(canopy, None, form="vault", pitch=8, H=10, step=12), 466005793: P(canopy, None, form="vault", pitch=6, H=9), 465655931: P(canopy, None, form="vault", pitch=7, H=12),
    466981877: P(canopy, None, form="vault", pitch=5, H=10, roof="polished_diorite"), 466981878: P(canopy, None, form="vault", pitch=5, H=10, roof="polished_diorite"), 466981879: P(canopy, None, form="vault", pitch=4, H=10), 466005788: P(canopy, None, form="gable", pitch=.4, H=9, post="yellow_terracotta"),
    308666547: P(shop, "クリスタル", form="gable", pitch=.25, roof="terracotta", wall="light_blue_terracotta", sign_h=9, awning=None, signbg="blue_concrete"), 308666548: P(shop, "RACING ZONE", wall="gray_concrete", signbg="red_concrete", ink="smooth_quartz", awning=None, form="hip", roof="gray_concrete", pitch=.35),
    308666551: P(shop, "パンケーキ", wall="smooth_sandstone", roof="dark_prismarine", form="hip", pitch=.5, sign_h=9, signbg="spruce_planks", ink="smooth_quartz", awning=("green_wool", "white_wool")), 308666559: P(shop, "PUT'S MOBILE PARK", roof="light_gray_concrete", signbg="light_blue_concrete", ink="smooth_quartz", wall="calcite", awning=("light_blue_wool", "white_wool")),
    308666565: P(shop, "CIRCUIT PLAZA", form="vault", pitch=6, roof="smooth_quartz", wall="calcite", H=16, signbg="calcite", ink="red_concrete", awning=None), 308666577: P(shop, "CIRCUIT PLAZA", roof="light_gray_concrete", signbg="green_concrete", ink="smooth_quartz", awning=("green_wool", "white_wool")),
    308691935: P(shop, "PUTTI TOWN STORE", roof="polished_diorite", signbg="blue_concrete", form="flat"), 308691936: P(shop, "KOCHIRA'S SHOP", form="hip", roof="smooth_quartz", pitch=.4, wall="white_terracotta", signbg="blue_concrete", awning=("yellow_wool", "yellow_wool")), 308691944: P(shop, "GARAGE R", wall="gray_concrete", roof="gray_concrete", signbg="black_concrete", ink="red_concrete", awning=None),
    308691951: P(shop, None, wall="white_terracotta", roof="cyan_terracotta"), 308691937: P(shop, "FLYING SHIP", form="gable", roof="red_terracotta", pitch=.35, wall="birch_planks", awning=None, signbg="spruce_planks", ink="smooth_quartz"), 308691938: P(shop, None, sign_h=9, wall="yellow_terracotta", awning=("yellow_wool", "black_wool"), signbg="black_concrete"),
    308691942: P(shop, "CREPE", sign_h=6, form="hip", roof="light_gray_terracotta", wall="spruce_planks", signbg="smooth_quartz", ink="red_concrete"), 308691946: P(canopy, None, form="gable", pitch=.3, H=10, post="spruce_log[axis=y]"), 466596481: P(canopy, None, form="gable", pitch=.25, H=10, roof="terracotta", post="spruce_log[axis=y]"), 308691949: P(shop, "GOURMET", sign_h=9, wall="spruce_planks", signbg="red_concrete", ink="smooth_quartz", H=8),
    466312156: P(shop, None, sign_h=9, form="gable", roof="green_terracotta", wall="red_terracotta", signbg="red_concrete", ink="yellow_concrete", pitch=.4), 308691933: P(shop, "ROCKY COASTER", form="gable", roof="spruce_planks", wall="spruce_planks", pitch=.4, signbg="mud_bricks", ink="smooth_quartz", awning=None), 466005784: P(shop, "キッチン", sign_h=9, form="hip", roof="gray_concrete", wall="smooth_sandstone", signbg="green_concrete", ink="smooth_quartz", pitch=.4),
    466012477: P(canopy, None, form="gable", pitch=.3, H=10, post="lime_terracotta"), 466026840: P(canopy, None, form="hip", pitch=.5, H=9, roof="smooth_sandstone", post="pink_terracotta"), 465655906: P(canopy, None, form="flat", roof="polished_diorite", H=9, post="red_concrete"), 465655909: P(shop, "PUTTI GP", sign_h=6, H=9, awning=None, signbg="red_concrete", ink="smooth_quartz"),
    466005785: P(canopy, "HOTEL GATE", roof="light_gray_concrete", H=12, fascia="light_gray_concrete", ink="gray_concrete"), 308666580: P(shop, None, form="hip", roof="light_blue_terracotta", wall="smooth_quartz"), 308666576: P(canopy, None, roof="light_gray_terracotta", form="hip", pitch=.25, H=10, post="spruce_log[axis=y]"), 308666546: P(shop, None, roof="green_terracotta", form="hip"),
    308691939: P(canopy, None, roof="cyan_concrete", form="gable", pitch=.3, H=9, post="spruce_log[axis=y]"), 308691948: P(shop, None, roof="terracotta", form="hip", H=9), 466435887: None, 466005760: None, 466560669: P(canopy, "SUZUKA CIRCUIT", roof="light_gray_concrete", H=13, post="light_gray_concrete", fascia="calcite", thick=1), 917970229: None, 902160271: P(canopy, None, roof="light_gray_concrete", fascia="yellow_concrete", post="red_concrete", H=11),
    465595141: P(hotel, "HOTEL", roof="dark_prismarine", H=34), 465595139: P(hotel, "WEST", roof="cyan_concrete", H=18), 465595144: P(factory, "CIRCUIT BOWL", wall="calcite", roof="smooth_quartz", form="flat", stripe="red_terracotta", ink="red_concrete", H=21), 465595143: P(office, "KUR GARDEN", wall="smooth_sandstone", roof="terracotta", H=13, sign_h=9, storey=13, signbg="smooth_quartz", ink="blue_concrete"),
    465595154: P(house, None, wall="smooth_quartz", roof="polished_andesite", form="gable", H=14), 12484064: P(office, "S-PLAZA", wall="smooth_quartz", roof="smooth_quartz", H=21, sign_h=9, storey=10, wide=True, signbg="smooth_quartz", ink="red_concrete"), 1344669283: P(office, None, wall="calcite", roof="light_gray_concrete", H=12),
    184423961: P(office, "DUNLOP", H=14, sign_h=7, wall="calcite", signbg="yellow_concrete", ink="black_concrete"), 466891877: P(office, "Shell", H=9, sign_h=6, signbg="yellow_concrete", ink="red_concrete", wall="calcite"),
    443498255: P(factory, "ホンダロジスティクス", wall="calcite", roof="smooth_quartz", form="flat", stripe="red_terracotta", ink="red_concrete", sign_h=11, H=18), 443498256: P(factory, None, wall="light_gray_concrete", roof="light_gray_wool", form="flat"), 443498260: P(factory, "日本梱包運輸倉庫", roof="light_gray_concrete", form="flat", sign_h=10),
    184529051: P(factory, None, wall="calcite", roof="light_gray_concrete", form="flat"), 184415311: P(factory, None, wall="smooth_quartz", roof="light_gray_concrete", form="flat", stripe="red_terracotta", H=12), 184415314: P(factory, None, wall="calcite", H=12, form="flat"),
    184101983: P(factory, None, form="gable"), 184004010: P(factory, None, roof="waxed_weathered_cut_copper", form="gable"), 184101988: P(factory, None, roof="waxed_weathered_cut_copper", form="gable"), 184004006: P(factory, None, roof="cyan_concrete", form="gable"), 184101984: P(house, None, roof="red_terracotta"), 184101981: P(house, None, roof="cyan_concrete"), 184101982: P(house, None), 184103161: P(house, None),
    184103158: P(factory, None, wall="smooth_quartz", roof="smooth_quartz", form="vault"), 184415313: P(hut, None), 184410556: P(office, None, H=10, wall="smooth_quartz"), 184410555: P(office, None, H=8, wall="smooth_quartz"),
    1371344312: P(factory, None, roof="dark_prismarine", form="gable"), 1371344311: P(factory, None, roof="light_blue_concrete", form="gable"), 1371344310: P(factory, None, form="gable"),
}
RECT = {466813346, 308691939, 466813348, 308666551}
PARK_BOX = box(-560, -960, 330, -395)


def spec_for(i, p, g, a):
    c = g.centroid; t = p.get("tags") or ""
    if i in SPEC: return SPEC[i]
    if "roof" in t: return P(canopy)
    if PARK_BOX.contains(c): return P(hut) if a < 200 else P(shop, None, form=str(rng(i, "f").choice(["flat", "hip", "gable"])))
    if "industrial" in t or "warehouse" in t or a > 1500: return P(factory)
    if a < 210: return P(hut)
    if a < 520: return P(hut, None, form=str(rng(i, "f").choice(["mono", "gable", "flat"]))) if rng(i, "h").random() < .5 else P(office)
    return P(factory) if rng(i, "k").random() < .6 else P(office)


def roof_of(h):
    m = nd.binary_erosion(h.M, ALL8, 2) if h.M.sum() > 150 else h.M; best = None; px = RGB[h.sl]
    for dz in range(-8, 9, 4):                                       # the picture and the map differ by a few metres in places: take the evenest spot
        for dx in range(-8, 9, 4):
            c = px[np.roll(np.roll(m, dz, 0), dx, 1)].astype(float); v = c.std(0).mean() + .8 * np.hypot(dx, dz) + (8 if 2 * c[:, 1].mean() - c[:, 0].mean() - c[:, 2].mean() > 14 else 0)
            if best is None or v < best[0]: best = (v, np.median(c, 0))
    return roof_colour(best[1])


HOUSES = {}
todo = sorted(((osm(p), p, g) for p, g in SUR if p["layer"] == "building"), key=lambda q: -q[2].area)
seen = set()
for i, p, g in todo:
    x, z = cells(g)
    if i in NOT_MINE or i in seen or not len(x): continue
    if i in RECT: g = g.minimum_rotated_rectangle
    seen.add(i); land = at(INSIDE | EXT, x, z).mean()
    if land < .6: LEFT_OUT.append((i, p["name"], "off the plan's land")); continue
    if i in SPEC and SPEC[i] is None: continue
    style, name, kw = spec_for(i, p, g, len(x)); kw = dict(kw); q = [v["height_m"] for v in HTS.get(i, []) if v.get("height_m")]
    H = kw.pop("H", None) or (int(round(2 * q[0])) if q else {"hut": 7, "office": 9, "house": 12, "factory": 14, "shop": 10, "canopy": 10, "hotel": 24}[style.__name__])
    if not q and i not in SPEC: GUESS.append(i)
    h = House(g, i, H)
    if h.M.sum() < 14 or h.share < .55: LEFT_OUT.append((i, p["name"], "on the track's, the stands' or the pits' ground")); continue
    if "roof" not in kw or kw["roof"] is None: kw["roof"] = roof_of(h)
    if style is canopy and i not in SPEC: kw["roof"] = kw["roof"]; name = None
    h.claim(); style(h, name, **kw); HOUSES[i] = h; BUILT.append((i, style.__name__))

import extras                                                    # the gates, the rides, the squares, the stalls
if __name__ == "__main__":
    from collections import Counter
    print("built", len(BUILT), Counter(s for _, s in BUILT)); print("left out", len(LEFT_OUT), Counter(q[2] for q in LEFT_OUT))
    print("names that did not fit:", NOSIGN)
    print("heights guessed by rule:", len(GUESS)); L.save()
    np.save(os.path.join(DATA, "town_doors.npy"), np.array([(d[0], d[1], d[2], d[3]) for d in DOORS]))
    np.save(os.path.join(DATA, "town_ground2.npy"), G.astype("int16"))
