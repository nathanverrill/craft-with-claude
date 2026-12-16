"""The F1 atlas: a subway map of the circuits in the sky, a station to each pole position."""
import json
from pathlib import Path

from bridge import atlas, compass, f1_atlas as A

PLOTS = json.loads((Path(__file__).parent.parent / "generators/f1_plots.json").read_text())["plots"]


def test_every_plot_is_a_station_in_a_region():
    where = A.stations(A.grid(PLOTS))
    assert len(PLOTS) == 25 and set(where) == {p["code"] for p in PLOTS}
    assert set(A.SLUGS) == set(where) == set(A.REGION_OF)


def test_stations_and_their_plates_do_not_overlap():
    where = A.stations(A.grid(PLOTS))
    side = A.sides(where, set())
    prints = {c: A.footprint(where[c], side[c]) for c in where}
    for a in where:
        for b in where:
            if a < b:
                assert not prints[a] & prints[b], (a, b)


def test_stations_keep_the_plots_directions():
    """A station is never east of one its plot is west of, nor north of one its plot is
    south of; and plots well apart on an axis stay apart on the map."""
    where = A.stations(A.grid(PLOTS))
    by = {p["code"]: p["centre"] for p in PLOTS}
    for a in by:
        for b in by:
            for axis in (0, 1):
                d = by[b][axis] - by[a][axis]
                m = where[b][axis] - where[a][axis]
                assert m * d >= 0, (a, b, axis)
                if abs(d) >= 2 * A.UNIT and abs(d) > abs(by[b][1 - axis] - by[a][1 - axis]):
                    assert m != 0, (a, b, axis)


def test_the_lines_join_every_station_by_region():
    where = A.stations(A.grid(PLOTS))
    links = A.edges(where)
    assert len(links) == len(where) - 1  # a tree: every station reachable
    for a, b, block in links:
        if A.REGION_OF[a] == A.REGION_OF[b]:
            assert block == A.REGIONS[A.REGION_OF[a]][0]
    assert any("RWA" in (a, b) and block == "yellow_concrete" for a, b, block in links)


def test_routes_run_straight_or_at_45_degrees():
    path = A.route((0, 0), (10, 4), True)
    assert path[0] == (0, 0) and path[-1] == (10, 4)
    assert all(max(abs(x2 - x1), abs(z2 - z1)) == 1 for (x1, z1), (x2, z2) in zip(path, path[1:]))


def test_the_hall_has_a_gateway_per_station_and_stays_clear_of_the_other_atlas_and_circuits():
    cells, gates, landing = A.hall(PLOTS, {"MON": "north"})
    assert len(gates) == 25 and all(cells[tuple(g)] == "end_gateway" for g in gates.values())
    (x0, y0, z0), (x1, y1, z1) = A.hall_box(A.grid(PLOTS))
    assert 280 <= y0 and y1 <= 300
    assert cells[landing[0], A.F1_Y, landing[2]] == "gold_block"
    (ax0, _, az0), (ax1, _, az1) = atlas.hall_box()
    assert x0 > ax1 or x1 < ax0 or z0 > az1 or z1 < az0
    for p in PLOTS:  # every circuit's plot is far from spawn
        assert abs(p["centre"][0] - x0) > 1000 or abs(p["centre"][1] - z0) > 1000


def test_a_station_s_alcove_opens_behind_the_race_direction():
    cells, gates, _ = A.hall(PLOTS, {"MON": "north"})
    x, y, z = gates["MON"]
    wall = A.REGIONS["Europe"][0]
    assert cells[x, y + 1, z - 1] == wall  # ahead (north) is closed
    assert cells[x - 1, y + 1, z] == wall and cells[x + 1, y + 1, z] == wall
    assert cells[x, y + 1, z + 1] == "air"  # walk in from the south, facing north


def test_the_plate_spells_the_code_in_block_letters():
    plate = A.letters("MON", (0, 0))
    assert len(plate) == A.PLATE[0] * A.PLATE[1]
    assert plate[1, 1] == "black_concrete" and plate[2, 1] == "white_concrete"  # M's top row "#...#"


def test_the_f1_compass_goes_to_the_f1_atlas():
    made = compass.f1_atlas_item([354, 289, 636])
    assert "F1 atlas" in made and "cwc_build:-1" in made and "pos:[I;354,289,636]" in made

    class Server:
        def command(self, c):
            if c.startswith("scoreboard players get"):
                return "steve has 1 [cwc_compass]"
            if c.endswith("SelectedItemSlot"):
                return "steve has the following entity data: 0"
            if "Inventory" in c:
                return "steve has the following entity data: -1"
            return ""
    assert compass.used(Server(), "steve") == compass.F1_ATLAS


class Ground:
    """A flat field at y 100 with a concrete track along x = 0."""
    def block(self, x, y, z):
        if y == 100:
            return "gray_concrete" if abs(x) <= 6 else "grass_block"
        return "air" if y > 100 else "dirt"


def test_the_way_back_stands_on_ground_off_the_track():
    path = [(0.0, float(z)) for z in range(-100, 100)]
    x, y, z = A.back_spot(Ground(), [3, 101, 0], path, clear=12)
    assert y == 101 and abs(x) >= 12
