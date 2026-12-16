"""Jeddah at night: the floodlight masts and the light set into the track (rage-jeddah).

- Masts: the map's own `man_made=mast` nodes (about 150, where the real poles stand), kept when
  they are within the track corridor's reach of the lap or the pit lane. A pole stands on a
  2-block `polished_andesite` plinth, an `andesite_wall` shaft to 25 m (a guess from the shadows
  in the photographs), and a head 3 wide of `sea_lantern` turned to the track, an `iron_block`
  back plate, a `smooth_stone_slab` hood and an `end_rod` under the face. A mast mapped on our
  paved corridor is moved out to its edge, one mapped on a building is left to the buildings.
- Light on the surface, so the lap reads evenly lit (Minecraft's light does not fall 25 m from a
  mast head): `sea_lantern` flush in both white edge lines every 3 m and in two lane lines 3 m
  either side of the centre every 3 m (on the grid: a centre line and lines 6.5 m out, clear of
  the boxes); the pit lane's centre every 4 m; a lantern every 4 m along the pit wall's top. Then
  any race column still under light level 11 gets the nearest edge-line block turned to a lantern.
- Everything is in metres through the frame's scale.

`light(ctx)` changes `ctx["surf"]` kinds to LAMP and adds the masts to `ctx["above"]`; it returns
a summary dict. Adapted from the Las Vegas track's lights (mead's LIGHTING.md).
"""
import math

import plan as PL

MAST_H = 22.0        # m (guess: Jeddah's floodlight poles along the walls)
MAST_EVERY = 70.0    # m between masts on one side (guess; not on the map)
EVERY = 3.0          # m between surface lanterns along a line
LANE = 3.0           # m from the centre
GRID_LANES = (0.0, 6.5)
PIT_EVERY = 4.0
LEVEL = 11


def light(ctx):
    sc = ctx["scale"]
    mb = lambda v: v / sc
    L, HW, surf, flat = ctx["L"], ctx["HW"], ctx["surf"], ctx["flat"]
    above, buildings, lapmap, pitmap = ctx["above"], ctx["buildings"], ctx["lapmap"], ctx["pitmap"]
    n = len(L.pts)
    race = ctx["race"]          # set of lap race-surface columns
    out = {"masts": 0, "moved": 0, "skipped": 0, "lamps": 0, "fill": 0}

    def at_s(s):
        return int(round(s / PL.STEP)) % n

    def setlamp(col):
        v = surf.get(col)
        if v and v[1] in (PL.ASPHALT, PL.LINE, PL.RACING, PL.DITHER):
            surf[col] = (v[0], PL.LAMP)
            out["lamps"] += 1
            return True
        return False

    g0, g1 = ctx["grid_span"]
    s = 0.0
    while s < L.length:
        i = at_s(s)
        x, z = L.pts[i]
        lx, lz = L.left(i)
        offs = [o for g in GRID_LANES for o in ((g, -g) if g else (0.0,))] if g0 <= s <= g1 else [LANE, -LANE]
        offs += [HW[i] - 0.5, -(HW[i] - 0.5)]
        for o in offs:
            setlamp((math.floor(x + lx * mb(o)), math.floor(z + lz * mb(o))))
        s += EVERY
    P = ctx["P"]
    s = 0.0
    while s < P.length:
        j = min(len(P.pts) - 1, int(round(s / PL.STEP)))
        x, z = P.pts[j]
        col = (math.floor(x), math.floor(z))
        if col not in race:
            setlamp(col)
        s += PIT_EVERY
    for (x, z) in ctx["pitwall"]:
        if (x + z) % max(1, round(mb(PIT_EVERY))) == 0:
            y = surf[(x, z)][0]
            above[(x, y + 2, z)] = "sea_lantern"

    # fill: race columns still under LEVEL get the nearest edge-line block lit
    for _ in range(8):
        best = levels(surf)
        low = [c for c in race if best.get(c, 0) < LEVEL]
        if not low:
            break
        added = 0
        for c in low:
            if best.get(c, 0) >= LEVEL:
                continue
            cand = None
            for r in range(0, 5):
                for a in range(-r, r + 1):
                    for b in {r - abs(a), -(r - abs(a))}:
                        nb = (c[0] + a, c[1] + b)
                        v = surf.get(nb)
                        if nb in race and v and v[1] in (PL.LINE, PL.ASPHALT, PL.DITHER, PL.RACING):
                            if v[1] == PL.LINE or r >= 3:
                                cand = nb
                                break
                    if cand:
                        break
                if cand:
                    break
            if cand and setlamp(cand):
                for a in range(-4, 5):
                    for b in range(-4, 5):
                        d = abs(a) + abs(b)
                        if d <= 4:
                            k = (cand[0] + a, cand[1] + b)
                            best[k] = max(best.get(k, 0), 14 - d)
                added += 1
                out["fill"] += 1
        if not added:
            break
    best = levels(surf)
    out["race"] = len(race)
    out["dark"] = sum(1 for c in race if best.get(c, 0) < LEVEL)

    # the masts
    H = max(6, round(mb(MAST_H)))
    taken = set()
    for (mx, mz) in ctx["masts"]:
        col = (math.floor(mx), math.floor(mz))
        near = lapmap.get(col)
        pit = pitmap.get(col)
        if not near and not pit:
            out["skipped"] += 1
            continue
        if col in buildings:
            out["skipped"] += 1
            continue
        line, (k, d) = (L, near) if near else (P, pit)
        tx, tz = line.pts[k]
        # out from the lap's (or pit lane's) centre line, until off the paved corridor and fence
        ox, oz = col[0] + 0.5 - tx, col[1] + 0.5 - tz
        ln = math.hypot(ox, oz) or 1
        ox, oz = ox / ln, oz / ln
        moved = 0
        c = col
        step = 0.0
        while (c in flat or c in ctx["fence"] or c in ctx["pads"] or c in pitmap and abs(pitmap[c][1]) < PL.PIT_HALF + 1) and step < 30:
            step += 0.5
            c = (math.floor(mx + ox * step), math.floor(mz + oz * step))
            moved = 1
        if step >= 30 or c in buildings:
            out["skipped"] += 1
            continue
        if surf.get(c, (0, PL.GRASS))[1] not in (PL.GRASS, PL.LAWN) and c in surf:
            out["skipped"] += 1
            continue
        if any((c[0] + a, c[1] + b) in taken for a in range(-3, 4) for b in range(-3, 4)):
            out["skipped"] += 1
            continue
        taken.add(c)
        out["moved"] += moved
        y = surf[c][0] if c in surf else PL.model_top(c)
        # face the track: toward the line, snapped to an axis
        fx, fz = -ox, -oz
        f = (1 if fx > 0 else -1, 0) if abs(fx) >= abs(fz) else (0, 1 if fz > 0 else -1)
        p = (f[1], f[0])
        for k2 in (1, 2):
            above[(c[0], y + k2, c[1])] = "polished_andesite"
        for k2 in range(3, H - 1):
            above[(c[0], y + k2, c[1])] = "andesite_wall"
        face = [(c[0] + f[0] + p[0] * t, c[1] + f[1] + p[1] * t) for t in (-1, 0, 1)]
        back = [(c[0] + p[0] * t, c[1] + p[1] * t) for t in (-1, 0, 1)]
        for (a, b) in face:
            above[(a, y + H - 1, b)] = "sea_lantern"
            above[(a, y + H, b)] = "sea_lantern"
            above[(a, y + H + 1, b)] = "smooth_stone_slab[type=bottom]"
        for (a, b) in back:
            above[(a, y + H - 1, b)] = "iron_block"
            above[(a, y + H, b)] = "iron_block"
            above[(a, y + H + 1, b)] = "smooth_stone_slab[type=bottom]"
        above[(face[1][0], y + H - 2, face[1][1])] = "end_rod[facing=down]"
        out["masts"] += 1
    return out


def levels(surf):
    """Block light just over each surface column, spread across the surface's columns."""
    from collections import deque
    best = {}
    q = deque()
    for c, (y, k) in surf.items():
        if k == PL.LAMP:
            best[c] = 14
            q.append(c)
    while q:
        c = q.popleft()
        v = best[c]
        for nb in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
            if nb in surf and best.get(nb, 0) < v - 1:
                best[nb] = v - 1
                q.append(nb)
    return best
