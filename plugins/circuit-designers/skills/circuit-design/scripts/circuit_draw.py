#!/usr/bin/env python3
"""Draw a closed circuit from straights and arcs: a centreline CSV and a plan.

    circuit_draw.py LAP.txt OUT.csv [--svg PLAN.svg]

LAP.txt, one item a line, in driving order from the start line (# comments):

    start 600 80 90        x, y in metres; heading in degrees (0 east, 90 north)
    width 15               from here on, eased at 1 m in 20 m. The grid lies behind
                           the start, so give the last straight 15 m too.
    S 610                  straight, metres
    S 400 *                a straight whose length may change to close the lap
    R 60 95                right-hander: radius, degrees
    L 120 40 T1            left-hander; a last word names it on the plan
    z 0 30                 height: metres round the lap, height. Eased between.
    keep 700 550 120       a circle to stay out of: x, y, radius

Two straights marked * that are not parallel are adjusted so the lap closes.
The arcs must turn 360 degrees in total, one way less the other. Heights are
placed on the lap as closed. A tight corner reads better as three arcs, for
example 120, 40, 120, than as one. Standard library only.
"""
import argparse
import math
import sys

STEP = 5.0


def parse(text):
    lap = {"start": (0.0, 0.0, 0.0), "items": [], "z": [], "keep": []}
    for n, raw in enumerate(text.splitlines(), 1):
        w = raw.split("#")[0].split()
        if not w:
            continue
        try:
            k = w[0]
            if k == "start":
                x, y, deg = map(float, w[1:4])
                lap["start"] = (x, y, deg)
            elif k == "width":
                lap["items"].append(("width", float(w[1])))
            elif k == "S":
                lap["items"].append(("S", float(w[1]), "*" in w[2:]))
            elif k in ("L", "R"):
                r, deg = float(w[1]), float(w[2])
                if r <= 0 or deg <= 0:
                    raise ValueError
                lap["items"].append((k, r, deg, " ".join(w[3:])))
            elif k == "z":
                lap["z"].append((float(w[1]), float(w[2])))
            elif k == "keep":
                x, y, r = map(float, w[1:4])
                lap["keep"].append((x, y, r))
            else:
                raise ValueError
        except (ValueError, IndexError):
            raise ValueError(f"line {n}: cannot read '{raw.strip()}'")
    return lap


def walk(lap):
    """Points (x, y, metres, target width), names, * headings and the end."""
    x, y, deg = lap["start"]
    h, s, width = math.radians(deg), 0.0, 12.0
    pts, names, free = [], [], []
    for it in lap["items"]:
        if it[0] == "width":
            width = it[1]
            continue
        if it[0] == "S":
            length, bend = it[1], 0.0
            if it[2]:
                free.append(h)
        else:
            length = it[1] * math.radians(it[2])
            bend = (1 if it[0] == "L" else -1) / it[1]
        n = max(1, round(length / STEP))
        if it[0] != "S" and it[3]:
            names.append((it[3], len(pts) + n // 2))
        x0, y0, h0 = x, y, h
        for i in range(n + 1):
            d = length * i / n
            if bend:
                x = x0 + (math.sin(h0 + bend * d) - math.sin(h0)) / bend
                y = y0 - (math.cos(h0 + bend * d) - math.cos(h0)) / bend
            else:
                x, y = x0 + d * math.cos(h0), y0 + d * math.sin(h0)
            if i < n and length > 0:
                pts.append((x, y, s + d, width))
        h, s = h0 + bend * length, s + length
    return pts, names, free, (x, y, math.degrees(h), s)


def close(lap):
    """Lengthen or shorten the two starred straights so the lap meets itself."""
    x0, y0, deg = lap["start"]
    _, _, free, (x, y, end, _) = walk(lap)
    if abs(abs(end - deg) - 360) > 0.01:
        raise ValueError(f"the arcs turn {end - deg:+.2f} degrees in total; they must turn 360 one way")
    gx, gy = x0 - x, y0 - y
    if math.hypot(gx, gy) < 0.01:
        return
    if len(free) != 2:
        raise ValueError(f"the end misses the start by {gx:+.1f} m east, {gy:+.1f} m north: "
                         "mark two straights with *")
    a, b = free
    det = math.sin(b - a)
    if abs(det) < 0.05:
        raise ValueError("the two * straights are nearly parallel; mark another")
    add = [(gx * math.sin(b) - gy * math.cos(b)) / det, (gy * math.cos(a) - gx * math.sin(a)) / det]
    for i, it in enumerate(lap["items"]):
        if it[0] == "S" and it[2]:
            new = it[1] + add.pop(0)
            if new < 0:
                raise ValueError(f"closing would need a straight of {new:.0f} m; change the arcs")
            lap["items"][i] = ("S", new, True)


def height(z, s, total):
    """Height at s: smooth between the points and level at each of them."""
    z = sorted((a % total, b) for a, b in z)
    if len(z) == 1:
        return z[0][1]
    after = next((i for i, (a, _) in enumerate(z) if a > s), 0)
    (a, za), (b, zb) = z[after - 1], z[after]
    t = ((s - a) % total) / (((b - a) % total) or total)
    return za + (zb - za) * t * t * (3 - 2 * t)


def ease_width(pts, total):
    """Limit the change of width to 1 m in 20 m by widening early."""
    w, n = [p[3] for p in pts], len(pts)
    for way in (1, -1):
        for i in range(0, 2 * n * way, way):
            a, b = i % n, (i + way) % n
            gap = abs(pts[a][2] - pts[b][2])
            w[b] = max(w[b], w[a] - min(gap, total - gap) / 20 * 0.95)
    return w


def svg(rows, names, keep):
    xs, ys = [r[0] for r in rows], [r[1] for r in rows]
    x0, y1, m = min(xs), max(ys), 80
    wide, tall = max(xs) - x0 + 2 * m, y1 - min(ys) + 2 * m

    def at(p):
        return p[0] - x0 + m, y1 - p[1] + m

    def line(ps):
        return " ".join("{:.1f},{:.1f}".format(*at(p)) for p in ps)
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide:.0f} {tall:.0f}">',
           f'<rect width="{wide:.0f}" height="{tall:.0f}" fill="#f4f1ea"/>']
    for k in keep:
        out.append('<circle cx="{:.1f}" cy="{:.1f}" r="{}" fill="#bcd3e0"/>'.format(*at(k), k[2]))
    out.append(f'<polygon points="{line(rows)}" fill="none" stroke="#333" stroke-width="14" stroke-linejoin="round"/>')
    out.append(f'<polyline points="{line(rows[:5])}" fill="none" stroke="#d22" stroke-width="22"/>')
    for name, i in names:
        x, y = at(rows[i % len(rows)])
        name = name.replace("&", "&amp;").replace("<", "&lt;")
        out.append(f'<text x="{x + 18:.0f}" y="{y - 12:.0f}" font-family="sans-serif" font-size="36">{name}</text>')
    out.append(f'<path d="M{m} {tall - 25:.0f}h200" stroke="#333" stroke-width="5"/>'
               f'<text x="{m + 210}" y="{tall - 14:.0f}" font-family="sans-serif" font-size="30">200 m</text></svg>')
    return "\n".join(out) + "\n"


def draw(text):
    lap = parse(text)
    close(lap)
    pts, names, _, (_, _, _, total) = walk(lap)
    w = ease_width(pts, total)
    rows = [(x, y, height(lap["z"], s, total) if lap["z"] else None, w[i])
            for i, (x, y, s, _) in enumerate(pts)]
    return lap, rows, names, total


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("lap")
    a.add_argument("out")
    a.add_argument("--svg")
    a = a.parse_args(argv)
    try:
        with open(a.lap) as f:
            lap, rows, names, total = draw(f.read())
    except (OSError, ValueError) as e:
        print(f"cannot draw {a.lap}: {e}", file=sys.stderr)
        return 2
    has_z = rows[0][2] is not None
    with open(a.out, "w") as f:
        f.write("x,y,z,width\n" if has_z else "x,y,width\n")
        for x, y, z, w in rows:
            f.write(f"{x:.2f},{y:.2f}," + (f"{z:.2f}," if has_z else "") + f"{w:.2f}\n")
    if a.svg:
        with open(a.svg, "w") as f:
            f.write(svg(rows, names, lap["keep"]))
    free = [f"{i[1]:.0f} m" for i in lap["items"] if i[0] == "S" and i[2]]
    print(f"{total:.0f} m, {len(rows)} points; adjusted straights: {', '.join(free) or 'none'}")
    print(f"centreline spans x {min(r[0] for r in rows):.0f} to {max(r[0] for r in rows):.0f}, "
          f"y {min(r[1] for r in rows):.0f} to {max(r[1] for r in rows):.0f} m")
    for x, y, r in lap["keep"]:
        print(f"keep-out at {x:.0f},{y:.0f}: centreline passes "
              f"{min(math.dist((x, y), q[:2]) for q in rows) - r:.0f} m outside it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
