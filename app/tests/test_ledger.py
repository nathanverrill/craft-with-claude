import math

from bridge import ledger
from bridge.__main__ import look_target
from bridge.geometry import cell_commands


class FakeWorld:
    def __init__(self, cells=None):
        self.cells = cells or {}

    def block(self, x, y, z):
        return self.cells.get((x, y, z), "air")


def test_snapshot_holds_only_what_the_commands_touch():
    world = FakeWorld({(1, 64, 1): "grass_block", (9, 64, 9): "stone"})
    cells = ledger.snapshot(world, ["fill 0 64 0 2 65 2 stone", "setblock 5 70 5 glass", "say hi"])
    assert len(cells) == 19 and cells[1, 64, 1] == "grass_block" and cells[5, 70, 5] == "air"
    assert ledger.snapshot(world, ["fill 0 0 0 9 9 9 stone"], limit=999) is None


def test_record_find_undo_round_trip(tmp_path):
    index, undo = tmp_path / "index.json", tmp_path / "undo"
    before = {(0, 64, 0): "grass_block", (0, 65, 0): "air"}
    entry = ledger.record(((0, 64, 0), (0, 65, 0)), before, name="Stone hut", origin=(0, 64, 0),
                          facing="east", spec="0 0 0 0 1 0 stone", index=index, undo_dir=undo)
    ledger.record(((5, 64, 5), (6, 64, 6)), {}, name="Arch", index=index, undo_dir=undo)
    assert ledger.find(index=index)["name"] == "Arch"
    found = ledger.find("hut", index=index)
    assert found["id"] == entry["id"] and found["facing"] == "east"
    assert ledger.find("#1", index=index)["name"] == "Stone hut"
    assert ledger.find("castle", index=index) is None
    assert ledger.load_cells(found["undo"][0]) == before
    assert cell_commands(ledger.load_cells(found["undo"][0])) == [
        "setblock 0 64 0 grass_block", "setblock 0 65 0 air"]
    ledger.remove(found["id"], index=index)
    assert [e["name"] for e in ledger.entries(index)] == ["Arch"]
    assert not list(undo.glob("1-*"))


def test_steps_of_one_request_are_one_build(tmp_path):
    index, undo = tmp_path / "index.json", tmp_path / "undo"
    first = ledger.record(((0, 64, 0), (9, 70, 9)), {(0, 64, 0): "dirt"}, name="Castle",
                          index=index, undo_dir=undo)
    ledger.record(((0, 64, 0), (9, 90, 20)), {(0, 80, 0): "air"}, name="ignored",
                  into=first["id"], index=index, undo_dir=undo)
    (entry,) = ledger.entries(index)
    assert entry["name"] == "Castle" and entry["hi"] == [9, 90, 20] and len(entry["undo"]) == 2
    ledger.record(((0, 64, 0), (1, 65, 1)), None, name="x", into=first["id"],
                  index=index, undo_dir=undo)  # a step too big to snapshot
    assert ledger.entries(index)[0]["undo"] is None


class Ground:
    """A flat world: everything at or below y=63 is solid."""

    def command(self, cmd):
        y = int(cmd.split()[4])
        return "Test passed" if y <= 63 else "Test failed"


def test_look_target_is_the_block_under_the_crosshair():
    # Standing at 0 64 0, facing south (+z), looking 45 degrees down.
    hit, before = look_target(Ground(), (0.5, 64.0, 0.5), 0.0, 45.0)
    assert hit[1] == 63 and before[1] == 64
    assert hit[0] == 0 and 1 <= hit[2] <= 3 and math.dist(hit, before) == 1
    assert look_target(Ground(), (0.5, 64.0, 0.5), 0.0, -30.0) is None  # at the sky


def test_a_step_asked_in_the_same_words_joins_its_build_until_it_goes_quiet(tmp_path, monkeypatch):
    index, undo = tmp_path / "index.json", tmp_path / "undo"
    first = ledger.record(((0, 64, 0), (1, 64, 1)), {}, name="a typewriter", say="a typewriter",
                          index=index, undo_dir=undo)
    ledger.record(((50, 64, 0), (51, 64, 1)), {}, name="a narwhal", say="a narwhal", index=index, undo_dir=undo)
    assert ledger.recent("a typewriter", index=index)["id"] == first["id"]  # another build ran in between
    assert ledger.recent("a castle", index=index) is None and ledger.recent(None, index=index) is None
    later = first["time"] + ledger.JOIN + 5
    assert ledger.recent("a typewriter", index=index, now=later) is None  # a new one, much later
