"""`bridge clearance`: low places over ways, from synthetic columns."""

import struct

from bridge.clearance import classify, column_cells, scan_blocks, unpack

GROUND = 67  # grass on top of stone and dirt everywhere not carved


def world(cells: dict):
    """A block getter: the given cells, else ground (stone, dirt, grass) up to GROUND."""
    def block(x, y, z):
        if (x, y, z) in cells:
            return cells[x, y, z]
        if y < GROUND - 3:
            return "stone"
        return "dirt" if y < GROUND else "grass_block" if y == GROUND else "air"
    return block


def tunnel(air: int) -> dict:
    """A road tunnel along x through the hill: floor at y 60, 3 wide, open
    cuttings at both ends, `air` blocks of air under a stone brick ceiling."""
    cells = {}
    for x in range(-6, 26):
        covered = 0 <= x < 20
        for z in range(-1, 4):
            wall = z in (-1, 3)
            if not covered and wall:
                continue
            cells[x, 60, z] = "stone_bricks" if wall else "gray_concrete"
            for y in range(61, GROUND + 1):
                if covered and y == 61 + air:
                    cells[x, y, z] = "stone_bricks"
                elif covered and y > 61 + air:
                    break
                else:
                    cells[x, y, z] = "stone_bricks" if wall else "air"
        if not covered:  # the cutting: open to the sky, banks of stone beside it
            for y in range(61, GROUND + 1):
                cells[x, y, -1] = cells[x, y, 3] = "air"
    return cells


def test_a_tunnel_with_4_air_is_found():
    spots, _ = scan_blocks(world(tunnel(4)), (-8, -4, 28, 6), 55, 75)
    assert len(spots) == 1
    s = spots[0]
    assert s["least_air"] == 4 and s["kind"] == "tunnel" and s["along"] == "x"
    assert s["box"] == [0, 60, 0, 19, 60, 2]
    assert s["below"] == {"gray_concrete": 60} and s["above"] == {"stone_bricks": 60}


def test_a_tunnel_with_5_air_is_not():
    spots, _ = scan_blocks(world(tunnel(5)), (-8, -4, 28, 6), 55, 75)
    assert spots == []


def test_a_natural_overhang_over_a_path_is_not():
    cells = {}
    for x in range(0, 12):  # a path along a cliff foot, under a stone ledge 3 above
        for z in range(0, 3):
            cells[x, 60, z] = "dirt_path"
            for y in range(61, 64):
                cells[x, y, z] = "air"
    spots, _ = scan_blocks(world(cells), (-2, -2, 14, 5), 55, 75)
    assert spots == []


def test_a_room_inside_a_building_is_not():
    """A 9 x 9 room with a stone brick floor and a ceiling 4 above, on open
    ground; a door in each end wall."""
    cells = {}
    for x in range(-10, 20):
        for z in range(-10, 20):
            for y in range(60, GROUND + 1):
                cells[x, y, z] = "grass_block" if y == 60 else "air"
    for x in range(0, 11):
        for z in range(0, 11):
            wall = x in (0, 10) or z in (0, 10)
            cells[x, 60, z] = "stone_bricks"
            for y in range(61, 65):
                cells[x, y, z] = "oak_planks" if wall else "air"
            cells[x, 65, z] = "oak_planks"
    for x in (0, 10):  # doors, one block wide, two high
        cells[x, 61, 5] = cells[x, 62, 5] = "air"
    spots, left = scan_blocks(world(cells), (-3, -3, 13, 13), 55, 75)
    assert spots == []
    assert left["enclosed (a room)"] == 1


def test_a_gantry_over_a_road_and_a_gateway_in_a_wall():
    cells = {}
    for x in range(-10, 30):
        for z in range(-10, 20):
            for y in range(60, GROUND + 1):
                cells[x, y, z] = ("black_concrete" if 0 <= z <= 6 else "grass_block") if y == 60 else "air"
    for z in range(-2, 9):  # a gantry beam over the road, 4 air under it, on posts
        cells[5, 65, z] = "iron_block"
        if z in (-2, 8):
            for y in range(61, 65):
                cells[5, y, z] = "iron_bars"
    for z in range(-10, 20):  # a wall across the road further on, a gateway 5 wide through it
        for y in range(61, 70):
            if not (0 <= z <= 4 and y <= 64):
                cells[20, y, z] = "stone_bricks"
    kinds = sorted(s["kind"] for s in scan_blocks(world(cells), (-5, -5, 25, 15), 55, 75)[0])
    assert kinds == ["gantry", "opening"]


def test_classes():
    assert classify("minecraft:gray_concrete") == b"w"
    assert classify("dirt_path") == b"p"
    assert classify("gravel") == b"g"  # a path underfoot, natural overhead
    assert classify("oak_leaves[distance=1,persistent=true]") == b"t"
    assert classify("glass") == classify("oak_fence[east=true]") == classify("stone_slab[type=bottom]") == b"s"
    assert classify("short_grass") == classify("wall_torch[facing=north]") == classify("cave_air") == b"."
    assert classify("stone") == classify("grass_block[snowy=false]") == b"n"


def test_a_column_under_glass_counts_glass_as_ceiling():
    names = ["stone", "polished_andesite", "air", "air", "air", "glass", "air"]
    low, opened = column_cells(b"".join(classify(n) for n in names), 60, 5, lambda y: names[y - 60])
    assert [(c["y"], c["air"], c["above"]) for c in low] == [(61, 3, "glass")]
    assert opened == [65]


def test_unpack_reads_packed_indices():
    size, bits = 20, 5  # 12 indices a long, the top 4 bits unused
    values = [(i * 7) % size for i in range(4096)]
    longs = []
    for k in range(0, 4096, 12):
        v = 0
        for j, idx in enumerate(values[k:k + 12]):
            v |= idx << (j * bits)
        longs.append(v)
    raw = struct.pack(f">{len(longs)}Q", *longs)
    assert list(unpack(raw, size)) == values


# ---------------------------------------------------------------- what is a passage yet not ridden under

def flat(x0, x1, z0, z1, top=60):
    """Open grass at y `top` over the area, air above it to the ground's height."""
    cells = {}
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            for y in range(top, GROUND + 1):
                cells[x, y, z] = "grass_block" if y == top else "air"
    return cells


def house_with_eave(under: str, beyond: str) -> dict:
    """A 12 x 6 shop (walls 61..64, roof at 65) whose roof juts 1 block out
    over its front (z -1), 4 air under it; `under` is laid under the eave and
    `beyond` from z -2 to -7."""
    cells = flat(-10, 22, -15, 15)
    for x in range(0, 12):
        for z in range(0, 6):
            for y in range(61, 65):
                cells[x, y, z] = "bricks"
        for z in range(-1, 7):
            cells[x, 65, z] = "spruce_planks"
        cells[x, 60, -1] = under
        for z in range(-7, -1):
            cells[x, 60, z] = beyond
    return cells


def test_an_eave_along_a_wall_over_a_footpath_is_left_out():
    spots, left = scan_blocks(world(house_with_eave("smooth_stone", "grass_block")), (-5, -10, 17, 10), 55, 75)
    assert spots == []
    assert left["eave or verandah along a wall"] == 1


def test_an_awning_over_a_street_is_kept():
    spots, left = scan_blocks(world(house_with_eave("black_concrete", "black_concrete")), (-5, -10, 17, 10), 55, 75)
    assert len(spots) == 1 and spots[0]["box"] == [0, 60, -1, 11, 60, -1]
    assert "eave or verandah along a wall" not in left


def test_an_upper_storey_is_left_out():
    """Two storeys: a shut ground floor (one door), and over it a floor of
    smooth stone at y 64, open at both ends onto roofless terraces."""
    cells = flat(-10, 20, -10, 20)
    for x in range(-3, 13):
        for z in range(0, 10):
            inside = 0 <= x <= 9
            wall = inside and (x in (0, 9) or z in (0, 9))
            cells[x, 60, z] = "stone_bricks" if inside else "grass_block"
            for y in range(61, 64):
                cells[x, y, z] = "oak_planks" if wall or not inside else "air"
            cells[x, 64, z] = "smooth_stone"
            for y in range(65, 68):
                cells[x, y, z] = "oak_planks" if inside and z in (0, 9) else "air"
            if inside:
                cells[x, 68, z] = "oak_planks"
    cells[0, 61, 5] = cells[0, 62, 5] = "air"  # the ground floor's door
    spots, left = scan_blocks(world(cells), (-6, -3, 16, 13), 55, 75)
    assert spots == []
    assert left["room (an upper storey)"] == 1


def hall(floor_outside: str, floor_inside: str) -> dict:
    """A 12 x 12 hall (walls 61..64, roof at 65, 4 air inside) with a doorway
    3 wide in its west and east walls."""
    cells = flat(-10, 22, -10, 22)
    for x in range(0, 12):
        for z in range(0, 12):
            wall = x in (0, 11) or z in (0, 11)
            cells[x, 60, z] = floor_inside
            for y in range(61, 65):
                cells[x, y, z] = "stone_bricks" if wall and not (x in (0, 11) and 4 <= z <= 6) else "air"
            cells[x, 65, z] = "stone_bricks"
    for x in list(range(-8, 0)) + list(range(12, 20)):
        for z in range(4, 7):
            cells[x, 60, z] = floor_outside
    return cells


def test_a_hall_with_two_doorways_is_a_room():
    spots, left = scan_blocks(world(hall("grass_block", "polished_andesite")), (-4, -4, 15, 15), 55, 75)
    assert spots == []
    assert left["room (inside a building)"] == 1


def test_a_road_through_a_building_is_kept():
    spots, _ = scan_blocks(world(hall("gray_concrete", "gray_concrete")), (-4, -4, 15, 15), 55, 75)
    assert len(spots) == 1 and spots[0]["least_air"] == 4


def test_a_ledge_under_a_ledge_is_left_out():
    """Balcony slabs on a facade (z 0): one 1 block out at y 68 under the
    next at y 71, running between two roofless balconies."""
    cells = flat(-10, 15, -10, 10)
    for x in range(-4, 10):
        for y in range(61, 76):
            cells[x, y, 0] = "white_concrete"
    for x in range(0, 6):
        cells[x, 68, -1] = cells[x, 71, -1] = "smooth_stone_slab[type=bottom]"
    for x in list(range(-3, 0)) + list(range(6, 9)):
        for z in range(-3, 0):
            cells[x, 68, z] = "smooth_stone_slab[type=bottom]"
    spots, left = scan_blocks(world(cells), (-6, -6, 11, 3), 55, 80)
    assert spots == []
    assert left["ledge (1 block wide)"] == 1


def test_a_garage_door_lintel_over_the_pit_lane_is_kept():
    """A pit building's front wall (z 0) with a door 4 wide whose lintel
    leaves 4 air; the garage behind it is 5 high, the pit lane in front."""
    cells = flat(-10, 20, -12, 12)
    for x in range(-2, 12):
        for z in range(-8, 6):
            cells[x, 60, z] = "gray_concrete"
        for z in range(1, 6):
            cells[x, 66, z] = "white_concrete"
        for y in range(61, 67):
            if not (3 <= x <= 6 and y <= 64):
                cells[x, y, 0] = "white_concrete"
    spots, left = scan_blocks(world(cells), (-5, -10, 15, 8), 55, 75)
    assert len(spots) == 1 and spots[0]["box"] == [3, 60, 0, 6, 60, 0]
