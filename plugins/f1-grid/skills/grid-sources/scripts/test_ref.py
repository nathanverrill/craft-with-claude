import copy
import json
from pathlib import Path

import ref as R
import pytest

REPO = R.PLUGIN.parents[1]
C = {"slug": "test", "name": "Test Ring", "place": "Nowhere", "as_of": "December 2026", "summary": "A ring.",
     "choose": "a flat ring.", "voice": "You know it.", "mistakes": ["It is not banked [corners-1]."],
     "not_found": ["Kerb colours"],
     "sources": {"A": {"title": "Page", "publisher": "Pub", "url": "https://a.example/x", "used": "read", "date": "2026-12-23", "licence": "all rights reserved; facts only"},
                 "O": {"title": "OpenStreetMap", "publisher": "OSM", "credit": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/way/1", "used": "data", "date": "2026-12-10", "licence": "ODbL 1.0"}},
     "facts": [{"id": "corners-1", "topic": "corners", "fact": "Turn 1 is flat.", "sure": "single", "sources": ["A"]},
               {"id": "layout-1", "topic": "layout", "fact": "4 km.", "sure": "firm", "sources": ["A", "O"]}]}


@pytest.fixture
def ring(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "DATA", tmp_path)
    (tmp_path / "test.json").write_text(json.dumps(C))


def test_a_good_file_has_no_problems():
    assert R.problems(C, "test") == []


@pytest.mark.parametrize("change, says", [
    (lambda c: c["facts"][0].update(sources=[]), "names no source"),
    (lambda c: c["facts"][0].update(sources=["Z"]), "unknown source Z"),
    (lambda c: c["facts"][1].update(id="corners-1", topic="corners"), "used twice"),
    (lambda c: c["sources"]["A"].update(licence=""), "missing licence"),
    (lambda c: [s.update(used="summary") for s in c["sources"].values()], "only search summaries"),
    (lambda c: c["facts"][1].update(sources=["A"]), "firm needs an official source"),
    (lambda c: c["mistakes"].append("Also wrong."), "must cite the fact"),
    (lambda c: c["mistakes"].append("See [kerbs-9]."), "unknown fact kerbs-9"),
])
def test_a_bad_file_is_caught(change, says):
    c = copy.deepcopy(C)
    change(c)
    assert any(says in p for p in R.problems(c, "test"))


def test_citing_names_every_source_once(ring, capsys):
    assert R.main(["cite", "test", "corners-1", "layout-1", "--format", "credits"]) == 0
    out = capsys.readouterr().out
    assert out.count("a.example") == 1 and "© OpenStreetMap contributors" in out and "ODbL" in out


def test_an_unknown_fact_is_refused(ring):
    with pytest.raises(SystemExit, match="no fact kerbs-1"):
        R.main(["cite", "test", "corners-1", "kerbs-1"])


def test_a_ledger_needs_a_fact_or_an_owned_choice(ring, tmp_path, capsys):
    book = {"circuit": "test", "parts": [{"part": "Turn 1", "facts": ["corners-1"]}, {"part": "Bins", "own": "invented"}]}
    f = tmp_path / "l" ; f.write_text(json.dumps(book))
    assert R.main(["ledger", str(f)]) == 0
    out = capsys.readouterr().out
    assert "| Turn 1 | corners-1 | A |" in out and "| Bins | none | none | invented |" in out
    del book["parts"][1]["own"]
    f.write_text(json.dumps(book))
    with pytest.raises(SystemExit, match="Bins"):
        R.main(["ledger", str(f)])


def test_every_circuit_keeps_the_rules_and_its_files_match():
    for slug in R.slugs():
        c = R.load(slug)
        assert R.problems(c, slug) == []
        docs = REPO / "docs"
        for path, text in R.files(c, docs if docs.is_dir() else None).items():
            assert path.read_text(encoding="utf-8") == text, f"{path.name}: run ref.py render {slug}"


def test_a_video_needs_the_minute_and_a_driver_file_renders():
    c = copy.deepcopy(C)
    c.update(kind="driver", name="A Driver")
    c["sources"]["V"] = {**c["sources"]["A"], "used": "transcript", "publisher": "Channel"}
    c["facts"] = [{"id": "driving-1", "topic": "driving", "fact": "Brakes late.", "sure": "single", "sources": ["V"]},
                  {"id": "season-1", "topic": "season", "fact": "Raced.", "sure": "firm", "sources": ["A", "O"]}]
    c["mistakes"] = ["Brakes early [driving-1]."]
    assert any("give the time in V" in p for p in R.problems(c, "test"))
    c["facts"][0]["at"] = {"V": "12:30"}
    assert R.problems(c, "test") == []
    assert "V at 12:30" in R.skill_md(c) and "practising A Driver's way" in R.agent_md(c)


def test_the_two_plugins_hold_the_same_script():
    copies = {p.read_bytes() for p in REPO.glob("plugins/*/skills/*-sources/scripts/ref.py")}
    assert len(copies) == 1
