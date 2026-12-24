"""Camera and measurements from one photograph: points and lines read off by eye, plus something of known size.

  photo_measure.py solve CASE.json [--runs 400] [--json OUT.json]
  photo_measure.py draw CASE.json IMAGE OUT.png [--grid METRES]
  photo_measure.py combine CASE.json CASE.json ...       same names measured in several photographs

Needs numpy; `draw` needs Pillow. The case file is described in the gantelius-measure skill.
Pixels are column, row from the top left corner. Ground is z = 0 unless a "z" is given.
Focal length and rotation from vanishing points: Guillou, Meneveaux, Maisel, Bouatouch (2000), as fSpy uses it.
Heights by horizon, vertical vanishing point and one known height: Criminisi, Reid, Zisserman (1999).
"""
import argparse, copy, json, math, sys
import numpy as np

FLAT = ("x", "y", "h1", "h2", "h3")     # directions of level lines; x and y are at right angles to each other
CLICK = 1.5


class Bad(ValueError):
    pass


# ---------------------------------------------------------------- the picture

class Picture:
    """Pixels to flat, centred image coordinates (centre of the frame, half-diagonal = 1), lens bend removed."""
    def __init__(self, case, k1=0.0):
        self.w, self.h = case["image"]
        self.mid = np.array([self.w, self.h]) / 2
        self.r = math.hypot(self.w, self.h) / 2
        self.k1 = k1

    def flat(self, p):
        d = (np.asarray(p, float) - self.mid) / self.r
        return d * (1 + self.k1 * (d ** 2).sum(-1, keepdims=True))

    def pixel(self, u):
        u = np.asarray(u, float); d = u.copy()
        for _ in range(30):
            d = u / (1 + self.k1 * (d ** 2).sum(-1, keepdims=True))
        return d * self.r + self.mid


def bend(lines, pic):
    """Largest distance, in pixels, of a clicked point from the straight line through its own line's points."""
    worst = 0.0
    for l in lines:
        if len(l) > 2:
            q = pic.flat(l); q = q - q.mean(0)
            worst = max(worst, float(np.abs(q @ np.linalg.svd(q)[2][1]).max() * pic.r))
    return worst


def fit_k1(case, lines):
    many = [l for l in lines if len(l) > 2]
    if len(many) < 2:
        raise Bad('"k1": "fit" needs two or more long straight edges clicked at 3 or more points each')
    def cost(k):
        p = Picture(case, k); s = 0.0
        for l in many:
            q = p.flat(l); q = q - q.mean(0)
            s += np.linalg.svd(q)[1][1] ** 2 / (1 + k) ** 2
        return s
    lo, hi = -0.5, 0.8
    for _ in range(5):
        ks = np.linspace(lo, hi, 27); i = int(np.argmin([cost(k) for k in ks]))
        lo, hi = ks[max(i - 1, 0)], ks[min(i + 1, 26)]
    return float((lo + hi) / 2)


def h3(p):
    return np.append(np.asarray(p, float), 1.0)


def meet(lines):
    """Vanishing point of a bundle, homogeneous. Two lines cross exactly; more are fitted by distance at the clicks."""
    if len(lines) < 2:
        raise Bad("a vanishing point needs two or more lines")
    L, half, mids = [], [], []
    for l in lines:
        l = np.asarray(l, float); m = l.mean(0); d = np.linalg.svd(l - m)[2][0]
        t = (l - m) @ d; n = np.array([-d[1], d[0]])
        if np.ptp(t) < 1e-6:
            raise Bad("a line has both clicks in the same place")
        L.append(np.append(n, -n @ m)); half.append(np.ptp(t) / 2); mids.append(m)
    L, half, mids = np.array(L), np.array(half), np.array(mids)
    w = half.copy(); v = None
    for _ in range(12):
        v = np.linalg.svd(L * w[:, None])[2][2]
        w = half / np.maximum(np.linalg.norm(v[:2] - v[2] * mids, axis=1), 1e-9)
    return v


def spread_angle(lines):
    """Largest angle between any two lines of a bundle, in degrees."""
    a = [math.atan2(l[-1][1] - l[0][1], l[-1][0] - l[0][0]) for l in lines]
    return max(abs(math.degrees(math.asin(math.sin(i - j)))) for i in a for j in a)


# ---------------------------------------------------------------- the camera from lines

def unit(v):
    return v / np.linalg.norm(v)


def ortho_f(a, b):
    """Focal length that makes two vanishing points right angles apart; a, b relative to the principal point."""
    if abs(a[2]) * 1e4 < np.linalg.norm(a[:2]) or abs(b[2]) * 1e4 < np.linalg.norm(b[:2]):
        return None                                  # one set stays parallel in the picture: no focal length in it
    q = -(a[0] * b[0] + a[1] * b[1]) / (a[2] * b[2])
    return math.sqrt(q) if q > 0 else None


def camera_from_lines(case, pic):
    """-> dict with horizon l and vertical point v (image, homogeneous), f, up and principal point pp."""
    B = {k: [pic.flat(l) for l in ls] for k, ls in case.get("lines", {}).items()}
    if set(B) - set(FLAT) - {"z"}:
        raise Bad("lines may be named x, y, z, h1, h2, h3")
    vp = {k: meet(ls) for k, ls in B.items()}
    flat = [k for k in FLAT if k in vp]
    T = lambda p: np.array([[1, 0, -p[0]], [0, 1, -p[1]], [0, 0, 1.0]])
    three = ortho = None
    if all(k in vp for k in "xyz"):
        P = [vp[k] for k in "xyz"]                   # orthocentre of the triangle of three right-angled points
        try:
            tri = [p[:2] / p[2] for p in P]
            a, b, c = tri
            ortho = np.linalg.solve(np.array([a - b, b - c]), np.array([c @ (a - b), a @ (b - c)]))
            three = ortho
        except (np.linalg.LinAlgError, ZeroDivisionError):
            pass
    want = case.get("principal_point", "centre")
    if want == "three":
        if three is None:
            raise Bad('"principal_point": "three" needs lines x, y and z, all converging')
        pp = three
    else:
        pp = np.zeros(2) if want == "centre" else pic.flat(want)
    pp = pp + np.asarray(case.get("_pp_shift", (0, 0)))
    V = {k: T(pp) @ v for k, v in vp.items()}
    H = None                                         # horizon, relative to the principal point
    if "horizon" in case and not flat:
        a, b = (h3(pic.flat(p) - pp) for p in case["horizon"]); H = np.cross(a, b)
    elif len(flat) >= 2:
        pts = np.array([V[k] / np.linalg.norm(V[k]) for k in flat])
        H = np.cross(pts[0], pts[1]) if len(pts) == 2 else np.linalg.svd(pts)[2][2]
    fs = {}
    if "x" in V and "y" in V:
        fs["x and y at right angles"] = ortho_f(V["x"], V["y"])
    if "z" in V:
        for k in flat:
            fs[f"{k} and vertical"] = ortho_f(V[k], V["z"])
        if H is not None:
            n = np.linalg.norm(H[:2]); s = V["z"]
            q = (H[2] / n) * ((H[:2] @ s[:2]) / n / s[2]) if abs(s[2]) > 1e-9 else -1
            fs["horizon and vertical"] = math.sqrt(q) if q > 0 else None
    f = None
    if "focal_px" in case:
        f = case["focal_px"] / pic.r
    elif "focal_35mm" in case:                       # 35 mm equivalent, by the diagonal (43.27 mm)
        f = case["focal_35mm"] / 43.27 * 2
    elif "focal_mm" in case:
        f = case["focal_mm"] / case["sensor_width_mm"] * max(pic.w, pic.h) / pic.r
    given = f
    if f is None:
        order = ["horizon and vertical", "x and y at right angles"] if want == "three" else ["x and y at right angles", "horizon and vertical"]
        for k in order + list(fs):
            if fs.get(k):
                f = fs[k]; break
    K = (lambda f: np.diag([f, f, 1.0]))
    up = None
    if H is None and f:
        if flat and "z" in V:                        # one level set and the uprights
            d, u = unit(np.linalg.inv(K(f)) @ V[flat[0]]), unit(np.linalg.inv(K(f)) @ V["z"])
            up = unit(u - (u @ d) * d); H = np.linalg.inv(K(f)).T @ up
        elif flat:                                   # one level set: the tilt of the horizon must be given or level
            a, b = (pic.flat(p) for p in case["horizon"]) if "horizon" in case else (np.zeros(2), np.array([1.0, 0]))
            H = np.cross(V[flat[0]], np.append(b - a, 0))
        elif "z" in V:
            up = unit(np.linalg.inv(K(f)) @ V["z"]); H = np.linalg.inv(K(f)).T @ up
    if H is None:
        raise Bad("no horizon: give two sets of level lines, or one set with a focal length, or \"horizon\" itself")
    if f:
        up = unit(K(f).T @ H)
        if up[1] > 0:
            up, H = -up, -H
        v = V["z"] if "z" in V else K(f) @ up
    else:
        up = None
        if "z" not in V:
            raise Bad("focal length not found from these lines: give one, or lines of a second direction, or uprights")
        v = V["z"]
    back = np.linalg.inv(T(pp))
    return dict(l=np.linalg.inv(back).T @ H, v=back @ v, up=up, f=f, pp=pp, fs=fs, given=given, ortho=ortho,
                B=B, vp=vp)


def ray(cam, p):
    return np.array([p[0] - cam["pp"][0], p[1] - cam["pp"][1], cam["f"]])


def on_level(cam, p):
    """Point on a level plane one unit below the camera, as a camera-frame vector."""
    if not cam["f"]:
        raise Bad("ground distances need the focal length")
    d = ray(cam, p); s = d @ cam["up"]
    if abs(s) < 1e-4 * np.linalg.norm(d):
        raise Bad("a point is on the horizon")
    return -d / s                                    # points behind (third part below 0) lie above the camera


def rise(cam, base, top):
    """Height of top above base as a share of the camera's height above base. Needs no focal length."""
    b, t, l, v = h3(base), h3(top), cam["l"], cam["v"]
    tv = np.cross(t, v); n = tv @ tv
    if n < 1e-18 or abs(l @ b) < 1e-9:
        raise Bad("base on the horizon, or top on the vertical vanishing point")
    share = (tv @ np.cross(t, b)) / n * (l @ v) / (l @ b)
    return float(share)


# ---------------------------------------------------------------- the camera from map points

def rot(w):
    a = np.linalg.norm(w)
    if a < 1e-12:
        return np.eye(3)
    k = w / a; X = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(a) * X + (1 - math.cos(a)) * X @ X


def camera_from_control(case, pic, start=None):
    P = np.array([list(c["map"]) + [0.0] * (3 - len(c["map"])) for c in case["control"]], float)
    U = pic.flat([c["pixel"] for c in case["control"]])
    zl = [pic.flat(l) for l in case.get("lines", {}).get("z", [])]
    pp = np.zeros(2) if case.get("principal_point", "centre") in ("centre", "three") else pic.flat(case["principal_point"])
    pp = pp + np.asarray(case.get("_pp_shift", (0, 0)))
    given = None
    if "focal_px" in case: given = case["focal_px"] / pic.r
    elif "focal_35mm" in case: given = case["focal_35mm"] / 43.27 * 2
    elif "focal_mm" in case: given = case["focal_mm"] / case["sensor_width_mm"] * max(pic.w, pic.h) / pic.r
    if len(P) < 4:
        raise Bad("give four or more control points")
    org = case.get("_org", P.mean(0)); X = P - org; U = U - pp

    def project(q, R, C, f):
        c = (q - C) @ R.T
        return f * c[:, :2] / c[:, 2:], c[:, 2]

    def resid(s, R0):
        f = given or math.exp(s[6]); R = rot(s[:3]) @ R0
        u, z = project(X, R, s[3:6], f)
        out = [np.where(z[:, None] > 0, u - U, 10.0).ravel()]
        v = np.diag([f, f, 1.0]) @ R @ np.array([0, 0, 1.0])
        for l in zl:
            l = l - pp; m = l.mean(0); g = v[:2] - v[2] * m; n = unit(np.array([-g[1], g[0]]))
            out.append((l - m) @ n)
        return np.concatenate(out)

    def refine(s, R0, turns=200):
        lam, r = 1e-3, resid(s, R0); c = r @ r; k = 6 if given else 7; h = np.array([1e-6] * 3 + [1e-4] * 3 + [1e-6])
        for _ in range(turns):
            J = np.array([(resid(s + h * (np.arange(7) == i), R0) - r) / h[i] for i in range(k)]).T
            A = J.T @ J
            try:
                step = -np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), J.T @ r)
            except np.linalg.LinAlgError:
                break
            t = s.copy(); t[:k] += step; rn = resid(t, R0)
            if rn @ rn < c:
                R0 = rot(t[:3]) @ R0; t[:3] = 0
                gain = c - rn @ rn; s, r, c, lam = t, rn, rn @ rn, max(lam / 5, 1e-12)
                if gain < 1e-10 * c + 1e-22: break
            else:
                lam *= 6
                if lam > 1e12: break
        return c, s, R0

    best = None
    if start is not None:
        best = refine(*start)
    else:
        near = [i for i in range(len(X)) if abs(P[i, 2] - np.median(P[:, 2])) < 3]
        if len(near) < 4:
            raise Bad("four or more control points must be near one level, to start from")
        size = np.abs(X[near][:, :2]).max(); A = []
        for (e, n, _), (u, w) in zip(X[near] / size, U[near]):
            A += [[e, n, 1, 0, 0, 0, -u * e, -u * n, -u], [0, 0, 0, e, n, 1, -w * e, -w * n, -w]]
        Hm = np.linalg.svd(np.array(A))[2][8].reshape(3, 3); Hm = Hm @ np.diag([1 / size, 1 / size, 1])
        a, b = Hm[:, 0], Hm[:, 1]
        co = np.array([a[0] * b[0] + a[1] * b[1], a[0] ** 2 + a[1] ** 2 - b[0] ** 2 - b[1] ** 2])
        k = np.array([a[2] * b[2], a[2] ** 2 - b[2] ** 2]); q = -(co @ k) / (co @ co)
        tries = [given] if given else ([1 / math.sqrt(q)] if q > 0 else []) + [0.8, 1.5, 3, 8, 20]
        for f in tries:
            M = np.diag([1 / f, 1 / f, 1]) @ Hm; s = 2 / (np.linalg.norm(M[:, 0]) + np.linalg.norm(M[:, 1]))
            for sg in (1, -1):
                m = M * s * sg
                u_, _, vt = np.linalg.svd(np.column_stack([m[:, 0], m[:, 1], np.cross(m[:, 0], m[:, 1])]))
                R = u_ @ np.diag([1, 1, np.linalg.det(u_ @ vt)]) @ vt
                C = -R.T @ m[:, 2] + np.array([0, 0, X[near][:, 2].mean()])
                if C[2] < X[near][:, 2].mean() or (((X[near] - C) @ R.T)[:, 2] <= 0).any():
                    continue
                r = refine(np.append(np.append(np.zeros(3), C), math.log(f)), R)
                if r[1][5] > X[near][:, 2].min() and (best is None or r[0] < best[0]): best = r
        if best is None or math.sqrt(best[0] / len(X)) * pic.r > 5:   # poor start (narrow, flat view): look from all round
            seen = U.max(0) - U.min(0); wide = np.linalg.norm(X[:, :2], axis=1).max() * 2
            for f in tries:
                for tip in (4, 12, 35, 65):
                    for turn in range(0, 360, 30):
                        a, b = math.radians(turn), math.radians(-tip)
                        fwd = np.array([math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)])
                        rt = np.array([math.cos(a), -math.sin(a), 0]); R = np.array([rt, np.cross(fwd, rt), fwd])
                        far = f * wide / max(np.linalg.norm(seen), .05); u = unit(np.append(U.mean(0) / f, 1)) @ R
                        r = refine(np.append(np.append(np.zeros(3), X.mean(0) - u * far), math.log(f)), R, 25)
                        if r[1][5] > X[near][:, 2].min() and (best is None or r[0] < best[0]): best = r
            if best is not None: best = refine(*best[1:])
        if best is None:
            raise Bad("no camera fits these control points: check the pairs and the order east, north")
    c, s, R = best; f = given or math.exp(s[6])
    res = resid(s, R)[:2 * len(X)].reshape(-1, 2) * pic.r
    up = R @ np.array([0, 0, 1.0])
    return dict(f=f, pp=pp, R=R, C=s[3:6] + org, up=up, given=given, start=(s, R), org=org, res=np.linalg.norm(res, axis=1), fs={},
                ortho=None, B={}, vp={})


def map_hit(cam, p, z):
    d = cam["R"].T @ ray(cam, p); s = (z - cam["C"][2]) / d[2] if abs(d[2]) > 1e-12 else -1
    if s <= 0:
        raise Bad("a ground point does not meet its level: on or above the horizon")
    return cam["C"] + s * d


def map_rise(cam, foot, p):
    """z where the line of sight through p passes closest to the upright through a map point."""
    d = unit(cam["R"].T @ ray(cam, p)); w = foot - cam["C"]; k = 1 - d[2] ** 2
    if k < 1e-9:
        raise Bad("looking straight up or down: no height in it")
    return cam["C"][2] + (w @ d - w[2] * d[2]) / k * d[2]


# ---------------------------------------------------------------- measuring

def solve_once(case, start=None):
    ls = [l for v in case.get("lines", {}).values() for l in v] + case.get("straight", [])
    k1 = case.get("k1", 0.0); k1 = fit_k1(case, ls) if k1 == "fit" else k1
    pic = Picture(case, k1); out = {}; refs = []
    if "control" in case:
        cam = camera_from_control(case, pic, start)
        for name, m in case.get("measure", {}).items():
            z = m.get("z", 0.0)
            if "top" in m:
                foot = np.array(list(m["at"]) + [z] * (3 - len(m["at"]))) if "at" in m else map_hit(cam, pic.flat(m["base"]), z)
                out[name] = map_rise(cam, foot, pic.flat(m["top"])) - foot[2]
            elif "point" in m:
                q = map_hit(cam, pic.flat(m["point"]), z); out[name + " east"], out[name + " north"] = q[0], q[1]
            else:
                out[name] = float(np.linalg.norm(map_hit(cam, pic.flat(m["a"]), z) - map_hit(cam, pic.flat(m["b"]), z)))
        for name, k in case.get("known", {}).items():
            foot = map_hit(cam, pic.flat(k["base"] if "top" in k else k["a"]), k.get("z", 0.0))
            got = map_rise(cam, foot, pic.flat(k["top"])) - foot[2] if "top" in k else float(np.linalg.norm(foot - map_hit(cam, pic.flat(k["b"]), k.get("z", 0.0))))
            refs.append((name, k["metres"], got))
        out["camera height"] = cam["C"][2]; out["camera east"], out["camera north"] = cam["C"][0], cam["C"][1]
    else:
        cam = camera_from_lines(case, pic)
        def share(m):                                # size as a share of the camera's height above the thing's level
            if "top" in m:
                return rise(cam, pic.flat(m["base"]), pic.flat(m["top"]))
            a, b = on_level(cam, pic.flat(m["a"])), on_level(cam, pic.flat(m["b"]))
            if (a[2] > 0) != (b[2] > 0): raise Bad("one end is above the horizon and the other below: not on one level")
            d = float(np.linalg.norm(a - b)) * (1 if a[2] > 0 else -1)
            return d * (1 - rise(cam, pic.flat(m["foot"]), pic.flat(m["a"]))) if "foot" in m else d   # level unknown: foot is the ground below a
        known = case.get("known", {}); Hs, ws, sh = [], [], {}
        for name, k in known.items():
            s = share(k)
            if s == 0 or (s < 0 and not k.get("z")): raise Bad(f"known '{name}' comes out upside down or above the horizon: base and top swapped?")
            sh[name] = s; Hs.append(k["metres"] / s + k.get("z", 0.0))
            p, q = (k["base"], k["top"]) if "top" in k else (k["a"], k["b"])
            ws.append(np.hypot(*(np.subtract(p, q))) ** 2)
        if "camera_height" in case:
            Hs.append(case["camera_height"]); ws.append(max(ws, default=1.0))
        if not Hs: raise Bad("nothing of known size: add \"known\" or \"camera_height\"")
        H = float(np.average(Hs, weights=ws))
        for i, (name, k) in enumerate(known.items()):  # each known size foretold by the others alone
            rest = [j for j in range(len(Hs)) if j != i]
            if rest: refs.append((name, k["metres"], sh[name] * (np.average([Hs[j] for j in rest], weights=[ws[j] for j in rest]) - k.get("z", 0.0))))
        for name, m in case.get("measure", {}).items():
            if "point" in m or "at" in m: raise Bad(f"'{name}' needs control points on a map")
            out[name] = share(m) * (H - m.get("z", 0.0))
            if "a" in m and out[name] < 0: raise Bad(f"'{name}' is on the wrong side of the horizon for its level")
        out["camera height"] = H
    if cam["f"]:
        out["focal length, px"] = cam["f"] * pic.r
        out["view across, degrees"] = math.degrees(2 * math.atan(pic.w / 2 / (cam["f"] * pic.r)))
        out["camera tilt up, degrees"] = math.degrees(math.asin(np.clip(cam["up"][2], -1, 1)))
    if k1: out["lens bend k1"] = k1
    return out, cam, pic, refs, ls


def shake(case, rng):
    """The same case with every click moved, and every stated size, map point and lens varied by its own doubt."""
    c = copy.deepcopy(case); s = case.get("click", CLICK)
    moved = {}                                       # a pixel used twice is one click: it moves the same way each time
    def j(p, k=1.0):
        return (np.asarray(p, float) + s * k * moved.setdefault(tuple(p), rng.normal(0, 1, 2))).tolist()
    c["lines"] = {k: [[j(p) for p in l] for l in v] for k, v in c.get("lines", {}).items()}
    c["straight"] = [[j(p) for p in l] for l in c.get("straight", [])]
    if "horizon" in c: c["horizon"] = [j(p) for p in c["horizon"]]
    for part in ("known", "measure"):
        for m in c.get(part, {}).values():
            for k in ("base", "top", "a", "b", "foot", "point"):
                if k in m: m[k] = j(m[k], m.get("click", s) / s if s else 1)
            if "metres" in m: m["metres"] += rng.normal(0, m.get("pm", 0) / 2)
            if m.get("z_pm"): m["z"] = m.get("z", 0.0) + rng.normal(0, m["z_pm"] / 2)
            if "at" in m: m["at"][:2] = (np.array(m["at"][:2]) + rng.normal(0, m.get("map_pm", case.get("map_pm", 0.5)) / 2, 2)).tolist()
    for q in c.get("control", []):
        q["pixel"] = j(q["pixel"]); m = list(q["map"]) + [0.0] * (3 - len(q["map"])); pm = q.get("pm", case.get("map_pm", 0.5)) / 2
        q["map"] = [m[0] + rng.normal(0, pm), m[1] + rng.normal(0, pm), m[2] + rng.normal(0, q.get("z_pm", case.get("z_pm", 0.2)) / 2)]
    for k in ("focal_px", "focal_35mm", "focal_mm"):
        if k in c: c[k] *= math.exp(rng.normal(0, case.get("focal_pm_percent", 3) / 200))
    if "camera_height" in c: c["camera_height"] += rng.normal(0, case.get("camera_height_pm", 0) / 2)
    if c.get("principal_point", "centre") != "three":
        c["_pp_shift"] = tuple(rng.normal(0, case.get("principal_point_pm_percent", 2) / 200, 2))
    return c


def run(case, runs=400, seed=1):
    out, cam, pic, refs, ls = solve_once(case); rng = np.random.default_rng(seed); rows, lost = [], 0
    for _ in range(runs):
        try:
            c = shake(case, rng)
            if "org" in cam: c["_org"] = cam["org"]
            rows.append(solve_once(c, cam.get("start"))[0])
        except (Bad, np.linalg.LinAlgError, FloatingPointError):
            lost += 1
    res = {}
    for k, v in out.items():
        a = np.array([r[k] for r in rows if k in r])
        lo, hi = np.percentile(a, [2.5, 97.5]) if len(a) > 20 else (np.nan, np.nan)
        res[k] = dict(value=float(v), low=float(lo), high=float(hi))
    return res, warnings(case, cam, pic, refs, ls, lost / max(runs, 1), res), refs, cam, pic


def warnings(case, cam, pic, refs, ls, lost, res):
    w = []
    if lost > .02: w.append(f"{lost:.0%} of the shaken runs gave no answer at all: the set-up is weak, do not trust the ranges")
    if cam["B"]:
        for k, l in cam["B"].items():
            if spread_angle(l) < 3 and k != "z":
                w.append(f"lines {k} are within {spread_angle(l):.1f} degrees of parallel in the picture: their vanishing point is badly fixed")
    fs = {k: v * pic.r for k, v in cam["fs"].items() if v}
    if len(fs) > 1 and max(fs.values()) > 1.15 * min(fs.values()):
        w.append("focal lengths disagree (" + ", ".join(f"{k} {v:.0f} px" for k, v in fs.items()) + "): crop, a squared-up picture, or lines not at right angles")
    if cam["ortho"] is not None:
        d = np.linalg.norm(cam["ortho"]) * pic.r
        if d > .08 * pic.w: w.append(f"the three vanishing points put the lens centre {d / pic.w:.0%} of the width from the middle: cropped, shifted, or badly fixed uprights")
    b = bend(ls, pic)
    if b > 2 * case.get("click", CLICK): w.append(f"a straight edge bends by {b:.1f} px: lens distortion, set \"k1\": \"fit\"")
    if "control" not in case:
        for part in ("known", "measure"):
            for name, m in case.get(part, {}).items():
                if "top" in m:
                    bs, t = pic.flat(m["base"]), pic.flat(m["top"]); l = np.cross(h3(bs), cam["v"])
                    off = abs(l @ h3(t)) / np.linalg.norm(l[:2]) * pic.r
                    if off > max(4 * case.get("click", CLICK), .03 * np.linalg.norm(t - bs) * pic.r):
                        w.append(f"'{name}': the top is {off:.0f} px off the upright through its base: leaning, or the wrong foot")
    for name, was, got in refs:
        if abs(got / was - 1) > .05: w.append(f"known '{name}' is {was:g} m but the rest of the set-up gives {got:.2f} m")
    if "res" in cam:
        for c, r in zip(case["control"], cam["res"]):
            if r > 4 * max(case.get("click", CLICK), 1): w.append(f"control point {c.get('name', c['map'])} misses by {r:.0f} px")
        if len(case["control"]) == 4 and not cam["given"]: w.append("four control points and an unknown lens leave almost nothing to check with: add points or uprights")
    for k, r in res.items():
        if k in case.get("measure", {}) and r["value"] and (r["high"] - r["low"]) / 2 > .25 * abs(r["value"]):
            w.append(f"'{k}' is not measured by this photograph: the range is over a quarter of the answer")
    return w


def say(res, warn, refs):
    for k, r in res.items():
        print(f"{k:32s} {r['value']:12.2f}   {r['low']:.2f} to {r['high']:.2f}")
    for name, was, got in refs: print(f"CHECK  {name}: known {was:g} m, foretold {got:.2f} m ({got / was - 1:+.1%})")
    for w in warn: print("WARN  ", w)
    print("Ranges hold 95 in 100 shaken runs. They cover clicks and the doubts stated in the case, not a wrong foot, a leaning post, an unnoticed crop or a lens bend left in.")


def combine(cases, runs):
    all_ = [run(c, runs)[0] for c in cases]; out = {}
    for k in {k for c in cases for k in c.get("measure", {})}:
        r = [a[k] for a in all_ if k in a]
        if len(r) < 2: continue
        x = np.array([i["value"] for i in r]); s = np.array([max((i["high"] - i["low"]) / 3.92, 1e-6) for i in r])
        m = np.average(x, weights=s ** -2); chi = ((x - m) ** 2 / s ** 2).sum() / (len(x) - 1); se = (s ** -2).sum() ** -.5 * math.sqrt(max(chi, 1))
        out[k] = dict(value=float(m), low=float(m - 1.96 * se), high=float(m + 1.96 * se), each=x.round(2).tolist(), agree=bool(chi < 4))
    return out


def draw(case, image, dest, grid):
    from PIL import Image, ImageDraw
    _, cam, pic, _, _ = solve_once(case); im = Image.open(image).convert("RGB")
    if im.size != (pic.w, pic.h): raise Bad(f"picture is {im.size}, the case says {case['image']}")
    d = ImageDraw.Draw(im); wide = max(1, pic.w // 700)
    def path(us, col, k=1):
        if len(us) < 2: return
        p = [tuple(x) for x in pic.pixel(np.array(us))]
        d.line(p, fill=col, width=wide * k)
    cols = dict(x=(255, 60, 60), y=(60, 220, 60), z=(80, 140, 255))
    for k, ls in case.get("lines", {}).items():
        for l in ls: d.line([tuple(p) for p in l], fill=cols.get(k, (255, 0, 255)), width=wide * 2)
    if not cam["f"]: raise Bad("nothing to draw without a focal length")
    up = cam["up"]; res = solve_once(case)[0]; H = res["camera height"]
    fwd = np.array([0, 0, 1.0]) - up[2] * up
    if "B" in cam and "x" in cam["vp"]:
        v = cam["vp"]["x"].copy(); fwd = np.array([v[0] - cam["pp"][0] * v[2], v[1] - cam["pp"][1] * v[2], v[2] * cam["f"]]) ; fwd = fwd - (fwd @ up) * up
    e1 = unit(fwd); e2 = np.cross(up, e1)
    def proj(X):
        return cam["f"] * X[:2] / X[2] + cam["pp"] if X[2] > .05 * H else None
    def run_(a, b, col):
        us = [proj(a + (b - a) * t) for t in np.linspace(0, 1, 60)]; part = []
        for u in us + [None]:
            if u is not None and np.abs(u).max() < 1.6: part.append(u)
            else:
                if len(part) > 1: path(part, col)
                part = []
    n = 12; g = grid or max(1, round(H))
    here = -up * H
    for i in range(-n, n + 1):
        run_(here + e1 * i * g - e2 * n * g, here + e1 * i * g + e2 * n * g, (255, 220, 0)); run_(here + e2 * i * g - e1 * n * g, here + e2 * i * g + e1 * n * g, (255, 220, 0))
    for part in ("known", "measure"):
        for name, m in case.get(part, {}).items():
            if "base" in m and "top" in m:
                b = on_level(cam, pic.flat(m["base"])) * (H - m.get("z", 0.0)); h = m.get("metres") or res[name]
                path([u for u in (proj(b + up * h * t) for t in np.linspace(0, 1, 20)) if u is not None], (0, 255, 255), 2)
                for t in (m["base"], m["top"]): d.ellipse([t[0] - 4 * wide, t[1] - 4 * wide, t[0] + 4 * wide, t[1] + 4 * wide], outline=(255, 0, 255), width=wide)
                d.text(tuple(m["top"]), f"{name} {h:.2f}", fill=(255, 0, 255))
    im.save(dest); print(dest)


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0]); s = a.add_subparsers(dest="do", required=True)
    p = s.add_parser("solve"); p.add_argument("case"); p.add_argument("--runs", type=int, default=400); p.add_argument("--json")
    p = s.add_parser("draw"); p.add_argument("case"); p.add_argument("image"); p.add_argument("out"); p.add_argument("--grid", type=float)
    p = s.add_parser("combine"); p.add_argument("cases", nargs="+"); p.add_argument("--runs", type=int, default=400)
    o = a.parse_args(argv); load = lambda f: json.load(open(f))
    try:
        if o.do == "solve":
            res, warn, refs, _, _ = run(load(o.case), o.runs); say(res, warn, refs)
            if o.json: json.dump(dict(results=res, warnings=warn), open(o.json, "w"), indent=1)
        elif o.do == "draw": draw(load(o.case), o.image, o.out, o.grid)
        else:
            for k, r in combine([load(c) for c in o.cases], o.runs).items():
                print(f"{k:32s} {r['value']:10.2f}   {r['low']:.2f} to {r['high']:.2f}   each {r['each']}   {'agree' if r['agree'] else 'DISAGREE: find out why before using any of them'}")
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"cannot: {e}")


if __name__ == "__main__":
    main()
