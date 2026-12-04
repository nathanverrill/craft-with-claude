import array
import math

import pytest

from library import library as lib


def fake_embed(texts, model, role):
    """Deterministic stand-in for an embeddings endpoint: a bag of letters, unit length."""
    dims = lib.MODELS[model]["dims"]
    out = []
    for t in texts:
        v = [0.0] * dims
        for ch in t.lower():
            if ch.isalpha():
                v[ord(ch) % dims] += 1
        n = math.sqrt(sum(x * x for x in v)) or 1
        out.append(array.array("f", (x / n for x in v)))
    return out


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    (root / "docs/architects").mkdir(parents=True)
    (root / "docs/architects/wright.md").write_text(
        "# Frank Lloyd Wright\n\n## Roofs\n\nDeep cantilevered overhangs, low hipped roofs. "
        "Source: https://example.org/wright\n\n## Materials\n\nLocal stone, Cherokee red accent.\n")
    (root / ".claude/skills/trixie-makeup").mkdir(parents=True)
    (root / ".claude/skills/trixie-makeup/SKILL.md").write_text(
        "---\nname: trixie-makeup\n---\n# Trixie\n\n## Colour\n\nPink, white and blonde; a toy first.\n")
    (root / "docs/changes").mkdir()
    (root / "docs/changes/note.md").write_text("# Not research\n\nskip me\n")
    monkeypatch.setattr(lib, "embed", fake_embed)
    return root, tmp_path / "lib.sqlite"


def test_chunks_follow_headings_and_drop_front_matter():
    parts = lib.chunks("---\nname: x\n---\n# A\n\nintro\n\n## B\n\nbody\n")
    assert parts == [("A", "intro"), ("A > B", "body")]


def test_rrf_rewards_agreement():
    ranked = lib.rrf([1, 2, 3], [3, 1])
    assert [pid for pid, _ in ranked][:2] == [1, 3]


def test_index_reads_research_and_skills_not_project_notes(corpus):
    root, db = corpus
    stats = lib.index(root, db, log=lambda *_: None)
    assert stats["files"] == 2 and stats["embedded"] == {"nemotron": 3, "e5": 3}
    assert {p["person"] for p in lib.people(db)} == {"wright", "trixie"}
    again = lib.index(root, db, log=lambda *_: None)  # nothing changed: nothing re-read
    assert again["changed"] == 0


def test_hybrid_search_finds_by_words_and_filters_by_person(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    hits = lib.search("overhangs roof", db=db)
    assert hits[0]["person"] == "wright" and "Roofs" in hits[0]["heading"]
    assert hits[0]["sources"] == ["https://example.org/wright"]
    assert all(h["person"] == "trixie" for h in lib.search("colour", person="trixie", db=db))


def test_both_models_vectors_are_kept_with_their_settings(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    con = lib.connect(db)
    dims = dict(con.execute("SELECT name, dims FROM models"))
    assert dims == {"nemotron": 2048, "e5": 768}
    for model, d in dims.items():
        blob = con.execute("SELECT vec FROM vectors WHERE model = ? LIMIT 1", (model,)).fetchone()[0]
        assert len(blob) == 4 * d


def test_search_works_by_words_when_embeddings_are_down(corpus, monkeypatch):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)

    def down(*a, **k):
        raise OSError("no endpoint")
    monkeypatch.setattr(lib, "embed", down)
    assert lib.search("Cherokee", db=db)[0]["person"] == "wright"
