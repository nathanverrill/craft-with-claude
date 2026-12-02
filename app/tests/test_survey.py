import struct
import zlib

import pytest

from bridge.geometry import Box, cell_commands, check_command, local_to_world, to_world
from bridge.region import World, block_name, parse_nbt, section_blocks
from bridge.survey import png, survey


def test_local_to_world_matches_boxes():
    for forward in ((0, 1), (-1, 0), (0, -1), (1, 0)):
        lo, hi = to_world(Box(3, 2, 5, 3, 2, 5, "stone"), (10, 64, -7), forward)
        assert lo == hi == local_to_world((10, 64, -7), forward, 3, 2, 5)


def test_cells_merge_into_one_fill():
    cells = {(x, y, z): "stone" for x in range(4) for y in range(64, 67) for z in range(5)}
    assert cell_commands(cells) == ["fill 0 64 0 3 66 4 stone"]


def test_cells_keep_blocks_apart_and_go_bottom_up():
    cells = {(0, 70, 0): "glass", (0, 64, 0): "stone", (1, 64, 0): "stone", (5, 64, 0): "stone"}
    assert cell_commands(cells) == [
        "fill 0 64 0 1 64 0 stone", "setblock 5 64 0 stone", "setblock 0 70 0 glass"]


def test_cells_split_under_fill_limit():
    cells = {(x, 64, z): "stone" for x in range(40) for z in range(40)}
    cmds = cell_commands(cells)
    assert len(cmds) == 4
    assert all(check_command(c) is None for c in cmds)


@pytest.mark.parametrize("cmd", [
    "fill 0 64 0 3 66 4 stone",
    "fill -5 64 -3 3 66 4 minecraft:oak_stairs[facing=east,half=top] replace air",
    "fill 0 64 0 3 66 4 air replace #minecraft:leaves",
    "setblock 1 -60 1 oak_log[axis=y]",
    "setblock 1 70 1 lantern[hanging=true] keep",
])
def test_generated_commands_allowed(cmd):
    assert check_command(cmd) is None


@pytest.mark.parametrize("cmd", [
    "stop", "op someone", "fill 0 64 0 3 66 4 stone\nstop", "setblock ~ ~ ~ stone",
    "setblock 1 70 1 chest{Items:[]}", "execute run fill 0 0 0 1 1 1 stone",
    "fill 0 0 0 40 40 40 stone", "summon tnt 0 64 0", "fill 0 64 0 3 66 4 stone; stop",
])
def test_generated_commands_refused(cmd):
    assert check_command(cmd) is not None


def test_palette_entry_forms():
    assert block_name("minecraft:stone") == "stone"
    assert block_name({"": "minecraft:dirt"}) == "dirt"
    assert block_name({"id": "minecraft:lava", "properties": {"level": "8"}}) == "lava[level=8]"
    old = {"Name": "minecraft:oak_log", "Properties": {"axis": "y"}}
    assert block_name(old) == "oak_log[axis=y]"


def test_section_unpacking():
    assert section_blocks(["air"], None) == ["air"] * 4096
    # 4 bits per block, 16 blocks per long: block 1 is palette index 1.
    data = [1 << 4] + [0] * 255
    blocks = section_blocks(["air", "stone"], data)
    assert blocks[1] == "stone" and blocks.count("stone") == 1


def _nbt_string(s):
    return struct.pack(">H", len(s)) + s.encode()


def _region_with_one_chunk(tmp_path):
    """A region file holding chunk 0,0: stone below y=64, air above."""
    def section(y, name):
        return (b"\x03" + _nbt_string("Y") + struct.pack(">i", y)
                + b"\x0a" + _nbt_string("block_states")
                + b"\x09" + _nbt_string("palette") + b"\x08" + struct.pack(">i", 1)
                + _nbt_string(name) + b"\x00" + b"\x00")
    body = (b"\x0a" + _nbt_string("")
            + b"\x09" + _nbt_string("sections") + b"\x0a" + struct.pack(">i", 2)
            + section(3, "minecraft:stone") + section(4, "minecraft:air") + b"\x00")
    packed = zlib.compress(body)
    chunk = struct.pack(">i", len(packed) + 1) + b"\x02" + packed
    header = bytearray(8192)
    header[0:4] = (2).to_bytes(3, "big") + b"\x01"
    (tmp_path / "r.0.0.mca").write_bytes(bytes(header) + chunk.ljust(4096, b"\x00"))
    return World(tmp_path)


def test_world_reads_blocks_and_missing_chunks(tmp_path):
    world = _region_with_one_chunk(tmp_path)
    assert parse_nbt(b"\x0a\x00\x00\x00") == {}
    assert world.block(5, 63, 9) == "stone"
    assert world.block(5, 64, 9) == "air"
    assert world.block(500, 63, 9) == "air"  # never generated


def test_survey_grid(tmp_path):
    world = _region_with_one_chunk(tmp_path)
    site = survey(world, (8, 64, 2), (0, 1), width=5, depth=4, below=8, above=8)
    assert len(site["ground"]) == 4 and len(site["ground"][0]) == 5
    assert {y for row in site["ground"] for y in row} == {63}
    assert site["ground_block"][0][0] == "stone"
    assert not any(w for row in site["water"] for w in row)


def test_png_header_and_size():
    data = png([[(255, 0, 0), (0, 255, 0)]], scale=3)
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == (6, 3)


def test_example_generator_follows_the_ground(tmp_path):
    from generators.example import build

    site = survey(_region_with_one_chunk(tmp_path), (8, 64, 2), (0, 1), width=9, depth=6,
                  below=8, above=8)
    cells = build(site)
    assert cells and min(y for _, y, _ in cells) == 64  # sits on the stone at y=63
    assert all(check_command(c) is None for c in cell_commands(cells))
    assert build(site) == cells  # seeded: a rerun is identical
