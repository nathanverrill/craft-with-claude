"""The fly-through's checks against the world (generators/f1_flythrough.py).

The path itself comes from the track model (tests/test_track_model.py). These tests build a
small world in memory with a tunnel through rock and check that the check finds a camera left in a
wall, and that a chase camera is drawn in where it would clip the tunnel's roof.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generators"))

import f1_flythrough as fly  # noqa: E402

ROAD_Y = 64  # the track's top block; standing height 65


# A small world: a track running east (+x), 12 wide (z 0..11), barriers with catch-fences on both
# edges, and along the way an island, a tunnel off to one side, then the track again.

ISLAND = range(120, 200)   # x: an island (pavement) at z 12..17, a narrow service road at z 18..21
TUNNEL = range(260, 340)   # x: rock over the old line; the road runs in a tunnel at z 24..35
LENGTH = 420


def block(x: int, y: int, z: int) -> str:
    def track(z0, z1, fence=True):
        if z0 <= z <= z1:
            return "gray_concrete" if y == ROAD_Y else "stone" if y < ROAD_Y else "air"
        if fence and z in (z0 - 1, z1 + 1):
            return "stone" if y < ROAD_Y else "blue_wool" if y == ROAD_Y + 1 else "iron_bars" if y <= ROAD_Y + 4 else "air"
        return None

    if x in TUNNEL:
        if 24 <= z <= 35:
            return "gray_concrete" if y == ROAD_Y else "stone" if y < ROAD_Y or y > ROAD_Y + 7 else "air"
        return "stone" if y <= ROAD_Y + 12 else "air"
    if 230 <= x < 260 or 340 <= x < 370:  # where the track sweeps across to the tunnel and back: wide open
        b = track(0, 35, fence=False)
        if b:
            return b
    if x in ISLAND:
        b = track(0, 11) or track(18, 21)
        if b:
            return b
        if 12 <= z <= 17:
            return "smooth_stone" if y == ROAD_Y else "stone" if y < ROAD_Y else "air"
    b = track(0, 11)
    if b:
        return b
    return "grass_block" if y == ROAD_Y else "dirt" if y < ROAD_Y else "air"


def fake_columns(xz):
    out = {}
    for x, z in set(xz):
        runs, top = [], None
        for y in range(90, 40, -1):
            b = block(x, y, z)
            if runs and runs[-1][2] == b:
                runs[-1] = (runs[-1][0], y, b)
            else:
                runs.append((y, y, b))
        runs[0] = (330, runs[0][1], runs[0][2])
        out[(x, z)] = runs
    return out


def road():
    """The track's middle, 2.5 m a tick: down the open track, then across into the tunnel (z 30) and back."""
    pts = []
    for i in range(LENGTH * 2 // 5):
        x = i * 2.5
        z = 6.0
        if 230 <= x < 260:
            z = 6 + 24 * (x - 230) / 30
        elif 260 <= x < 340:
            z = 30.0
        elif 340 <= x < 370:
            z = 30 - 24 * (x - 340) / 30
        pts.append((x, ROAD_Y + 1.0, z))
    return pts


@pytest.fixture
def world(monkeypatch):
    monkeypatch.setattr(fly, "columns", fake_columns)


def cams(world_pts):
    return [(p[0], p[1] + fly.RIDE, p[2]) for p in world_pts]


def test_a_camera_on_the_track_is_clear(world):
    assert fly.verify(cams(road())) == ([], [])


def test_the_check_finds_a_camera_left_in_a_wall(world):
    inside, _ = fly.verify(cams([(x * 2.5, ROAD_Y + 1, 6.0) for x in range(100, 140)]))  # x 250-347: the rock
    assert inside


def test_a_chase_camera_is_drawn_in_where_it_would_clip_the_tunnel(world):
    r = road()
    onboard = cams(r)
    chase = [(r[max(0, i - 10)][0], r[max(0, i - 10)][1] + 5.5, r[max(0, i - 10)][2]) for i in range(len(r))]
    assert fly.verify(chase)[0]  # left where it is, it would go through the rock
    inside, near = fly.verify(fly.pull_in(chase, onboard))
    assert inside == [] and near == []
