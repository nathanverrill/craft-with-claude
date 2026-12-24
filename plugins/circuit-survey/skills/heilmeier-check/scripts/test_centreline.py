"""Shapes with a known answer. Run: python -m pytest test_centreline.py (numpy, scipy, pytest),
or python test_centreline.py without pytest."""
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import centreline as c  # noqa: E402


def ring(radius=100.0, step=5.0, w=6.0, clockwise=False):
    n = round(2 * math.pi * radius / step)
    t = np.arange(n) * 2 * math.pi / n * (-1 if clockwise else 1)
    return np.column_stack([radius * np.cos(t), radius * np.sin(t), np.full(n, w), np.full(n, w)])


def stadium(straight=400.0, radius=50.0, step=5.0, w=6.0):
    """Two straights and two half circles, anticlockwise."""
    s1 = np.arange(0, straight, step)
    t = np.arange(0, math.pi, step / radius)
    p = np.vstack([np.column_stack([s1, 0 * s1]),
                   np.column_stack([straight + radius * np.sin(t), radius - radius * np.cos(t)]),
                   np.column_stack([straight - s1, 0 * s1 + 2 * radius]),
                   np.column_stack([-radius * np.sin(t), radius + radius * np.cos(t)])])
    return c.even(np.column_stack([p, np.full((len(p), 2), w)]), step)


def square(side=300.0, radius=30.0, step=5.0, w=6.0):
    """Four straights and four right-angle bends, anticlockwise."""
    p = []
    for k, (x, y) in enumerate([(side, 0), (side, side), (0, side), (0, 0)]):
        q = math.pi / 2 * (k - 1)
        cx, cy = x + (radius if x == 0 else -radius), y + (radius if y == 0 else -radius)
        p += [(cx + radius * math.cos(q + t), cy + radius * math.sin(q + t)) for t in np.linspace(0, math.pi / 2, 13)]
    return c.even(np.column_stack([p, np.full((len(p), 2), w)]), step)


def faults(a, **k):
    return " | ".join(c.check(a, **k)["faults"])


def test_circle_length_radius_direction():
    r = c.check(ring(), official=2 * math.pi * 100)
    assert not r["faults"] and abs(r["tightest_radius_m"] - 100) < 0.5 and r["runs"] == "anticlockwise"
    assert c.check(ring(clockwise=True))["runs"] == "clockwise"


def test_right_is_right():
    # anticlockwise: the right-hand edge is the outside
    a = ring()
    assert (np.hypot(*(a[:, :2] + 6 * c.normals(a[:, :2])).T) > 105).all()


def test_wrong_length_and_open_loop():
    assert "official" in faults(ring(), official=640)
    assert "open" in faults(ring()[:-10])
    a = stadium()                       # 45 m missing in the middle of a straight: noted, no fault
    r = c.check(np.vstack([a[50:], a[:42]]))
    assert not r["faults"] and "straight on" in " ".join(r["notes"])


def test_kink_and_doubling_back():
    a = stadium()
    assert not faults(a)
    b = a.copy(); b[30, 1] += 2.0
    assert "kink" in faults(b)
    b = a.copy(); b[[30, 31]] = b[[31, 30]]
    assert "doubles back" in faults(b)


def test_crossing_cross_sections():
    a = stadium(radius=10.0, step=2.0, w=6.0)
    assert "cross" not in faults(a)
    a[:, 3] = 13.0                    # the inside edge is now beyond the centre of the bend
    assert "cross-sections" in faults(a)


def test_width_jump_is_noted():
    a = stadium(); a[20:30, 2] += 4
    assert "width changes" in " ".join(c.check(a)["notes"])


def test_smoothing_keeps_edges_and_removes_noise():
    a = stadium(straight=300, radius=60)
    rough = a.copy(); rough[:, :2] += np.random.default_rng(1).normal(0, 0.15, (len(a), 2))
    b, moved = c.smooth(rough, 0.2)
    assert moved.max() < 1.0
    bend = lambda q: np.abs(np.diff(c.curvature(c.even(q, 5.0)[:, :2]))).mean()
    assert bend(b) < bend(rough) / 2
    edge = lambda q: q[:, :2] + c.normals(q[:, :2]) * q[:, 2:3]
    assert np.median(c.apart(edge(a), edge(b))) < 0.25


def test_line_stays_in_and_opens_the_bend():
    a = square()
    L = c.racing_line(a, car_width=2.0)
    assert L[:, 2:].min() > 0.9                                   # half a car from each edge
    assert abs(c.curvature(L[:, :2])).max() < 0.75 * abs(c.curvature(a[:, :2])).max()
    assert L[:, 2:].max() > 10.5                                  # it uses the whole width


def test_speed_on_a_circle():
    # no downforce, no drag: v = sqrt(grip * g * r)
    v, lap = c.speed(ring()[:, :2], lat=1.0, aero=0.0, brake=1.0, drive=1.0, power=1e6, drag=0.0)
    want = math.sqrt(9.81 * 100)
    assert abs(v.mean() - want) < 0.1 and abs(lap - 2 * math.pi * 100 / want) < 0.2


def test_speed_brakes_no_harder_than_allowed():
    p = stadium()[:, :2]
    v, _ = c.speed(p, lat=1.0, aero=0.0, brake=1.0, drive=0.5, power=1e6, drag=0.0)
    acc = (np.roll(v, -1) ** 2 - v ** 2) / (2 * c.steps(p))
    assert acc.min() > -1.02 * 9.81 and acc.max() < 0.52 * 9.81


def test_command_line():
    with tempfile.TemporaryDirectory() as d:
        a = stadium()
        t, o = Path(d) / "t.csv", Path(d) / "o.csv"
        c.save(t, ["x_m", "y_m", "w_tr_right_m", "w_tr_left_m"], a.T)
        assert c.main(["check", str(t)]) == 0
        assert c.main(["smooth", str(t), str(o), "--rms", "0.1"]) == 0
        assert c.main(["line", str(t), str(o)]) == 0
        assert c.main(["apart", str(t), str(o)]) == 0
        t.write_text("x,y\n1,2\n")
        assert c.main(["check", str(t)]) == 2


if __name__ == "__main__":
    for name, f in list(globals().items()):
        if name.startswith("test_"):
            f(); print("ok", name)
