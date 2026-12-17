"""A circuit's track model, its racing line, its painting and the fly-through that rides it
(generators/track_model.py, track_paint.py, f1_flythrough.py).

A small round circuit is built in memory: 12 m of asphalt between white edge lines, barriers with
catch-fences outside them, and on one stretch an island with a narrow service road beyond it, which
the skeleton (like OpenStreetMap's road at Monaco's Casino Square) wanders onto. The model must
measure the circuit's own track there, and its racing line must stay on the track and clear of
every block.
"""
import cmath
import json
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generators"))

import f1_flythrough as fly  # noqa: E402
import track_model as T  # noqa: E402
import track_paint as P  # noqa: E402

Y = 64             # the track's top block
R = 120.0          # the track's middle, metres from the circuit's centre
HALF = 6           # asphalt either side of the middle; the white lines are the outermost blocks
ISLAND = (0.5, 1.1)  # radians round the circuit where the island and service road are
LEN = 2 * math.pi * R


def where(x: int, z: int) -> tuple[float, float]:
    """(distance out from the track's middle, angle round) of a block's centre."""
    p = complex(x + 0.5, z + 0.5)
    return abs(p) - R, cmath.phase(p) % (2 * math.pi)


def block(x: int, y: int, z: int) -> str:
    d, a = where(x, z)
    if y < Y:
        return "stone"
    surface = None
    if abs(d) < HALF:
        surface = "white_concrete" if abs(d) >= HALF - 1 else "gray_concrete"
    elif ISLAND[0] <= a <= ISLAND[1] and HALF <= d < HALF + 1:
        return "blue_wool" if y == Y + 1 else "iron_bars" if y <= Y + 4 else "stone" if y == Y else "air"
    elif ISLAND[0] <= a <= ISLAND[1] and HALF + 1 <= d < HALF + 4:
        surface = "smooth_stone"  # the island
    elif ISLAND[0] <= a <= ISLAND[1] and HALF + 4 <= d < HALF + 8:
        surface = "black_concrete"  # the service road
    elif HALF <= abs(d) < HALF + 1:
        return "blue_wool" if y == Y + 1 else "iron_bars" if y <= Y + 4 else "stone" if y == Y else "air"
    if y == Y:
        return surface or "grass_block"
    return "air"


def fake_columns(xz, top=330, bottom=-60):
    out = {}
    for x, z in set(xz):
        runs = []
        for y in range(90, 40, -1):
            b = block(x, y, z)
            if runs and runs[-1][2] == b:
                runs[-1] = (runs[-1][0], y, b)
            else:
                runs.append((y, y, b))
        runs[0] = (330, runs[0][1], runs[0][2])
        out[(x, z)] = runs
    return out


def skeleton() -> list[complex]:
    """The road's middle, 1 m apart, anticlockwise; over the island stretch it follows the service road."""
    n = round(LEN)
    pts = []
    for k in range(n):
        a = 2 * math.pi * k / n
        # it drifts across over about 25 m, as a map's line does, and holds there
        u = min(1.0, max(0.0, (a - ISLAND[0]) / 0.2), max(0.0, (ISLAND[1] - a) / 0.2))
        pts.append(cmath.rect(R + (HALF + 6) * u, a))
    return pts


@pytest.fixture(scope="module")
def model():
    T.columns = fly.columns = fake_columns
    m = T.model_from(skeleton())
    m["slug"] = "test"
    return m


def on_track(x, z) -> bool:
    return abs(where(math.floor(x), math.floor(z))[0]) < HALF


def test_the_model_measures_the_track_not_the_service_road(model):
    for x, y, z, half, *_ in model["stations"]:
        assert abs(abs(complex(x, z)) - R) < 1.0, f"centre at {x:.0f},{z:.0f} is off the track's middle"
        assert abs(half - HALF) <= 1.0
        assert y == Y


def test_its_length_and_edges_are_the_tracks(model):
    assert abs(model["length_m"] - LEN) < 0.02 * LEN
    assert model["painted_edges"] > 0.9


def test_the_racing_line_stays_on_the_track_and_clear_of_every_block(model):
    st = model["stations"]
    n = len(st)
    for k, (x, y, z, half, off, _) in enumerate(st):
        assert abs(off) <= half - T.CAR_HALF + 0.01
        c = complex(x, z)
        t = complex(st[(k + 1) % n][0], st[(k + 1) % n][2]) - complex(st[k - 1][0], st[k - 1][2])
        p = c + t / abs(t) * 1j * off
        assert on_track(p.real, p.imag)
    assert model["racing_line_clear"] == {"inside": 0, "near": 0}


def test_on_a_round_track_the_racing_line_hugs_the_inside(model):
    offs = [r[4] for r in model["stations"]]  # positive is left of travel: anticlockwise, the inside
    assert sum(offs) / len(offs) > HALF - T.CAR_HALF - 1.5


def test_the_racing_line_solver_meets_its_bounds_and_smooths_a_kink():
    n = 200
    centre = [complex(k, 0) for k in range(n)]
    for k in range(90, 110):
        centre[k] += 3j  # a kink in the middle line
    normal = [1j] * n
    off = T.racing_line(centre, normal, [5.0] * n, [5.0] * n)
    assert all(-5.0 - 1e-6 <= o <= 5.0 + 1e-6 for o in off)
    path = [c + 1j * o for c, o in zip(centre, off)]
    assert max(abs(p.imag) for p in path[20:180]) < 2.5  # it cuts straight through instead of following


def test_a_fly_through_rides_the_racing_line_at_the_cars_pace(model, tmp_path, monkeypatch):
    (tmp_path / "test").mkdir()
    (tmp_path / "test" / "track_model.json").write_text(json.dumps(model))
    monkeypatch.setattr(fly, "CIRCUITS", tmp_path)
    line = fly.RacingLine("test")
    assert abs(line.length - model["length_m"]) < 0.05 * LEN
    cams = [(p[0], p[1] + fly.RIDE, p[2]) for p in (line.at(s) for s in range(0, int(line.length), 2))]
    assert fly.verify(cams) == ([], [])
    # timing: a car at 50 m/s for the lap, no corners to pin: s(t) is distance driven, scaled to the lap
    secs = line.length / 50
    iso = lambda t: f"2026-06-07T14:00:{t:09.6f}+00:00"  # noqa: E731
    car = [{"date": iso(t / 10), "speed": 180} for t in range(0, int(secs * 10) + 20)]
    s_of_t, anchors = fly.timing(fly.parse_t(iso(0)), fly.parse_t(iso(secs)), [], car, None, line, [])
    assert abs(s_of_t(fly.parse_t(iso(secs / 2))) - line.length / 2) < 1.0
    assert len(anchors) == 2


def test_painting_swaps_only_the_tracks_blocks_for_the_reserved_ones(model):
    pal = P.palette()
    blocks = P.plan(model, pal, fake_columns([(x, z) for x in range(-140, 141) for z in range(-140, 141)]))
    kinds = set(blocks.values())
    assert kinds <= P.reserved()
    assert {pal["asphalt"], pal["paint"], pal["racing_line"], pal["centre_marker"]} <= kinds
    for (x, y, z), b in blocks.items():
        if b == pal["centre_marker"]:
            assert y == Y - 1  # buried under the track
        else:
            assert y == Y and on_track(x, z), f"{b} laid off the track at {x},{z}"
            assert (block(x, y, z) == "white_concrete") == (b == pal["paint"])


def test_painting_writes_runs_as_fills():
    cmds = P.commands({(0, 64, 0): "a", (1, 64, 0): "a", (2, 64, 0): "a", (4, 64, 0): "a", (5, 64, 0): "b"})
    assert sorted(cmds) == ["fill 0 64 0 2 64 0 a", "setblock 4 64 0 a", "setblock 5 64 0 b"]


def test_the_reserved_blocks_are_all_different():
    pal = P.palette()
    used = [v for k, v in pal.items() if k not in ("about", "centre_marker_every_m")]
    assert len(used) == len(set(used))


def test_lap_times_are_given_as_spans():
    assert fly.spans([20, 21, 22, 40]) == "1.00-1.10 s, 2.00 s"
