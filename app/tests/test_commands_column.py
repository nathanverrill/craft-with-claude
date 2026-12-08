from bridge.commands import column_runs


def test_a_column_reads_top_down_as_runs_of_one_block():
    world = {y: "minecraft:stone" for y in range(60, 64)} | {64: "minecraft:grass_block[snowy=false]"}
    runs = column_runs(lambda x, y, z: world.get(y, "minecraft:air"), 0, 0, 66, 59)
    assert runs == ["66-65 air", "64 grass_block", "63-60 stone", "59 air"]
