"""Plane geometry shared by the circuit builder and the race reconstruction. Points are complex
numbers: east + i north, in metres."""
import math


class Near:
    """Nearest point of a list, by a 10 m grid."""
    def __init__(self, pts):
        self.p, self.g = pts, {}
        for i, p in enumerate(pts):
            self.g.setdefault((int(p.real // 10), int(p.imag // 10)), []).append(i)

    def all(self, q, r=3):
        """Every point index within r grid cells."""
        cx, cz = int(q.real // 10), int(q.imag // 10)
        return [i for dx in range(-r, r + 1) for dz in range(-r, r + 1) for i in self.g.get((cx + dx, cz + dz), ())]

    def __call__(self, q, r=3):
        best = min(((abs(self.p[i] - q), i) for i in self.all(q, r)), default=None)
        return best or (1e9, 0)


def fit(pairs):
    """Least-squares similarity w = A q + B over complex pairs (q, w)."""
    n = len(pairs)
    mq = sum(q for q, _ in pairs) / n
    mw = sum(w for _, w in pairs) / n
    A = sum((w - mw) * (q - mq).conjugate() for q, w in pairs) / sum(abs(q - mq) ** 2 for q, _ in pairs)
    return A, mw - A * mq


def register(sample, target, scale, cuts=(200, 100, 50, 30, 20, 15, 10, 10, 10), rigid=False):
    """Fit a similarity carrying `sample` points onto `target` points (iterative closest points),
    trying every 5 degrees of rotation from matched centres. `scale` is the expected units->metres;
    `rigid` keeps it exactly (for sources already in metres): rotation and shift only.
    Returns A, B, median and 95th-percentile residual in metres, and the matched share."""
    near = Near(target)
    mq, mt = sum(sample) / len(sample), sum(target) / len(target)

    def icp(A, B, cs):
        n = 0
        for cut in cs:
            pairs = [(q, target[i]) for q in sample for d, i in [near(A * q + B, r=max(3, cut // 10 + 1))] if d < cut]
            if len(pairs) < 10:
                return A, B, 0
            A, B = fit(pairs)
            if rigid:  # keep the known scale; re-centre the shift for it
                A = A / abs(A) * scale
                B = sum(w for _, w in pairs) / len(pairs) - A * sum(q for q, _ in pairs) / len(pairs)
            n = len(pairs)
        return A, B, n

    best = (0, None, None)
    for deg in range(0, 360, 5):
        A0 = scale * complex(math.cos(math.radians(deg)), math.sin(math.radians(deg)))
        A1, B1, n = icp(A0, mt - A0 * mq, cuts[:3])
        if n > best[0]:
            best = (n, A1, B1)
    A, B, n = icp(best[1], best[2], cuts)
    res = sorted(near(A * q + B)[0] for q in sample)
    return A, B, res[len(res) // 2], res[int(len(res) * 0.95)], n / len(sample)


def resample(pts, step=1.0, closed=True, values=None):
    """Points every `step` metres along a polyline; `values` (lists per point) are interpolated too."""
    P = pts + ([pts[0]] if closed else [])
    V = (values + ([values[0]] if closed else [])) if values else None
    out, vout, carry = [], [], 0.0
    for k in range(len(P) - 1):
        a, b = P[k], P[k + 1]
        seg = abs(b - a)
        t = carry
        while t < seg:
            u = t / seg
            out.append(a + (b - a) * u)
            if V:
                vout.append([x + (y - x) * u for x, y in zip(V[k], V[k + 1])])
            t += step
        carry = t - seg
    return out, vout


def left_normals(P, closed=True):
    n, out = len(P), []
    for i in range(n):
        a = P[i - 2] if (closed or i >= 2) else P[0]
        b = P[(i + 2) % n] if (closed or i + 2 < n) else P[-1]
        d = b - a
        out.append(d / abs(d) * 1j if abs(d) else 1j)
    return out
