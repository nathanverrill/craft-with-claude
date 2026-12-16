"""The night-race lighting of the track corridor, from mead's LIGHTING.md (part for rage).

- Poles: temporary masts outside the catch fencing, both sides, each side every 25 m and the two
  sides offset 12.5 m: an `iron_bars` mast 18 m on a 2x2 `smooth_stone` ballast, a 2x2
  `sea_lantern` head on the road side under a `smooth_stone_slab` roof, an `end_rod` beneath.
  On the Strip the left-hand poles stand in the median beyond the left wall.
- Wash on the asphalt, kept white: `sea_lantern` flush in the wall base (road + 1) every 3 m on
  both sides (the brief's 6 m left stretches under level 11, so the spacing is halved everywhere,
  as its "fix any stretch under 11" allows), and two lane lines of `sea_lantern` in the race
  surface 3 m either side of the centre (the grid stretch: a centre line and lines 5.5 m out,
  clear of the grid boxes); then wherever a race-surface column would still be under level 11
  (wide corners, kerbs, run-off mouths) the nearest stretch of white edge line becomes
  `sea_lantern`, so the edge line glows there. `level_check(p, out)` reports what is left.
- Pit wall: a continuous `sea_lantern` line on top, `pearlescent_froglight` every 4 m in its base.
- Footbridges and overpasses: a `sea_lantern` every 2 m under each deck edge.

`lights(plan)` gives {(x, y, z): block}; tile.py lays it last. Change this file and the loop
re-puts every finished tile's lights (VERSION is this file's hash).
"""
import hashlib
import math
from pathlib import Path

import plan as PL

VERSION = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:10]

POLE_EVERY = 25.0     # m, each side
POLE_OFFSET = 12.5    # m, right side against left
POLE_H = 18.0         # m
WALL_EVERY = 3.0      # m
LANE_OFF = 3.0        # m from the race road's centre
GRID_LANES = (0.0, 5.5)
GRID_SPAN = 190.0     # m behind the start line where the grid boxes are
PIT_FROG_EVERY = 4.0  # m


def lights(p):
    c = p.ctx
    sc = c["scale"]
    mb = lambda v: v / sc                 # metres to blocks
    n = len(c["pts"])
    L = c["length"]
    out = {}
    surf, flat, barrier = p.surf, p.flat, p.barrier

    def at(s):
        return int(round(s / sc)) % n     # ctx samples are 1 m apart

    def col(i, d):
        x, z = c["pts"][i]
        lx, lz = c["left"][i]
        o = c["sh"][i] + d
        return (math.floor(x + lx * o), math.floor(z + lz * o))

    def on_grid(s):
        return (c["start"] - GRID_SPAN) <= s <= c["start"] + 2

    # lane lines in the race surface
    step = 0.5
    s = 0.0
    while s < L:
        i = at(s)
        offs = GRID_LANES if on_grid(s) else (LANE_OFF,)
        for o in offs:
            for sg in ((1, -1) if o else (1,)):
                cc = col(i, sg * mb(o))
                v = surf.get(cc)
                if v and v[1] in (PL.ASPHALT, PL.RACING, PL.DITHER):
                    # sea lantern 3 : pearlescent froglight 1 along the lane lines (the brief's 75/25)
                    out[(cc[0], v[0], cc[1])] = "pearlescent_froglight" if (cc[0] + cc[1]) % 4 == 0 else "sea_lantern"
        s += step

    # wall base lanterns, and the poles
    def wall_col(i, side):
        d = 0.0
        hw = c["hw"][i]
        while d < hw + mb(30):
            cc = col(i, side * d)
            if cc in barrier:
                return cc, d
            if d > hw + 1 and cc not in flat:
                return None, d
            d += 0.5
        return None, d

    s = 0.0
    while s < L:
        i = at(s)
        for side in (1, -1):
            cc, _ = wall_col(i, side)
            if cc:
                out[(cc[0], surf[cc][0] + 1, cc[1])] = "sea_lantern"
        s += WALL_EVERY

    poles = 0
    for side, first in ((1, 0.0), (-1, POLE_OFFSET)):
        s = first
        while s < L:
            i = at(s)
            s += POLE_EVERY
            cc, d = wall_col(i, side)
            if not cc:
                continue
            # the first column beyond the corridor, outward
            lx, lz = c["left"][i]
            ox, oz = lx * side, lz * side
            out_v = (1 if ox > 0 else -1, 0) if abs(ox) >= abs(oz) else (0, 1 if oz > 0 else -1)
            hx, hz = c["pts"][(i + 1) % n][0] - c["pts"][i][0], c["pts"][(i + 1) % n][1] - c["pts"][i][1]
            along = (1 if hx > 0 else -1, 0) if abs(hx) >= abs(hz) else (0, 1 if hz > 0 else -1)
            P = (cc[0] + out_v[0], cc[1] + out_v[1])
            k = 0
            while P in flat and k < 6:
                P = (P[0] + out_v[0], P[1] + out_v[1])
                k += 1
            Tc = (P[0] - out_v[0], P[1] - out_v[1])          # head over the road side
            ball = [P, (P[0] + out_v[0], P[1] + out_v[1]), (P[0] + along[0], P[1] + along[1]),
                    (P[0] + out_v[0] + along[0], P[1] + out_v[1] + along[1])]
            if any(b in flat or b in p.keep_clear for b in ball):
                continue
            y = max(surf[b][0] if b in surf else PL.model_top(b) for b in ball)
            H = max(4, round(mb(POLE_H)))
            for b in ball:
                out[(b[0], y + 1, b[1])] = "smooth_stone"
            for k in range(2, H + 1):
                out[(P[0], y + k, P[1])] = "iron_bars"
            head = [Tc, (Tc[0] + along[0], Tc[1] + along[1])]
            for h in head:
                out[(h[0], y + H - 1, h[1])] = "sea_lantern"
                out[(h[0], y + H, h[1])] = "sea_lantern"
            for r in head + [P, (P[0] + along[0], P[1] + along[1])]:
                out[(r[0], y + H + 1, r[1])] = "smooth_stone_slab[type=bottom]"
            out[(Tc[0], y + H - 2, Tc[1])] = "end_rod[facing=down]"
            poles += 1

    # pit wall: lantern line on top, froglight every 4 m in the base
    for (x, z) in p.pitwall:
        y = surf[(x, z)][0]
        out[(x, y + 2, z)] = "sea_lantern"
        if (x + z) % round(mb(PIT_FROG_EVERY)) == 0:
            out[(x, y + 1, z)] = "pearlescent_froglight"

    # under each footbridge deck edge, every 2 m
    for (x, y, z), b in p.above.items():
        if b == "light_blue_stained_glass" and p.above.get((x, y - 1, z)) == "white_concrete" \
                and p.above.get((x, y - 2, z)) == "white_concrete" and (x + z) % 2 == 0:
            out[(x, y - 2, z)] = "sea_lantern"
    # fill: edge line cells nearest any race column still under level 11
    for _ in range(6):
        best = levels(p, out)
        low = [cc for cc, (yy, kk) in surf.items() if kk in PL.RACE and best.get(cc, 0) < 11]
        if not low:
            break
        added = 0
        for cc in low:
            if best.get(cc, 0) >= 11:
                continue
            cand = None
            for r in range(0, 4):
                for a in range(-r, r + 1):
                    for b in (r - abs(a), -(r - abs(a))):
                        nb = (cc[0] + a, cc[1] + b)
                        v = surf.get(nb)
                        if v and v[1] in (PL.LINE, PL.ASPHALT, PL.DITHER, PL.RACING) and (nb[0], v[0], nb[1]) not in out:
                            if v[1] == PL.LINE or r == 3:
                                cand = (nb, v[0])
                                break
                    if cand:
                        break
                if cand:
                    break
            if cand:
                (nx, nz), yy = cand
                out[(nx, yy, nz)] = "sea_lantern"
                for a in range(-3, 4):
                    for b in range(-3, 4):
                        d = abs(a) + abs(b)
                        if d <= 3:
                            k2 = (nx + a, nz + b)
                            best[k2] = max(best.get(k2, 0), 14 - d)
                added += 1
        if not added:
            break
    lights.poles = poles
    return out


def levels(p, out):
    """Block light on the race road (at road + 1), spread over the corridor's columns."""
    from collections import deque
    best = {}
    q = deque()
    for (x, y, z), b in out.items():
        if b not in ("sea_lantern", "pearlescent_froglight"):
            continue
        v = p.surf.get((x, z))
        if not v:
            continue
        lv = 14 if y == v[0] else (15 if y == v[0] + 1 else 0)
        if lv and best.get((x, z), 0) < lv:
            best[(x, z)] = lv
            q.append((x, z))
    while q:
        c = q.popleft()
        v = best[c]
        for nb in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
            if nb in p.surf and best.get(nb, 0) < v - 1:
                best[nb] = v - 1
                q.append(nb)
    return best


def level_check(p, out):
    best = levels(p, out)
    race = [c for c, (y, k) in p.surf.items() if k in PL.RACE]
    low = [c for c in race if best.get(c, 0) < 11]
    return len(race), low


if __name__ == "__main__":
    p = PL.load()
    o = lights(p)
    from collections import Counter
    print(VERSION, len(o), "cells", lights.poles, "poles", Counter(o.values()).most_common())
    n, low = level_check(p, o)
    print(f"race columns {n}, under level 11: {len(low)}", low[:12])
