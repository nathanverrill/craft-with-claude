"""The floating-block finder: what counts as grounded (faces only, through any column)."""
from generators.floating import NONE_TOP, afloat, floating, key, scan_chunk, unkey


def world(blocks):
    """A chunk at 0,0 from {(x, y, z): name}: a crust y -62..-61 over empty space."""
    sec = ["air"] * 4096
    for x in range(16):
        for z in range(16):
            for y in range(-62, -60):
                sec[((y + 64) << 8) | (z << 4) | x] = "stone"
    upper = ["air"] * 4096
    for (x, y, z), name in blocks.items():
        target = sec if y < -48 else upper
        target[(((y + 64) % 16) << 8) | (z << 4) | x] = name
    bots, tops, cands = scan_chunk(0, 0, {-4: sec, -3: upper})
    return floating(cands, lambda x, z: (bots[(z << 4) | x], tops[(z << 4) | x]) if 0 <= x < 16 and 0 <= z < 16
                    else (NONE_TOP, NONE_TOP))


def test_key_round_trip():
    for p in [(0, -64, 0), (-3000, 319, 2500), (5, 0, -7)]:
        assert unkey(key(*p)) == p


def test_grounded_and_floating_groups():
    g = -60  # first air layer
    blocks = {}
    for y in range(g, g + 6):  # a post with an arm out at its top, and a lamp under the arm's end
        blocks[2, y, 2] = "stone"
    for x in range(3, 7):
        blocks[x, g + 5, 2] = "iron_block"
    blocks[6, g + 4, 2] = "redstone_lamp"
    for x in (9, 10):  # a roof over a room on two walls: grounded through the walls
        for y in range(g, g + 3):
            blocks[x, y, 9] = "bricks"
    blocks[9, g + 3, 9] = blocks[10, g + 3, 9] = "bricks"
    blocks[11, g + 3, 9] = blocks[12, g + 3, 9] = "bricks"
    blocks[4, g + 8, 12] = "redstone_lamp"  # loose: nothing at all
    blocks[7, g + 6, 2] = "oak_leaves"  # touches the arm only at an edge
    groups = world(blocks)
    assert sorted(len(gr) for gr in groups) == [1, 1]
    loose = sorted(unkey(gr[0]) for gr in groups)
    assert loose == [(4, g + 8, 12), (7, g + 6, 2)]


def test_water_holds_nothing_up():
    g = -60
    blocks = {(5, y, 5): "water" for y in range(g, g + 3)}
    blocks[5, g + 3, 5] = "oak_planks"
    assert [unkey(k) for gr in world(blocks) for k in gr] == [(5, g + 3, 5)]


def test_a_boat_on_water_is_afloat_not_floating():
    water = {(x, 0, 0) for x in range(3)}
    at = lambda x, y, z: "water" if (x, y, z) in water else "air"  # noqa: E731
    assert afloat([key(1, 1, 0)], at)
    assert not afloat([key(1, 5, 0)], at)


def test_mend_joins_an_edge_contact_with_one_block():
    from generators.floating import mend
    group = [key(5, 10, 5)]
    cands = {group[0]: "stone"}
    grounded = lambda x, y, z: (x, y, z) == (6, 9, 5)  # noqa: E731  touches only at an edge
    cells = mend(group, cands, grounded, lambda x, y, z: "air")
    assert len(cells) == 1
    (m,) = cells
    assert m in {(5, 9, 5), (6, 10, 5)}
