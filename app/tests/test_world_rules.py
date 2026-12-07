"""WORLD_CONFIG.md's rules that the bridge enforces itself."""
import pytest

from bridge.__main__ import read_commands
from bridge.geometry import world_block, world_command


@pytest.mark.parametrize("block, held", [
    ("oak_leaves", "oak_leaves[persistent=true]"),
    ("minecraft:birch_leaves[distance=3,persistent=false]", "birch_leaves[distance=3,persistent=true]"),
    ("cherry_leaves[persistent=true]", "cherry_leaves[persistent=true]"),
    ("stone_bricks", "stone_bricks"),
    ("oak_stairs[facing=south]", "oak_stairs[facing=south]"),
])
def test_leaves_are_made_persistent(block, held):
    assert world_block(block) == held


@pytest.mark.parametrize("block", ["light", "light[level=15]", "minecraft:structure_void",
                                   "command_block", "repeating_command_block"])
def test_blocks_the_world_does_not_allow_are_refused(block):
    with pytest.raises(ValueError, match="WORLD_CONFIG"):
        world_block(block)


def test_a_replace_filter_is_left_to_match_what_is_there():
    assert (world_command("fill 0 0 0 2 2 2 oak_leaves replace oak_leaves")
            == "fill 0 0 0 2 2 2 oak_leaves[persistent=true] replace oak_leaves")
    assert world_command("setblock 1 2 3 acacia_leaves keep") == "setblock 1 2 3 acacia_leaves[persistent=true] keep"


def test_a_command_file_is_held_to_the_rules(tmp_path):
    ok = tmp_path / "ok.txt"
    ok.write_text("setblock 0 64 0 oak_leaves\nfill 0 64 0 1 64 1 stone\n")
    assert read_commands(str(ok)) == ["setblock 0 64 0 oak_leaves[persistent=true]", "fill 0 64 0 1 64 1 stone"]
    bad = tmp_path / "bad.txt"
    bad.write_text("setblock 0 64 0 light\n")
    with pytest.raises(SystemExit, match="light blocks"):
        read_commands(str(bad))
