import io

import pytest

from bridge.__main__ import spec_boxes
from bridge.geometry import Box, fill_commands


def read(monkeypatch, text):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    return spec_boxes("-")


def test_lines_from_stdin(monkeypatch):
    name, boxes = read(monkeypatch, "# Hut\n0 0 0 4 3 4 oak_planks hollow\n\n2 1 0 2 2 0 air\n")
    assert name == "Hut"
    assert boxes == [Box(0, 0, 0, 4, 3, 4, "oak_planks hollow"), Box(2, 1, 0, 2, 2, 0, "air")]
    assert fill_commands(boxes, (10, 64, 10), (0, 1))[0] == "fill 6 64 10 10 67 14 oak_planks hollow"


def test_replace_mode_and_block_states(monkeypatch):
    _, boxes = read(monkeypatch, "0 0 0 1 1 1 oak_stairs[facing=north] replace minecraft:stone")
    assert boxes[0].block == "oak_stairs[facing=north] replace minecraft:stone"


def test_json_still_works_and_takes_a_mode(tmp_path):
    path = tmp_path / "hat.json"
    path.write_text('{"name": "Hat", "boxes": [{"from": [0, 0, 0], "to": [1, 1, 1], '
                    '"m": "minecraft:stone", "mode": "outline"}]}')
    assert spec_boxes(str(path)) == ("Hat", [Box(0, 0, 0, 1, 1, 1, "stone outline")])


@pytest.mark.parametrize("text", [
    "0 0 0 4 3 4",                        # no block
    "0 0 0 4 3 x stone",                  # not a number
    "0 0 0 4 3 4 stone; stop",            # not a mode
    "0 0 0 4 3 4 stone hollow\nsay hi",   # not a box
    "0 0 0 40 3 4 stone hollow",          # too big to stay one hollow fill
    "",
])
def test_bad_lines_are_refused(monkeypatch, text):
    with pytest.raises(SystemExit):
        read(monkeypatch, text)
