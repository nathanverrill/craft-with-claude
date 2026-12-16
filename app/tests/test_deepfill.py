"""Solid ground under land written offline (bridge/deepfill.py)."""

import argparse

import pytest

from bridge import anvil, deepfill, ledger, stats
from bridge.region import World
from tests.test_anvil import make_world


def args(region, box, **kw):
    x1, z1, x2, z2 = box
    base = dict(x1=x1, z1=z1, x2=x2, z2=z2, dry_run=False, server_stopped=True, region_dir=str(region),
                say=None, workers=1)
    base.update(kw)
    return argparse.Namespace(**base)


def column(world, x, z, top=80):
    return [world.block(x, y, z).partition("[")[0] for y in range(-64, top)]


def test_shell_over_air_is_filled_to_bedrock(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    # a 6-block shell in a chunk made new by the writer: air below it, down to the void
    anvil.write_cells(region, {(x, y, z): "grass_block" if y == 65 else "dirt"
                               for x in range(16) for z in range(16) for y in range(60, 66)})
    fig = deepfill.run(args(region, (0, 0, 15, 15)))
    w = World(region)
    col = column(w, 3, 7)
    assert col[0] == "bedrock"
    assert all(b.startswith("deepslate") or b == "tuff" for b in col[1:64])
    assert all(b in ("stone", "granite", "diorite", "andesite") or b.endswith("_ore") for b in col[64:124])
    assert col[124:130] == ["dirt"] * 5 + ["grass_block"] and col[130] == "air"
    assert fig["filled"] == 256 and fig["cells"] == 256 * 124
    # sparse ores, a few percent
    kinds = fig["kinds"]
    ores = sum(n for k, n in kinds.items() if k.endswith("_ore"))
    assert 0.002 < ores / fig["cells"] < 0.08
    entry = ledger.find()
    assert entry["name"].startswith("deepfill 0 0 15 15") and entry["undo"] is None
    put = [e for e in stats.read(stats.EVENTS) if e["kind"] == "blocks"][-1]
    assert put["transport"] == "region" and put["cell_count"] == 256 * 124 and put["label"] == "deepfill 0 0 15 15"
    # again: nothing left to fill
    again = deepfill.run(args(region, (0, 0, 15, 15)))
    assert again["cells"] == 0 and again["generated"] == 256


def test_generated_land_with_bedrock_is_left_alone(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    cells = {(x, -64, z): "bedrock" for x in range(16) for z in range(16)}
    cells.update({(x, 62, z): "grass_block" for x in range(16) for z in range(16)})  # a cave between
    anvil.write_cells(region, cells)
    fig = deepfill.run(args(region, (0, 0, 15, 15)))
    assert fig["cells"] == 0 and fig["generated"] == 256
    w = World(region)
    assert w.block(4, -63, 4) == "air" and w.block(4, 61, 4) == "air"


def test_water_and_hollows_above_stay(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    cells = {(x, y, 0): "water" for x in range(4) for y in range(55, 63)}  # a sea: water is the lowest block
    cells.update({(5, 70, 0): "stone", (5, 64, 0): "stone"})  # a hollow between 65 and 69
    anvil.write_cells(region, cells)
    fig = deepfill.run(args(region, (0, 0, 15, 15)))
    w = World(region)
    assert w.block(1, 54, 0) != "air" and w.block(1, -64, 0) == "bedrock"
    assert all(w.block(1, y, 0) == "water" for y in range(55, 63)) and w.block(1, 63, 0) == "air"
    assert w.block(5, 63, 0) != "air" and all(w.block(5, y, 0) == "air" for y in range(65, 70))
    assert fig["filled"] == 5 and fig["void"] == 251
    assert w.block(9, 0, 9) == "air"  # open void: left alone


def test_box_edge_and_partial_section(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(x, 5, z): "dirt" for x in range(16) for z in range(16)})
    deepfill.run(args(region, (0, 0, 7, 15)))
    w = World(region)
    assert w.block(7, 4, 3) != "air" and w.block(8, 4, 3) == "air"
    assert w.block(7, 0, 3) != "air" and w.block(7, -1, 3) != "air"


def test_dry_run_writes_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(0, 60, 0): "dirt"})
    fig = deepfill.run(args(region, (0, 0, 15, 15), dry_run=True, server_stopped=False))
    assert fig["cells"] == 124
    assert World(region).block(0, 0, 0) == "air" and ledger.find() is None


def test_refuses_while_the_server_runs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("BRIDGE_OFFLINE", raising=False)
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(0, 60, 0): "dirt"})
    with pytest.raises(SystemExit, match="offline window|server-stopped"):
        deepfill.run(args(region, (0, 0, 15, 15), server_stopped=False))
    monkeypatch.setattr(anvil, "is_live", lambda d: True)
    monkeypatch.setattr(anvil, "server_answers", lambda: True)
    monkeypatch.setenv("BRIDGE_OFFLINE", "1")
    with pytest.raises(SystemExit, match="still running"):
        deepfill.run(args(region, (0, 0, 15, 15), server_stopped=False))
    assert World(region).block(0, 0, 0) == "air"


def test_in_parallel_across_region_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(x, 70, 0): "stone" for x in (-1, 0, 511, 512)})
    fig = deepfill.run(args(region, (-1, 0, 512, 0), workers=2))
    assert fig["regions"] == 3 and fig["filled"] == 4
    w = World(region)
    assert all(w.block(x, -64, 0) == "bedrock" for x in (-1, 0, 511, 512))
