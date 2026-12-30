"""Shapes shared by landmarks.py and tunnels.py: joined lines, tubes and rings, and stained concrete."""
import os, sys
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from kit import CLS, CIRCUIT, DATA, SURROUND, Layer, Site, features, geom, inside, text   # noqa: F401

S = Site()
L = S.line


def tight(p):
    """A list of cells with every diagonal step filled in, so that each touches the next face to face."""
    out = [tuple(p[0])]
    for q in p[1:]:
        c = list(out[-1])
        while tuple(c) != tuple(q):
            a = max(range(len(c)), key=lambda i: abs(q[i] - c[i]))
            c[a] += 1 if q[a] > c[a] else -1
            out.append(tuple(c))
    return np.array(out)


def line(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = int(np.abs(b - a).max() * 3) + 2
    return tight(np.unique(np.rint(a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int), axis=0)[::1] if False else
                 np.rint(a + (b - a) * np.linspace(0, 1, n)[:, None]).astype(int))


def tube(a, b, r):
    """Cells within r of the segment a-b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    lo, hi = np.floor(np.minimum(a, b) - r).astype(int), np.ceil(np.maximum(a, b) + r).astype(int)
    g = np.stack(np.mgrid[lo[0]:hi[0] + 1, lo[1]:hi[1] + 1, lo[2]:hi[2] + 1], -1).reshape(-1, 3)
    d = b - a
    t = np.clip(((g - a) @ d) / (d @ d), 0, 1)
    return g[np.linalg.norm(g - a - t[:, None] * d, axis=1) <= r]


def ring(cx, cy, r):
    """A one-block circle in the x-y plane, joined face to face."""
    t = np.linspace(0, 2 * np.pi, int(r * 40))
    return tight(np.rint(np.c_[cx + r * np.cos(t), cy + r * np.sin(t)]).astype(int))


def hash01(*k):
    h = np.zeros(np.broadcast(*k).shape, np.int64) + 77
    for v in k:
        h = (h * 73856093 + np.asarray(v).astype(np.int64) * 19349663 + 1013) & 0x7FFFFFFF
        h = h ^ (h >> 13)
    return (h % 1000) / 1000


def concrete(run, y, ytop):
    """Old poured concrete: pale, with dark streaks running down from the top edge, each its own length, and a clean coping."""
    run, y, ytop = np.broadcast_arrays(run, y, ytop)
    w, k = hash01(run), hash01(run, 5)
    down = ytop - y
    b = np.full(run.shape, "light_gray_concrete", dtype=object)
    b[(down < 1 + 7 * k) & (w < 0.42)] = "andesite"
    b[(down < 1 + 4 * k) & (w < 0.16)] = "stone"
    b[down <= 0] = "smooth_stone"
    return b.astype(str)


def near_line(lap0, lap1, x, z):
    """lap, and blocks left (+) of the centre line, measured against one stretch of the lap only."""
    i = np.nonzero((L["lap"] >= lap0) & (L["lap"] <= lap1))[0]
    _, k = cKDTree(np.c_[L["x"][i], L["z"][i]]).query(np.c_[np.asarray(x) + .5, np.asarray(z) + .5])
    k = i[k]
    return L["lap"][k], (x + .5 - L["x"][k]) * L["nx"][k] + (z + .5 - L["z"][k]) * L["nz"][k], L["y"][k]
