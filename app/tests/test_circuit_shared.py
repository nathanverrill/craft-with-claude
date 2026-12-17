"""The shared circuit scripts (generators/circuit/): the frame lines blocks up with the scan, polygons
fill the right cells, ranges wrap past the finish, and the ground holds its water in."""
import math

from generators.circuit import frame as frame_mod
from generators.circuit.common import Frame, regions
from generators.circuit.rasterize import band, fill
from generators.circuit.strip import in_range, smooth


def make_frame(scale=0.5):
    d = frame_mod.make("t", [43.73, 7.41, 43.74, 7.43], scale, (3000, 0), -16)
    return Frame(d)


def test_frame_round_trip_and_scale():
    f = make_frame()
    lat, lon = f.latlon(f.x0 + 100, f.z0 + 200)
    x, z = f.xz(lat, lon)
    assert abs(x - (f.x0 + 100.5)) < 1e-6 and abs(z - (f.z0 + 200.5)) < 1e-6
    # 0.5 m a block: 1 km of latitude is about 2000 blocks
    _, z2 = f.xz(lat - 1000 / 111_320, lon)
    assert abs((z2 - z) - 2000) < 2


def test_heights_at_half_metre():
    f = make_frame()
    assert f.y(0) == -16 and f.y(10) == 4 and f.y(500) == 319  # capped at the build limit


def test_fill_square_and_hole():
    outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
    hole = [(4, 4), (6, 4), (6, 6), (4, 6)]
    cells = fill([outer, hole])
    assert len(cells) == 100 - 4 and (5, 5) not in cells and (0, 0) in cells


def test_band_width():
    cells = band([(0.0, 5.5), (20.0, 5.5)], 2.0)
    assert {(10, z) for z in range(4, 8)} <= cells and (10, 1) not in cells


def test_ranges_wrap_past_the_finish():
    assert in_range(3300, 3020, 150, 3323) and in_range(10, 3020, 150, 3323)
    assert not in_range(1000, 3020, 150, 3323)


def test_smooth_closed_keeps_constant():
    assert smooth([2.0] * 50, 9) == [2.0] * 50


def test_regions_cover_box_once():
    box = (1664, -1574, 4336, 1573)
    cells = sum((b[2] - b[0] + 1) * (b[3] - b[1] + 1) for b in regions(box))
    assert cells == (4336 - 1664 + 1) * (1573 + 1574 + 1)
    assert all(b[0] >> 9 == b[2] >> 9 and b[1] >> 9 == b[3] >> 9 for b in regions(box))


def test_ground_shell_holds_the_sea(monkeypatch):
    """A sea column beside land: the land's shell reaches down past the sea floor, so no water touches air."""
    from generators.circuit import ground as g
    G = g.Ground.__new__(g.Ground)
    f = make_frame()
    G.f, G.cols, G.rows, G.mask = f, f.cols, f.rows, {}
    from array import array
    n = f.cols * f.rows
    G.kind = array("b", [g.PAVED]) * n
    G.top = array("h", [0]) * n
    G.chunks = {((f.x0 + c) >> 4, (f.z0 + r) >> 4) for c in range(4) for r in range(4)}
    G.G = type("R", (), {"v": array("f", [2.0]) * n})()
    j = 1 * f.cols + 1
    G.kind[j], G.top[j] = g.SEA, -30
    for k in (j - 1, j + 1, j - f.cols, j + f.cols):
        G.top[k] = 4
    cells = G.cells_for((f.x0, f.z0, f.x0 + 2, f.z0 + 2))
    x, z = f.x0 + 1, f.z0 + 1
    water = [y for (cx, y, cz), b in cells.items() if (cx, cz) == (x, z) and b == "water"]
    assert water and max(water) == f.sea_y
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        col = [y for (cx, y, cz) in cells if (cx, cz) == (x + dx, z + dz)]
        assert min(col) <= -30 and max(col) == 4  # a wall from the floor up to the quay


def test_similarity_recovers_a_known_transform():
    import cmath
    from generators.circuit.f1fit import similarity
    a, b = cmath.rect(0.1, 0.3), complex(500, -200)
    src = [complex(x, y) for x, y in ((0, 0), (1000, 0), (0, 800), (700, 300))]
    a2, b2 = similarity(src, [a * p + b for p in src])
    assert abs(a2 - a) < 1e-9 and abs(b2 - b) < 1e-6


def test_polish_finds_the_roads_from_a_rotated_start():
    """A square lap of roads, the trace rotated 2 degrees and shifted 6 m: the pattern search puts it back."""
    import cmath
    from generators.circuit.f1fit import Nearest, polish, score
    corners = [0, 400, 400 + 300j, 300j]
    segs = list(zip(corners, corners[1:] + corners[:1]))
    near = Nearest(segs)
    trace = [a + (b - a) * k / 40 for a, b in segs for k in range(40)]
    a, b = cmath.rect(1, 0.035), complex(6, -4)
    assert score(trace, near, a, b) > 3
    a2, b2 = polish(trace, near, a, b)
    assert score(trace, near, a2, b2) < 0.3


def test_matching_follows_the_road_not_the_noise():
    from generators.circuit.matching import match
    road = [(1, complex(0, 0), complex(200, 0), {"highway": "primary"}),
            (2, complex(0, 25), complex(200, 25), {"highway": "primary"})]  # a parallel street 25 m off
    guide = [complex(x, 6 if x % 20 == 0 else -3) for x in range(4, 200, 4)]
    m = match(guide, road)
    assert all(q is not None and abs(q.imag) < 1e-9 for q in m)  # every point on the first road


def test_racing_line_stays_inside_its_edges():
    import cmath
    from generators.circuit.racing import racing_line
    n = 400
    centre = [cmath.rect(100, 2 * cmath.pi * k / n) for k in range(n)]
    normal = [-c / abs(c) for c in centre]   # left of anticlockwise travel points inwards
    a = racing_line(centre, normal, [5.0] * n, [5.0] * n, margin=1.0, iters=50)
    assert all(-4.0 - 1e-9 <= v <= 4.0 + 1e-9 for v in a)
    assert sum(a) / n > 3.0   # a circle's shortest line hugs the inside
