"""Planting: lily pads with blooms, reeds, flower clumps, shrubs, ground cover."""

import random

from bridge.noise import noise


def lily_pads(canvas, n, mask, level, dw, *, groups=26, near=(1, 5), reach=9, size=((3, 7), (2, 3)),
              bloom_share=.07, blooms=(("white_wool", 60), ("pink_wool", 25), ("yellow_wool", 15)),
              accent=("orange_wool", 3), max_share=1 / 3, avoid=lambda c: False, seed=11) -> set:
    """Loose flat groups of lily pads near the edges (seeded `near` cells from
    the shore), open water further out, some pads replaced by a single bloom
    block set into the surface, and at most accent[1] accent blooms. Keeps the
    covered share under `max_share`. Returns the covered columns."""
    rng = random.Random(seed)
    seeds = [c for c in sorted(mask) if near[0] <= dw[c] <= near[1] and not avoid(c)]
    rng.shuffle(seeds)
    pads, flowers, accents = set(), {}, 0
    names, weights = zip(*blooms)
    for sr, sf in seeds[:groups]:
        ar, af = rng.randint(*size[0]), rng.randint(*size[1])
        for r in range(sr - ar, sr + ar + 1):
            for f in range(sf - af, sf + af + 1):
                c = (r, f)
                if c not in mask or not canvas.inside(c) or dw[c] > reach or avoid(c):
                    continue
                if ((r - sr) / ar) ** 2 + ((f - sf) / af) ** 2 > 1 + rng.uniform(-.35, .15):
                    continue
                if (len(pads) + len(flowers) + 1) / len(mask) > max_share:
                    continue
                if rng.random() < bloom_share and dw[c] >= 2.5:
                    b = rng.choices(names, weights)[0]
                    if accent and accents < accent[1] and rng.random() < .12:
                        b, accents = accent[0], accents + 1
                    flowers[c] = b
                elif rng.random() < .8:
                    pads.add(c)
    for c in pads - set(flowers):
        canvas.put(n, c[0], level + 1, c[1], "lily_pad")
    for c, b in flowers.items():
        canvas.put(n, c[0], level, c[1], b)
    return pads | set(flowers)


def reeds(canvas, n, shore_land, H, level, *, share=.22, taken=None, seed=51) -> set:
    """Sugar cane in clumps on shore cells level with the water."""
    rng = random.Random(seed)
    taken = taken if taken is not None else set()
    out = set()
    for c in sorted(shore_land):
        if c in taken or not canvas.inside(c) or H.get(c) != level or noise(c[0] * 1.3, c[1] * 1.3, seed) < .58:
            continue
        if rng.random() > share * 2.5:
            continue
        canvas.put(n, c[0], level, c[1], "grass_block")
        for y in range(rng.choice((1, 2, 2, 3))):
            canvas.put(n, c[0], level + 1 + y, c[1], "sugar_cane")
        out.add(c)
    taken |= out
    return out


IRISES = [("blue_orchid", "allium"), ("allium", "cornflower"), ("blue_orchid", "azure_bluet"),
          ("pink_tulip", "allium")]


def flower_clumps(canvas, n, cells, H, *, clumps=14, kinds=IRISES, special=None, taken=None, seed=61):
    """Clumps of two flowers each, centred on `cells`. special(c) -> kinds or
    None picks other flowers for some clumps (e.g. white ones by a bridge)."""
    rng = random.Random(seed)
    taken = taken if taken is not None else set()
    pool = [c for c in sorted(cells) if c not in taken and canvas.inside(c)]
    for i, (cr, cf) in enumerate(rng.sample(pool, min(clumps, len(pool)))):
        pair = (special and special((cr, cf))) or kinds[i % len(kinds)]
        for dr in range(-3, 4):
            for df in range(-2, 3):
                c = (cr + dr, cf + df)
                if c not in H or c in taken or not canvas.inside(c) or rng.random() > .45 - .05 * abs(dr):
                    continue
                canvas.put(n, c[0], H[c] + 1, c[1], pair[(dr + df) % 2 and rng.random() < .3])
                taken.add(c)


def shrubs(canvas, n, cells, H, *, most=40, kinds=(("flowering_azalea", 4), ("azalea", 2), ("lilac", 3), ("peony", 2)),
           taken=None, seed=61):
    """Shrubs and tall flowers scattered in patches over `cells`."""
    rng = random.Random(seed)
    taken = taken if taken is not None else set()
    names, weights = zip(*kinds)
    count = 0
    for c in sorted(cells):
        if count >= most or c in taken or not canvas.inside(c) or noise(c[0] * 2.1, c[1] * 2.1, seed) < .8:
            continue
        if rng.random() > .5:
            continue
        k = rng.choices(names, weights)[0]
        if k in ("lilac", "peony", "rose_bush"):
            canvas.put(n, c[0], H[c] + 1, c[1], f"{k}[half=lower]")
            canvas.put(n, c[0], H[c] + 2, c[1], f"{k}[half=upper]")
        else:
            canvas.put(n, c[0], H[c] + 1, c[1], k)
        taken.add(c)
        count += 1


def ground_cover(canvas, n, cells, H, *, dl=None, taken=None, seed=81):
    """Splotches of short grass and fern, and a little tall grass away from water."""
    rng = random.Random(seed)
    taken = taken or set()
    for c in sorted(cells):
        if c in taken or not canvas.inside(c):
            continue
        x, p = noise(c[0] * 1.9, c[1] * 1.9, seed), rng.random()
        if x > .6 and p < .45:
            canvas.put(n, c[0], H[c] + 1, c[1], "short_grass" if p < .3 else "fern")
        elif x > .45 and p < .08 and (dl is None or dl.get(c, 9) > 2):
            canvas.put(n, c[0], H[c] + 1, c[1], "tall_grass[half=lower]")
            canvas.put(n, c[0], H[c] + 2, c[1], "tall_grass[half=upper]")
