import math

import pytest

from bridge import render


def close(a, b, tol=1e-9):
    return all(abs(x - y) < tol for x, y in zip(a, b, strict=True))


@pytest.mark.parametrize("yaw,pitch", [(0, 0), (90, 0), (180, 0), (-90, 0), (270, 0),
                                       (131.7, 31.4), (45, -20), (200, 89), (10, -89)])
def test_camera_looks_where_minecraft_looks(yaw, pitch):
    cy, cp = render.chunky_view(yaw, pitch)
    assert close(render.chunky_direction(cy, cp), render.minecraft_direction(yaw, pitch))


def test_camera_cardinal_values():
    # Minecraft yaw 0 looks south (+z), 90 west (-x); pitch positive looks down.
    assert close(render.minecraft_direction(0, 0), (0, 0, 1))
    assert close(render.minecraft_direction(90, 0), (-1, 0, 0))
    # Chunky: level is pitch -pi/2, straight down 0; yaw pi/2 is +z, 0 is -x.
    assert close(render.chunky_view(0, 0), (math.pi / 2, -math.pi / 2))
    assert close(render.chunky_view(90, 0), (0, -math.pi / 2))
    assert close(render.chunky_view(0, 90), (math.pi / 2, 0))


def test_sun_bearing():
    # Chunky points the sun along (cos az, sin alt, sin az): east is +x, north is -z.
    for bearing, (dx, dz) in ((90, (1, 0)), (0, (0, -1)), (180, (0, 1)), (270, (-1, 0))):
        az, alt = render.chunky_sun(bearing, 30)
        assert close((math.cos(az), math.sin(az)), (dx, dz))
        assert alt == pytest.approx(math.radians(30))


def test_scene_json():
    shot = {"name": "hairpin", "x": 2230, "y": 140, "z": 10990, "yaw": 131.7, "pitch": 31.4, "fov": 60,
            "sun_azimuth_deg": 200, "sun_altitude_deg": 35}
    s = render.scene_json(shot, "hairpin", "/w", (1280, 720), 64)
    assert (s["width"], s["height"], s["sppTarget"], s["spp"]) == (1280, 720, 64, 0)
    assert s["world"] == {"path": "/w", "dimension": 0}
    cam = s["camera"]
    assert cam["position"] == {"x": 2230.0, "y": 140.0, "z": 10990.0}
    assert cam["fov"] == 60.0 and cam["projectionMode"] == "PINHOLE"
    assert close((cam["orientation"]["yaw"], cam["orientation"]["pitch"]), render.chunky_view(131.7, 31.4))
    assert close((s["sun"]["azimuth"], s["sun"]["altitude"]), render.chunky_sun(200, 35))
    chunks = {tuple(c) for c in s["chunkList"]}
    assert (2230 // 16, 10990 // 16) in chunks
    assert ((2230 + 190) // 16, 10990 // 16) in chunks and ((2230 + 230) // 16, 10990 // 16) not in chunks
    # Nothing outside the circle: every chunk comes within 200 blocks of the camera.
    for cx, cz in chunks:
        dx = max(cx * 16 - 2230, 0, 2230 - cx * 16 - 16)
        dz = max(cz * 16 - 10990, 0, 10990 - cz * 16 - 16)
        assert dx * dx + dz * dz <= 200 * 200
    assert render.regions_for(s["chunkList"]) == [(3, 21), (4, 21)]


def test_scene_json_needs_a_position():
    with pytest.raises(SystemExit):
        render.scene_json({"name": "x", "x": 1, "y": 2, "yaw": 0, "pitch": 0}, "x", "/w", (64, 64), 1)


def test_parse_size():
    assert render.parse_size("1920x1080") == (1920, 1080)
    with pytest.raises(SystemExit):
        render.parse_size("big")

def test_newest_chunky_core_by_version_not_date():
    """The launcher fetches 2.4.6 and the 2.5 snapshot together; only the snapshot reads 26.x worlds."""
    from bridge.render import core_version
    jars = ["chunky-core-2.4.6.jar", "chunky-core-2.5.0-SNAPSHOT.495.g5acb6c2.jar", "chunky-core-2.5.0-SNAPSHOT.38.jar"]
    assert max(jars, key=core_version) == "chunky-core-2.5.0-SNAPSHOT.495.g5acb6c2.jar"
