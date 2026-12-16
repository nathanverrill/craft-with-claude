import json
import math

from bridge.f1frame import F1Frame


def make():
    a = 0.1 * complex(math.cos(math.radians(-1.28)), math.sin(math.radians(-1.28)))
    return F1Frame(a, complex(1900, 11400), True, 12.5)


def test_round_trip():
    f = make()
    for x, y, z in [(0, 0, 0), (-7679, -6329, 503), (5000, 1200, 880)]:
        wx, wy, wz = f.to_world(x, y, z)
        bx, by, bz = f.to_f1(wx, wy, wz)
        assert abs(bx - x) < 1e-6 and abs(by - y) < 1e-6 and abs(bz - z) < 1e-6


def test_units_and_rotation():
    f = make()
    assert abs(f.units_per_metre - 10) < 1e-9
    assert abs(f.rotation_deg + 1.28) < 1e-9


def test_north_is_minus_z():
    # with no turn, moving north in F1 (+y) is moving north in the world (-z)
    f = F1Frame(complex(0.1, 0), 0j, True, 0)
    _, _, z0 = f.to_world(0, 0)
    _, _, z1 = f.to_world(0, 100)
    assert z1 < z0 and abs((z0 - z1) - 10) < 1e-9


def test_height():
    f = make()
    assert f.to_world(0, 0, 100)[1] == 100 * 0.1 + 12.5
    assert f.to_world(0, 0)[1] is None


def test_load(tmp_path):
    p = tmp_path / "frame.json"
    p.write_text(json.dumps({"f1_frame": {"a": [0.1, 0], "b": [5, 6], "flip_y": True, "height_offset": 1}}))
    f = F1Frame.load(p)
    assert f.to_world(10, 0, 0) == (6.0, 1.0, 6.0)
