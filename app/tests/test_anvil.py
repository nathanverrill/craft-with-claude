"""Writing blocks straight into region files (bridge/anvil.py, bridge/offline.py)."""

import argparse
import gzip
import json
import subprocess
import sys
import time
import zlib
from pathlib import Path

import pytest

from bridge import anvil, ledger, offline, stats
from bridge.anvil import COMPOUND, INT, STRING, write_nbt
from bridge.region import World, parse_nbt


def make_world(root: Path, version: int = 5023) -> Path:
    """An empty world folder (level.dat only) and its region folder."""
    root.mkdir(parents=True, exist_ok=True)
    level = write_nbt("", (COMPOUND, {"Data": (COMPOUND, {"DataVersion": (INT, version),
                                                           "LevelName": (STRING, "test")})}))
    (root / "level.dat").write_bytes(gzip.compress(level))
    region = root / "dimensions" / "minecraft" / "overworld" / "region"
    region.mkdir(parents=True)
    return region


def chunk_nbt(region: Path, cx: int, cz: int) -> dict:
    raw = (region / f"r.{cx >> 5}.{cz >> 5}.mca").read_bytes()
    i = 4 * ((cx & 31) + (cz & 31) * 32)
    off = int.from_bytes(raw[i:i + 3], "big") * 4096
    length = int.from_bytes(raw[off:off + 4], "big")
    assert raw[off + 4] == 2
    return parse_nbt(zlib.decompress(raw[off + 5:off + 4 + length]))


def many_states(n: int) -> list[str]:
    """n distinct real block states (note blocks: 25 notes x 23 instruments x 2)."""
    out = []
    for inst in ("harp", "basedrum", "snare", "hat", "bass", "flute", "bell", "guitar", "chime", "xylophone",
                 "iron_xylophone", "cow_bell", "didgeridoo", "bit", "banjo", "pling"):
        for note in range(25):
            out.append(f"note_block[instrument={inst},note={note},powered=false]")
    assert len(out) >= n
    return out[:n]


def test_round_trip_new_chunks_and_big_palettes(tmp_path):
    region = make_world(tmp_path / "w")
    cells = {}
    # one section with 20 kinds (over 16: 5 bits), one with 300 (over 256: 9 bits, beyond the game's
    # own per-section palette sizes), and plain blocks in a second chunk
    for n, block in enumerate(many_states(20)):
        cells[n % 16, 70 + n // 16, 0] = block
    for n, block in enumerate(many_states(300)):
        cells[n % 16, 96 + (n // 256), (n // 16) % 16] = block
    cells.update({(16 + x, 64, z): "stone" for x in range(16) for z in range(16)})
    cells[17, 65, 3] = "oak_leaves"  # held to the world's rules: persistent
    cells[18, 65, 3] = "oak_log[axis=x]"
    cells[-1, -64, -1] = "bedrock"  # a chunk in another region file, at the bottom of the world
    before, figures = anvil.write_cells(region, cells)
    assert figures["created"] == 3 and figures["chunks"] >= 3
    assert figures["edges"] == 3 and figures["promoted"] == 0  # nothing generated around them
    assert set(before.values()) == {"air"}  # nothing was there
    world = World(region)
    for (x, y, z), block in cells.items():
        want = anvil.canonical("oak_leaves[persistent=true]" if block == "oak_leaves" else block)
        assert world.block(x, y, z) == want, (x, y, z)
    assert world.block(5, 120, 5) == "air"
    chunk = chunk_nbt(region, 0, 0)
    assert chunk["Status"] == "minecraft:full" and chunk["DataVersion"] == 5023
    assert chunk["isLightOn"] == 0 and chunk["Heightmaps"] == {}
    assert [s["Y"] for s in chunk["sections"]] == list(range(-4, 20))


def test_writing_into_existing_chunks_keeps_the_rest(tmp_path):
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(x, 64, z): "grass_block[snowy=false]" for x in range(32) for z in range(32)})
    w = World(region)
    assert w.block(31, 64, 31) == "grass_block[snowy=false]"
    before, figures = anvil.write_cells(region, {(3, 64, 3): "water", (3, 65, 3): "chest[facing=north]",
                                                 (40, 64, 40): "sand"})
    assert figures["created"] == 1  # only the chunk at 40 40 is new
    assert before[3, 64, 3] == "grass_block[snowy=false]" and before[3, 65, 3] == "air"
    w = World(region)
    assert (w.block(3, 64, 3), w.block(4, 64, 3), w.block(3, 65, 3), w.block(40, 64, 40)) == \
        ("water", "grass_block[snowy=false]", "chest[facing=north]", "sand")
    chunk = chunk_nbt(region, 0, 0)
    assert [(b["id"], b["x"], b["y"], b["z"]) for b in chunk["block_entities"]] == [("minecraft:chest", 3, 65, 3)]
    # the new chunk's version is copied from the world's own chunks
    assert chunk_nbt(region, 2, 2)["DataVersion"] == 5023
    # a block entity goes when its block is replaced
    anvil.write_cells(region, {(3, 65, 3): "air"})
    assert chunk_nbt(region, 0, 0)["block_entities"] == []


def test_palette_shrinks_to_what_the_section_holds(tmp_path):
    region = make_world(tmp_path / "w")
    states = many_states(40)
    anvil.write_cells(region, {(n % 16, 64, n // 16): b for n, b in enumerate(states)})
    anvil.write_cells(region, {(x, 64, z): "stone" for x in range(16) for z in range(16)})
    sec = next(s for s in chunk_nbt(region, 0, 0)["sections"] if s["Y"] == 4)
    assert sec["block_states"]["palette"] == ["minecraft:air", "minecraft:stone"]
    assert World(region).block(0, 64, 0) == "stone"


def test_region_file_layout(tmp_path):
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(x, 64, z): "stone" for x in range(0, 512, 7) for z in range(0, 512, 9)})
    raw = (region / "r.0.0.mca").read_bytes()
    assert len(raw) % 4096 == 0
    used = set()
    for i in range(1024):
        loc, count = int.from_bytes(raw[4 * i:4 * i + 3], "big"), raw[4 * i + 3]
        if loc:
            span = set(range(loc, loc + count))
            assert loc >= 2 and not used & span
            used |= span
            assert int.from_bytes(raw[4096 + 4 * i:4100 + 4 * i], "big") > 0  # a timestamp
    assert not list(region.glob("*.bridge-tmp"))


def test_refuses_unknown_and_forbidden_blocks(tmp_path, monkeypatch):
    region = make_world(tmp_path / "w")
    with pytest.raises(anvil.AnvilError):
        anvil.write_cells(region, {(0, 64, 0): "command_block"})
    report = tmp_path / "blocks.json"
    report.write_text(json.dumps({"minecraft:stone": {"states": []},
                                  "minecraft:oak_log": {"properties": {"axis": ["x", "y", "z"]}}}))
    monkeypatch.setenv("BRIDGE_BLOCKS_REPORT", str(report))
    monkeypatch.setattr(anvil, "_REPORT", None)
    anvil.write_cells(region, {(0, 64, 0): "oak_log[axis=x]"})
    for bad in ("stoen", "oak_log[axis=w]", "oak_log[facing=up]"):
        with pytest.raises(anvil.AnvilError):
            anvil.write_cells(region, {(0, 64, 0): bad})
    with pytest.raises(anvil.AnvilError):
        anvil.write_cells(region, {(0, 400, 0): "stone"})
    monkeypatch.setattr(anvil, "_REPORT", None)


def test_refuses_while_the_server_runs(tmp_path):
    region = make_world(tmp_path / "w")
    up, down = (lambda: True), (lambda: False)
    live = lambda d: True  # noqa: E731
    with pytest.raises(anvil.ServerRunning):  # the server's own world: needs --server-stopped
        anvil.guard(region, server_stopped=False, answers=down, live=live)
    with pytest.raises(anvil.ServerRunning):  # ... and refused anyway while it answers
        anvil.guard(region, server_stopped=True, answers=up, live=live)
    anvil.guard(region, server_stopped=True, answers=down, live=live)
    anvil.guard(region, answers=up, live=lambda d: False)  # a copy elsewhere: the live server is no matter
    # a server with this world open holds its session.lock
    lock = tmp_path / "w" / "session.lock"
    lock.write_bytes(b"\xe2\x98\x83")
    holder = subprocess.Popen([sys.executable, "-c", (
        "import fcntl, sys, time\n"
        f"fh = open({str(lock)!r}, 'rb+'); fcntl.lockf(fh, fcntl.LOCK_EX)\n"
        "print('locked', flush=True); time.sleep(30)")], stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline().strip() == "locked"
        with pytest.raises(anvil.ServerRunning):
            anvil.guard(region, answers=down, live=lambda d: False)
    finally:
        holder.kill()
        holder.wait()
    anvil.guard(region, answers=down, live=lambda d: False)


def put_args(files, region, **kw):
    base = dict(files=[str(f) for f in files], at=None, facing=None, on=None, name=None, say=None, by=None,
                region_dir=str(region), server_stopped=False, look=False, distance=None, together=False)
    return argparse.Namespace(**{**base, **kw})


def test_offline_put_records_and_undo_restores(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # build list, logs and saved builds go here
    monkeypatch.delenv("WORLD_REGION_DIR", raising=False)
    region = make_world(tmp_path / "w")
    anvil.write_cells(region, {(x, y, z): "dirt" for x in range(-4, 8) for y in range(60, 65) for z in range(-4, 8)})
    grid = tmp_path / "hut.grid.json"
    grid.write_text(json.dumps({"name": "Hut", "origin": [2, 63, 0], "facing": "south", "size": [3, 3, 3],
                                "palette": {".": "air", "#": "cobblestone", "o": "oak_leaves"},
                                "layers": [["###", "###", "###"], ["#.#", "...", "#.#"], ["ooo"]]}))
    done = offline.put_files(put_args([grid], region, say="a little hut"))
    assert done[0]["cells"] == 21
    w = World(region)
    assert w.block(2, 63, 0) == "cobblestone" and w.block(2, 64, 1) == "air"
    assert w.block(1, 65, 0) == "oak_leaves[persistent=true]"
    entry = ledger.find()
    assert entry["name"] == "a little hut" and entry["origin"] == [2, 63, 0] and entry["undo"]
    assert entry["lo"] == [1, 63, 0] and entry["hi"] == [3, 65, 2]
    snap = ledger.load_cells(ledger.undo_path(entry["undo"][0]))
    assert snap[2, 63, 0] == "dirt" and snap[2, 65, 0] == "air" and len(snap) == 21
    assert (tmp_path / "builds" / "hut.nbt").exists()
    events = stats.read(stats.EVENTS)
    put = [e for e in events if e["kind"] == "blocks"][-1]
    assert put["transport"] == "region" and put["commands"] == 0 and put["cell_count"] == 21
    assert put["cells"]["cobblestone"] == 13 and put["seconds"] >= 0
    # undo, from the files
    offline.undo(argparse.Namespace(name=None, region_dir=str(region), server_stopped=False))
    w = World(region)
    assert w.block(2, 63, 0) == "dirt" and w.block(2, 64, 0) == "dirt" and w.block(1, 65, 0) == "air"
    assert ledger.find() is None


def test_offline_batch_each_tile_at_its_own_origin(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    tiles = tmp_path / "tiles"
    tiles.mkdir()
    for n in range(3):
        (tiles / f"ground_0_{n}.grid.json").write_text(json.dumps({
            "name": f"Ground 0 {n}", "origin": [n * 16 + 8, 62, 0], "facing": "north", "size": [16, 2, 16],
            "palette": {"g": "grass_block", "d": "dirt"}, "layers": [["d" * 16] * 16, ["g" * 16] * 16]}))
    done = offline.put_files(put_args([tiles], region))
    assert [d["name"] for d in done] == ["Ground 0 0", "Ground 0 1", "Ground 0 2"]
    w = World(region)
    assert w.block(0, 63, -1) == "grass_block" and w.block(47, 62, -15) == "dirt" and w.block(47, 62, -16) == "air"
    assert len(ledger.entries()) == 3


def test_offline_put_refuses_the_running_servers_world(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    monkeypatch.setattr(anvil, "is_live", lambda d: True)
    monkeypatch.setattr(anvil, "server_answers", lambda: True)
    grid = tmp_path / "g.grid.json"
    grid.write_text(json.dumps({"origin": [0, 64, 0], "size": [1, 1, 1], "palette": {"#": "stone"},
                                "layers": [["#"]]}))
    for stopped in (False, True):
        with pytest.raises(SystemExit, match="stop|running"):
            offline.put_files(put_args([grid], region, server_stopped=stopped))
    assert not list(region.glob("*.mca"))


def test_compare_offline_reads_the_files(tmp_path, monkeypatch, capsys):
    from bridge.cube import cmd_compare
    monkeypatch.chdir(tmp_path)
    region = make_world(tmp_path / "w")
    monkeypatch.setenv("WORLD_REGION_DIR", str(region))
    grid = tmp_path / "g.grid.json"
    grid.write_text(json.dumps({"origin": [0, 64, 0], "facing": "south", "size": [3, 1, 1],
                                "palette": {"#": "stone"}, "layers": [["###"]]}))
    offline.put_files(put_args([grid], region))
    cmd_compare(None, argparse.Namespace(file=str(grid), at=None, facing=None, on=None, name=None, show=5,
                                         flush=False, offline=True))
    assert "3 of 3 cells as wanted" in capsys.readouterr().out


def test_report_splits_cells_by_transport():
    events = [{"kind": "blocks", "transport": "mcpq", "cells": {"stone": 900, "air": 100}, "seconds": 0.5,
               "commands": 10},
              {"kind": "blocks", "transport": "region", "cells": {"stone": 5000}, "cell_count": 5000,
               "seconds": 0.25, "commands": 0},
              {"kind": "blocks", "transport": "region", "cells": {"dirt": 3000}, "cell_count": 3000,
               "seconds": 0.75, "commands": 0},
              {"kind": "compare", "cells": 4}]
    t = stats.by_transport(events)
    assert t["mcpq"]["cells"] == 1000 and t["mcpq"]["cells_per_second"] == 2000
    assert t["region"] == {"puts": 2, "cells": 8000, "seconds": 1.0, "commands": 0, "errors": 0,
                           "cells_per_second": 8000, "seconds_per_put": 0.5}


def test_nbt_round_trip_is_exact():
    value = (COMPOUND, {"a": (anvil.BYTE, -3), "l": (anvil.LIST, (anvil.LIST, [(anvil.END, []), (INT, [1, 2])])),
                        "s": (STRING, "snow ☃"), "f": (anvil.DOUBLE, 0.1), "L": (anvil.LONGS, b"\x01" * 16),
                        "c": (COMPOUND, {"": (STRING, "x")})})
    data = write_nbt("root", value)
    assert anvil.read_nbt(data) == ("root", value)
    assert anvil.write_nbt(*anvil.read_nbt(data)) == data
    assert time.time() > 0


def test_block_entities_are_the_games_own_types():
    """Every type the writer gives a block is in the game's block_entity_type registry (26.3)."""
    registry = {"banner", "barrel", "beacon", "beehive", "bell", "blast_furnace", "brewing_stand", "brushable_block",
                "calibrated_sculk_sensor", "campfire", "chest", "chiseled_bookshelf", "command_block", "comparator",
                "conduit", "copper_golem_statue", "crafter", "creaking_heart", "daylight_detector", "decorated_pot",
                "dispenser", "dropper", "enchanting_table", "end_gateway", "end_portal", "ender_chest", "furnace",
                "hanging_sign", "hopper", "jigsaw", "jukebox", "lectern", "mob_spawner", "piston", "potent_sulfur",
                "sculk_catalyst", "sculk_sensor", "sculk_shrieker", "shelf", "shulker_box", "sign", "skull", "smoker",
                "structure_block", "test_block", "test_instance_block", "trapped_chest", "trial_spawner", "vault"}
    for block in ("chest", "oak_sign", "oak_wall_hanging_sign", "white_banner", "red_shulker_box", "zombie_head",
                  "skeleton_wall_skull", "oak_shelf", "copper_golem_statue", "bee_nest", "soul_campfire", "spawner",
                  "suspicious_sand", "moving_piston"):
        assert anvil.block_entity_id(block) in registry, block
    for block in ("red_bed", "stone", "piston_head", "bookshelf", "flower_pot"):
        assert anvil.block_entity_id(block) is None, block
