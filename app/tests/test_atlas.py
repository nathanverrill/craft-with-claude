"""The sky atlas: the world drawn small in a hall up high, a portal per build."""
from bridge import atlas


class Flat:
    """Grass at y 70 west of x 0, sea (floor 50) east of it."""
    def block(self, x, y, z):
        if x < 0:
            return "grass_block" if y == 70 else ("air" if y > 70 else "stone")
        return "water" if 50 < y <= 62 else ("air" if y > 62 else "sand")


def test_the_map_is_flat_land_and_sea_and_fits_the_sky():
    cells = atlas.terrain(Flat())
    mx, mz = atlas.to_map(-300, 0)
    assert cells[mx, atlas.ATLAS_Y, mz] == "grass_block"
    sx, sz = atlas.to_map(300, 0)
    assert cells[sx, atlas.ATLAS_Y, sz] == "blue_concrete"  # deep water
    assert {y for _, y, _ in cells} == {atlas.ATLAS_Y}


def test_each_build_is_a_pad_in_its_colour_with_its_portal_in_the_middle():
    cells = atlas.terrain(Flat())
    near = [{"id": 75, "go": 76, "lo": [-121, 69, 638], "hi": [-81, 120, 678], "colour": "red_concrete"},
            {"id": 8, "go": 8, "lo": [-110, 69, 640], "hi": [-90, 90, 660], "colour": "yellow_concrete"}]
    first, second = atlas.models(cells, near)
    x, y, z = first["at"]
    assert y == atlas.ATLAS_Y + 1 and cells[x, y, z] == "end_gateway"
    assert cells[x + 1, y, z + 1] == "red_concrete" and cells[x - 1, y, z] == "red_concrete"
    sx, _, sz = second["at"]
    assert max(abs(sx - x), abs(sz - z)) >= 3  # its pad was moved clear of the first


def test_a_build_s_colour_is_what_its_top_looks_like():
    assert atlas.colour("red_nether_bricks") == "red"
    assert atlas.colour("light_blue_concrete") == "light_blue"
    assert atlas.colour("smooth_quartz") == "white"
    assert atlas.colour("orange_terracotta") == "orange" and atlas.colour("grass_block") is None


def test_the_hall_is_one_south_facing_grid():
    cells = {(atlas.HALL[0], atlas.ATLAS_Y, atlas.HALL[1]): "glass"}
    origin, size, local = atlas.to_local(cells)
    (x0, y0, z0), (x1, y1, z1) = atlas.hall_box()
    assert size == (x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1)
    (r, u, f), = local
    assert (origin[0] - r, origin[1] + u, origin[2] + f) == (atlas.HALL[0], atlas.ATLAS_Y, atlas.HALL[1])


def test_portals_stand_on_the_map_not_on_the_hall_s_empty_air():
    cells, portals, landing = atlas.hall(Flat(), [
        {"id": 8, "go": 8, "lo": [-300, 60, 0], "hi": [-260, 100, 40], "facing": "north"}])
    (x, y, z), = [p["at"] for p in portals]
    assert y == atlas.ATLAS_Y + 1 and cells[x, y, z] == "end_gateway"
