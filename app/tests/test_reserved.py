"""The circuit reservation: no bridge write may enter a reserved column (bridge/reserved.py)."""

import gzip

import pytest

from bridge import anvil, reserved
from bridge.anvil import COMPOUND, INT, STRING, write_nbt
from bridge.region import World


def make_world(root):
    root.mkdir(parents=True, exist_ok=True)
    level = write_nbt("", (COMPOUND, {"Data": (COMPOUND, {"DataVersion": (INT, 5023), "LevelName": (STRING, "t")})}))
    (root / "level.dat").write_bytes(gzip.compress(level))
    region = root / "dimensions" / "minecraft" / "overworld" / "region"
    region.mkdir(parents=True)
    return region


@pytest.fixture
def world(tmp_path, monkeypatch):
    """A world `wtest` whose reservation is a 3-wide strip (class 1) at x 10..12, z 0..19, with a perimeter round it."""
    monkeypatch.setenv("BRIDGE_RESERVATION_DIR", str(tmp_path / "masks"))
    monkeypatch.setenv("LEVEL", "wtest")
    reserved._cache.clear()
    cols, rows, x0, z0 = 9, 24, 7, -2
    data = bytearray(cols * rows)
    for z in range(-1, 21):
        for x in range(9, 14):
            inside = 10 <= x <= 12 and 0 <= z <= 19
            data[(z - z0) * cols + (x - x0)] = 1 if inside else 255
    reserved.save("wtest", {"x0": x0, "z0": z0, "cols": cols, "rows": rows, "values": {"1": "circuit", "255": "perimeter"}}, bytes(data))
    yield make_world(tmp_path / "wtest")
    reserved._cache.clear()


def test_mask_says_which_columns_are_reserved(world):
    m = reserved.mask()
    assert m.kind(11, 5) == 1 and m.kind(9, 5) == 255 and m.kind(8, 5) == 0 and m.kind(500, 500) == 0
    assert m.in_box(0, 0, 100, 0) == {1: 3, 255: 2}
    assert not m.in_box(0, 30, 100, 40)


def test_region_writer_refuses_the_whole_write_and_writes_nothing(world):
    w = anvil.Writer(world)
    cells = {(x, 64, 5): "stone" for x in range(0, 16)}          # a wall across the strip
    with pytest.raises(reserved.Reserved) as e:
        w.write(cells, keep_before=False)
    assert e.value.report["by_class"] == {"circuit": 3, "perimeter": 2} and e.value.report["columns"] == 5
    assert w.save() == 0                                         # not clipped to fit: nothing at all went in
    w.write({(x, 64, 5): "stone" for x in range(0, 9)}, keep_before=False)   # beside it is fine
    w.save()
    assert World(world).block(8, 64, 5) == "stone"


def test_whole_height_is_reserved_and_air_is_a_write_too(world):
    for y in (-64, 0, 319):
        with pytest.raises(reserved.Reserved):
            anvil.Writer(world).write({(11, y, 3): "air"}, keep_before=False)


def test_only_the_marker_pass_writes_inside(world):
    w = anvil.Writer(world)
    with reserved.marking():
        w.write({(11, 64, 3): "yellow_concrete"}, keep_before=False)
    w.save()
    assert World(world).block(11, 64, 3) == "yellow_concrete"
    with pytest.raises(reserved.Reserved):
        anvil.Writer(world).write({(11, 65, 3): "stone"}, keep_before=False)


def test_generated_commands_are_checked_box_by_box(world):
    reserved.check_commands(["fill 0 64 0 8 70 19 stone", "setblock 20 64 5 stone"])
    with pytest.raises(reserved.Reserved):
        reserved.check_commands(["fill 0 64 0 8 70 19 stone", "fill 0 200 5 30 200 5 glass"])   # a bridge high over it
    with pytest.raises(reserved.Reserved):
        reserved.check_commands(["setblock 13 -60 20 stone"])    # the perimeter, underground


def test_a_command_by_hand_must_be_checkable(world):
    reserved.check_raw("time set day")
    reserved.check_raw("setblock 30 64 5 stone")
    reserved.check_raw("clone 30 64 30 32 66 32 40 64 40")
    with pytest.raises(reserved.Reserved):
        reserved.check_raw("clone 30 64 30 32 66 32 9 64 3")     # lands on the strip
    with pytest.raises(SystemExit):
        reserved.check_raw("setblock ~ ~ ~ stone")
    with pytest.raises(SystemExit):
        reserved.check_raw("execute at Someone run fill ~ ~ ~ ~5 ~ ~5 stone")
    with pytest.raises(SystemExit):
        reserved.check_raw("place template minecraft:hut 0 64 0")


def test_a_world_without_a_mask_is_not_held_back(tmp_path, monkeypatch):
    monkeypatch.setenv("BRIDGE_RESERVATION_DIR", str(tmp_path / "none"))
    monkeypatch.setenv("LEVEL", "plain")
    reserved._cache.clear()
    region = make_world(tmp_path / "plain")
    w = anvil.Writer(region)
    w.write({(11, 64, 3): "stone"}, keep_before=False)
    reserved.check_commands(["fill 0 64 0 30 64 30 stone"])
    reserved.check_raw("setblock ~ ~ ~ stone")
    reserved._cache.clear()
