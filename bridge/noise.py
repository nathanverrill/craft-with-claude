"""Smooth deterministic 2D noise shared by the generators.

No randomness and no state: the same (x, y, seed) always gives the same
value, so a generator that uses it stays reproducible.
"""

import math


def noise(x: float, y: float, s: float) -> float:
    """Smooth 2D noise in 0..1 from a few sines. `s` shifts the pattern, so
    different seeds give unrelated-looking fields over the same grid."""
    v = (math.sin(x * 0.23 + s) + math.sin(y * 0.31 - s * 1.3)
         + math.sin((x + y) * 0.13 + s * 0.7) + math.sin((x - y) * 0.41 + s * 2.1))
    return (v / 4 + 1) / 2
