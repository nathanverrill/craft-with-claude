import gzip

from bridge.region import parse_nbt
from bridge.structure import export_box


class FakeWorld:
    def block(self, x, y, z):
        if y == 0:
            return "stone"
        return "oak_log[axis=y]" if (x, y, z) == (1, 1, 1) else "air"


def test_export_box_writes_a_structure_file():
    data = parse_nbt(gzip.decompress(export_box(FakeWorld(), (0, 0, 0), (1, 1, 1))))
    assert data["size"] == [2, 2, 2]
    names = [e["Name"] for e in data["palette"]]
    assert names == ["minecraft:stone", "minecraft:air", "minecraft:oak_log"]
    assert data["palette"][2]["Properties"] == {"axis": "y"}
    assert len(data["blocks"]) == 8
    log = next(b for b in data["blocks"] if b["pos"] == [1, 1, 1])
    assert log["state"] == 2


def test_export_is_repeatable():
    box = ((0, 0, 0), (3, 3, 3))
    assert export_box(FakeWorld(), *box) == export_box(FakeWorld(), *box)
