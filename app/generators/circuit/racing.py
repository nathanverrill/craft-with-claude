"""The minimum-curvature line inside a track's edges, at any scale.

Projected coordinate descent on the sum of squared second differences: each point in turn moves to
where the second differences around it are smallest, then back inside its bounds. Long bends settle
slowly that way, so it is solved on a cascade of spacings (every 20 stations, then 10, 5, 2, 1),
each starting from the one before.
"""
from __future__ import annotations


def racing_line(centre: list[complex], normal: list[complex], left: list[float], right: list[float],
                margin: float, iters: int = 200) -> list[float]:
    """Offsets from the centre (+ left), in the same units as the inputs; the line keeps `margin`
    inside each edge."""
    n = len(centre)
    lo_all = [-right[i] + margin for i in range(n)]
    hi_all = [left[i] - margin for i in range(n)]
    lo_all, hi_all = [min(a, b) for a, b in zip(lo_all, hi_all)], [max(a, b) for a, b in zip(lo_all, hi_all)]
    a_full = [0.0] * n
    for step in (20, 10, 5, 2, 1):
        idx = list(range(0, n, step))
        m = len(idx)
        C = [centre[i] for i in idx]
        N = [normal[i] for i in idx]
        lo = [lo_all[i] for i in idx]
        hi = [hi_all[i] for i in idx]
        a = [a_full[i] for i in idx]
        P = [C[k] + N[k] * a[k] for k in range(m)]
        for _ in range(iters):
            for k in range(m):
                want = (4 * (P[k - 1] + P[(k + 1) % m]) - (P[k - 2] + P[(k + 2) % m])) / 6
                a[k] = min(hi[k], max(lo[k], ((want - C[k]) * N[k].conjugate()).real))
                P[k] = C[k] + N[k] * a[k]
        for k, i in enumerate(idx):
            j = idx[(k + 1) % m] if k + 1 < m else idx[0] + n
            for d in range(j - i):
                u = d / (j - i)
                a_full[(i + d) % n] = a[k] * (1 - u) + a[(k + 1) % m] * u
    return [min(hi_all[i], max(lo_all[i], a_full[i])) for i in range(n)]


def curvature(P: list[complex]) -> list[float]:
    n = len(P)
    out = []
    for i in range(n):
        a, b, c = P[i - 1], P[i], P[(i + 1) % n]
        ab, bc, ca = abs(b - a), abs(c - b), abs(a - c)
        cross = ((b - a).conjugate() * (c - b)).imag
        out.append(0.0 if not ab * bc * ca else 2 * cross / (ab * bc * ca))
    return out
