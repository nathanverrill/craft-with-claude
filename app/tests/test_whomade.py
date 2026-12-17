"""The credit tag inside saved builds (bridge/credit_tag.py), `bridge whomade` choosing between
placements (bridge/whomade.py) and the director heading the credit report."""

import gzip
import json

from bridge import credit_report, credit_tag, whomade
from bridge.common import DIRECTOR
from bridge.cube import read_nbt
from bridge.region import parse_nbt
from bridge.structure import structure_bytes


def structure():
    return structure_bytes((2, 1, 1), ["stone", "oak_planks"], [(0, 0, 0, 0), (1, 0, 0, 1)])


def test_the_credit_tag_is_appended_and_read_back(tmp_path):
    path = tmp_path / "hut.nbt"
    path.write_bytes(structure())
    tag = credit_tag.fields(by="scar-spa", say="Spa: ground tile 3,4", entry=904, time="2026-12-12T06:07:41Z",
                            world="world-v10")
    credit_tag.append(path, tag)
    assert credit_tag.read(path) == {"director": DIRECTOR, "by": "scar-spa", "say": "Spa: ground tile 3,4",
                                     "entry": 904, "time": "2026-12-12T06:07:41Z", "world": "world-v10"}
    root = parse_nbt(gzip.decompress(path.read_bytes()))
    assert list(root)[-1] == "craft_with_claude" and root["size"] == [2, 1, 1]  # a root-level compound, last
    assert read_nbt(path.read_bytes()) == read_nbt(structure())  # the blocks are untouched
    credit_tag.append(path, {**tag, "by": "rage-spa"})  # again: replaced, not added twice
    raw = gzip.decompress(path.read_bytes())
    assert raw.count(credit_tag.MARK) == 1 and credit_tag.read(path)["by"] == "rage-spa"


def test_a_file_without_a_tag_reads_none():
    assert credit_tag.read(structure()) is None


def grid(tmp_path, name, origin, rows, palette=None):
    """A one-layer grid facing south: rows from the near edge, each 3 wide (right -1..1)."""
    path = tmp_path / f"{name}.grid.json"
    path.write_text(json.dumps({"name": name, "origin": origin, "facing": "south", "size": [3, 1, len(rows)],
                                "palette": palette or {"#": "stone", "o": "oak_planks", ".": "air"},
                                "layers": [rows]}))
    return path


def item(path, ts, say, entry, world="w"):
    head = whomade.grid_header(path)
    lo, hi = whomade.box_of(head["origin"], head["facing"], head["size"])
    return {"ts": ts, "world": world, "entry": entry, "say": say, "label": say, "circuit": None, "scripted": False,
            "file": str(path), "origin": head["origin"], "facing": head["facing"], "size": head["size"],
            "lo": lo, "hi": hi}


def test_whomade_takes_the_newest_placement_that_defines_the_cell(tmp_path):
    # facing south: right is -x, forward is +z. Origin 10 64 10: cells x 9..11, z 10..11.
    old = grid(tmp_path, "old", [10, 64, 10], ["###", "###"])
    new = grid(tmp_path, "new", [10, 64, 10], ["  o", ".  "])  # a blank everywhere but two cells
    index = {"items": [item(old, "2026-12-12T01:00:00Z", "old", 1), item(new, "2026-12-12T02:00:00Z", "new", 2)],
             "credits": {"w#1": ["scar"], "w#2": ["rage"]}}
    how, it, block = whomade.find(index, (9, 64, 10), "w")  # right +1 of the near row: the newer sets it
    assert (how, it["say"], block) == ("placed", "new", "oak_planks")
    how, it, block = whomade.find(index, (10, 64, 10), "w")  # the newer leaves it blank: the older made it
    assert (it["say"], block) == ("old", "stone")
    # the newer cleared (11, 64, 11) to air; a block stands there now, so the older one is credited
    assert whomade.find(index, (11, 64, 11), "w", block="stone")[1]["say"] == "old"
    assert whomade.find(index, (11, 64, 11), "w", block="air")[1]["say"] == "new"
    assert whomade.find(index, (50, 64, 50), "w")[0] == "game"
    assert whomade.find(index, (10, 64, 10), "other world")[0] == "game"


def test_a_box_only_placement_counts_after_grids_when_it_is_bulk(tmp_path):
    old = grid(tmp_path, "old", [10, 64, 10], ["###"])
    bulk = {"ts": "2026-12-12T03:00:00Z", "world": "w", "entry": 3, "say": "big fill", "label": "big fill",
            "circuit": None, "scripted": False, "lo": [-2000, 0, -2000], "hi": [2000, 100, 2000]}
    small = {**bulk, "entry": 4, "say": "small", "lo": [10, 64, 10], "hi": [10, 64, 10]}
    index = {"items": [item(old, "2026-12-12T01:00:00Z", "old", 1), bulk], "credits": {}}
    assert whomade.find(index, (10, 64, 10), "w")[1]["say"] == "old"
    assert whomade.find(index, (500, 64, 500), "w")[:2] == ("box", bulk)
    index["items"].append(small)
    assert whomade.find(index, (10, 64, 10), "w")[1]["say"] == "small"


def test_the_chain_starts_with_the_director(tmp_path):
    old = grid(tmp_path, "old", [10, 64, 10], ["###"])
    index = {"items": [item(old, "2026-12-12T01:00:00Z", "Monaco: ground tile 1,2", 1)], "credits": {"w#1": ["scar"]}}
    index["items"][0]["circuit"] = "monaco"
    how, it, block = whomade.find(index, (10, 64, 10), "w")
    t = whomade.epoch(it["ts"])
    turns = [{"session": "s", "start": t - 100, "end": t + 100, "prompt": "build Monaco",
              "models": {"claude-opus-5-5": {"input": 1, "output": 1}},
              "agents": [{"type": "scar", "start": t - 50, "end": t + 50, "model": "claude-opus-5-5",
                          "says": ["Monaco: ground tile #,#"],
                          "skills": {"preloaded": ["mc-generator", "scar-build"], "invoked": {}, "read": {}}}]}]
    lines = whomade.chain(index, how, it, "stone", (10, 64, 10), turns)
    assert lines[1] == f'Directed by {DIRECTOR}, who asked: "build Monaco"'
    assert "coordinated by Claude, model claude-opus-5-5" in lines[2]
    assert '#1 "Monaco: ground tile 1,2"' in lines[3]
    assert "agent scar" in lines[4] and "mc-generator, scar-build" in lines[5]
    assert "Scar (Goodtimeswithscar)" in lines[6] and "OpenStreetMap" in lines[-1]


def test_the_credit_report_starts_with_the_director_and_the_coordinators_models():
    turns = [{"start": 0, "prompt": "go", "seconds": 10, "tools": {}, "agents": [],
              "models": {"claude-opus-5-5": {"input": 30, "output": 0}, "claude-fable-5": {"input": 8},
                         "craft-qwen3-8b": {"input": 2}}}]
    text = credit_report.report(turns, "monaco", block_tally=({}, {}, {}))
    lines = text.splitlines()
    assert credit_report.HEADER == lines[2]  # the project's line stays at the top
    assert lines[4].startswith(f"Directed by {DIRECTOR}")
    assert "claude-opus-5-5 (75% of the main session's tokens), claude-fable-5 (20%)" in lines[4]
    assert "other models in local sessions: 5% across 1 (largest craft-qwen3-8b)" in lines[4]


def test_a_saved_put_carries_its_tag(tmp_path, monkeypatch):
    from bridge.cube import save_build
    monkeypatch.chdir(tmp_path)
    saved = save_build("Stone hut", {(0, 0, 0): "stone", (1, 0, 0): "oak_planks"}, [0, 64, 0], "south",
                       "a stone hut", by="grian")
    tag = credit_tag.read(saved)
    assert tag["director"] == DIRECTOR and tag["by"] == "grian" and tag["say"] == "a stone hut"
    assert read_nbt(saved.read_bytes())[1] == {(0, 0, 0): "stone", (1, 0, 0): "oak_planks"}


def test_a_saved_put_names_the_skills_and_sources_behind_it(tmp_path, monkeypatch):
    """Every block traces to its technique: the agent's own skills and their research, plus what
    a script names, kept when a later pass extends the same file."""
    from bridge.cube import save_build
    monkeypatch.chdir(tmp_path)
    saved = save_build("Stone hut", {(0, 0, 0): "stone"}, [0, 64, 0], "south", "a stone hut", by="grian",
                       skills=["formula-1:f1-rules"], sources=["OpenStreetMap (ODbL)"])
    tag = credit_tag.read(saved)
    skills, sources = tag["skills"].split(", "), tag["sources"].split(", ")
    assert skills[0] == "f1-rules" and "grian-palette" in skills and "mc-generator" in skills
    assert "OpenStreetMap (ODbL)" in sources and "docs/builders/grian.md" in sources
    assert set(credit_tag.skill_research("f1-rules")) <= set(sources)


def test_skill_research_reads_both_list_forms():
    assert credit_tag.skill_research("grian-palette") == ["docs/builders/grian.md"]
    assert credit_tag.skill_research("allemann-build") == ["docs/lego/allemann.md"]
    assert credit_tag.skill_research("no-such-skill") == []
