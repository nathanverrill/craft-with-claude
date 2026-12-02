"""Parametric structure generators.

Each returns a list of Boxes in local (right, up, forward) coordinates:
centred on right=0, starting at forward=0 (the edge nearest the player),
with up=0 at the player's feet. Later boxes overwrite earlier ones.

To add a build: write a function here and register it in BUILDS.
"""

import math

from .geometry import Box


def tower(height: int = 20, radius: int = 4, block: str = "stone_bricks"):
    """Hollow square tower with a doorway and battlements."""
    d = 2 * radius
    boxes = [
        Box(-radius, 0, 0, radius, height, d, block),
        Box(-radius + 1, 1, 1, radius - 1, height, d - 1, "air"),
        Box(0, 1, 0, 0, 2, 0, "air"),  # doorway facing the player
    ]
    for i in range(-radius, radius + 1, 2):  # battlements
        j = i + radius
        boxes += [
            Box(i, height + 1, 0, i, height + 1, 0, block),
            Box(i, height + 1, d, i, height + 1, d, block),
            Box(-radius, height + 1, j, -radius, height + 1, j, block),
            Box(radius, height + 1, j, radius, height + 1, j, block),
        ]
    return boxes


def house(width: int = 9, depth: int = 7, height: int = 4,
          walls: str = "oak_planks", roof: str = "spruce_planks"):
    """Simple cottage with a door, windows and a stepped roof."""
    w = width // 2
    boxes = [
        Box(-w, 0, 0, w, 0, depth - 1, "cobblestone"),
        Box(-w, 1, 0, w, height, depth - 1, walls),
        Box(-w + 1, 1, 1, w - 1, height, depth - 2, "air"),
        Box(0, 1, 0, 0, 2, 0, "air"),  # door
        Box(-w + 2, 2, 0, -w + 2, 2, 0, "glass_pane"),
        Box(w - 2, 2, 0, w - 2, 2, 0, "glass_pane"),
        Box(-w, 2, depth // 2, -w, 2, depth // 2, "glass_pane"),
        Box(w, 2, depth // 2, w, 2, depth // 2, "glass_pane"),
    ]
    step = 0
    while w + 1 - step >= 0:  # roof ridge runs front to back
        e = w + 1 - step
        boxes.append(Box(-e, height + 1 + step, -1, e, height + 1 + step, depth, roof))
        step += 1
    return boxes


def eiffel(height: int = 120, block: str = "iron_block"):
    """Eiffel-style tower: four legs curving in to a spire, two platforms."""
    base = max(4, round(height * 0.19))  # half-width at the ground
    boxes = []
    for u in range(height):
        half = max(0, round(base * math.exp(-3.4 * u / height)))
        leg = max(1, half // 3)
        if half < 3:  # legs have merged into the spire
            boxes.append(Box(-half, u, base - half, half, u, base + half, block))
            continue
        for sr in (-1, 1):
            for sf in (-1, 1):
                boxes.append(Box(sr * half, u, base + sf * half,
                                 sr * (half - leg + 1), u, base + sf * (half - leg + 1),
                                 block))
    for frac in (0.17, 0.36):  # observation platforms
        u = round(height * frac)
        half = round(base * math.exp(-3.4 * u / height)) + 1
        boxes.append(Box(-half, u, base - half, half, u, base + half, block))
    boxes.append(Box(0, height, base, 0, height + 2, base, "lightning_rod"))
    return boxes


def arch(span: int = 21, legs: int = 8, thickness: int = 3, depth: int = 3,
         block: str = "glowstone"):
    """Round archway to walk through; glows by default."""
    outer = span // 2
    inner = outer - thickness
    boxes = []
    for r in range(-outer, outer + 1):
        top = legs + round(math.sqrt(outer**2 - r**2))
        bottom = legs + round(math.sqrt(inner**2 - r**2)) + 1 if abs(r) <= inner else 0
        if bottom <= top:
            boxes.append(Box(r, bottom, 0, r, top, depth - 1, block))
    return boxes


BUILDS = {"tower": tower, "house": house, "eiffel": eiffel, "arch": arch}
