import array
import math

import pytest

from library import library as lib


def fake_embed(texts, role):
    """Deterministic stand-in for an embeddings endpoint: a bag of letters, unit length."""
    dims = lib.DIMS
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
    (root / "docs/runbook.md").write_text("# Runbook\n\nHow to run the project, not research.\n")
    (root / ".claude/agents").mkdir(parents=True)
    (root / ".claude/agents/trixie.md").write_text(
        "---\nname: trixie\ndescription: Look designer for a doll-like face and big blonde hair.\n"
        "skills:\n  - trixie-makeup\n  - mc-generator\neffort: low\n---\n\nYou design faces.\n")
    (root / ".claude/skills/mc-generator").mkdir(parents=True)
    (root / ".claude/skills/mc-generator/SKILL.md").write_text(
        "---\nname: mc-generator\ndescription: Use whenever a build is written down.\n---\n# Grids\n\nLayers.\n")
    (root / "plugins/architects/agents").mkdir(parents=True)
    (root / "plugins/architects/agents/hadid.md").write_text(
        "---\nname: hadid\ndescription: Architect of flowing civic buildings and stations.\n"
        "skills:\n  - hadid-ground\n  - mc-generator\n---\n\nMovement is the subject.\n")
    (root / "plugins/architects/skills/hadid-ground").mkdir(parents=True)
    (root / "plugins/architects/skills/hadid-ground/SKILL.md").write_text(
        "---\nname: hadid-ground\ndescription: Use when the ground rises into the building.\n"
        "research:\n  - docs/architects/wright.md\n---\n"
        "# Ground\n\nSweeping angular sculptural ramps, after Wright's terraces.\n")
    (root / "plugins/architects/.claude-plugin").mkdir()
    (root / "plugins/architects/.claude-plugin/plugin.json").write_text('{"name": "architects"}')
    monkeypatch.setattr(lib, "embed", fake_embed)
    (tmp_path / "plugins").mkdir()  # Claude Code's plugin folder, with no plugin installed
    monkeypatch.setattr(lib, "PLUGINS_FILE", tmp_path / "plugins" / "installed_plugins.json")
    monkeypatch.setattr(lib, "LOG", tmp_path / "activity.jsonl")
    monkeypatch.setattr(lib, "DB", tmp_path / "lib.sqlite")
    return root, tmp_path / "lib.sqlite"


def test_chunks_follow_headings_and_leave_front_matter_to_the_catalog():
    parts = lib.chunks("---\nname: x\n---\n# A\n\nintro\n\n## B\n\nbody\n")
    assert parts == [("A", "intro"), ("A > B", "body")]
    meta, _ = lib.front_matter("---\nname: x\ndescription: 'Does y.'\nskills:\n  - a\n  - b\ntools: [Read, Bash]\n---\nbody")
    assert meta == {"name": "x", "description": "Does y.", "skills": ["a", "b"], "tools": ["Read", "Bash"]}


def test_rrf_rewards_agreement():
    ranked = lib.rrf([1, 2, 3], [3, 1])
    assert [pid for pid, _ in ranked][:2] == [1, 3]


def test_index_reads_research_agents_and_skills_not_project_notes(corpus):
    root, db = corpus
    stats = lib.index(root, db, log=lambda *_: None)
    assert stats["files"] == 6 and stats["capabilities"] == 5
    files = {r[0] for r in lib.query("SELECT path FROM files", db=db)["rows"]}
    assert "docs/runbook.md" not in files and "docs/changes/note.md" not in files
    again = lib.index(root, db, log=lambda *_: None)  # nothing changed: nothing re-read or re-embedded
    assert again["changed"] == 0 and again["embedded"] == 0


def test_the_catalog_comes_from_front_matter(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    rows = lib.query("SELECT invoke_as, namespace, installed, metadata FROM agents ORDER BY 1", db=db)["rows"]
    assert rows[0][:3] == ["architects:hadid", "architects", 0]  # plugin record readable: not installed
    assert rows[1][:3] == ["trixie", "project", 1] and '"effort": "low"' in rows[1][3]
    # No skill belongs to an agent: attribution is the research a skill cites, and an agent's list
    # of skills is a reference.
    skills = dict(lib.query("SELECT invoke_as, attribution FROM skills", db=db)["rows"])
    assert skills == {"trixie-makeup": "", "mc-generator": "", "architects:hadid-ground": "wright"}
    rel = lib.query("SELECT source, target, type FROM relationships ORDER BY 1, 2", db=db)["rows"]
    assert ["trixie", "mc-generator", "references"] in rel
    assert ["architects:hadid", "mc-generator", "references"] in rel
    assert ["architects:hadid-ground", "docs/architects/wright.md", "cites"] in rel
    assert lib.search("terraces", person="wright", kind="skill", db=db)[0]["file"].endswith("hadid-ground/SKILL.md")


def test_installed_is_unknown_when_the_plugin_record_cannot_be_read(tmp_path):
    assert lib.installed_plugins(tmp_path / "missing" / "installed_plugins.json") is None
    assert lib.installed_plugins(tmp_path / "installed_plugins.json") == set()
    (tmp_path / "installed_plugins.json").write_text('{"version": 2, "plugins": {"architects@craft-with-claude": []}}')
    assert lib.installed_plugins(tmp_path / "installed_plugins.json") == {"architects"}


def test_agent_and_skill_searches_return_records(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    agents = lib.find("agent", "blonde hair doll face", db=db)
    assert agents[0]["invoke_as"] == "trixie"
    assert agents[0]["references_skills"] == ["mc-generator", "trixie-makeup"]
    skills = lib.find("skill", "angular sculptural forms for hair", db=db)
    assert skills[0]["invoke_as"] == "architects:hadid-ground" and skills[0]["referenced_by"] == ["architects:hadid"]
    assert "attribution" not in skills[0] and "research" not in skills[0]["metadata"]  # provenance on request
    full = lib.find("skill", "angular sculptural forms for hair", db=db, provenance=True)[0]
    assert full["attribution"] == ["wright"] and full["research"] == ["docs/architects/wright.md"]
    assert all(s["installed"] for s in lib.find("skill", "angular sculptural", installed_only=True, db=db))


def test_queries_are_read_only_and_bounded(corpus, monkeypatch):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    for sql in ("DELETE FROM passages", "SELECT * FROM vectors", "SELECT * FROM capabilities",
                "SELECT name FROM sqlite_master", "ATTACH 'x.db' AS x", "SELECT 1; SELECT 2",
                "SELECT load_extension('x')"):
        assert "error" in lib.query(sql, db=db), sql
    hit = lib.query("SELECT p.person FROM passages_fts f JOIN passages p ON p.id = f.rowid "
                    "WHERE passages_fts MATCH ? ORDER BY bm25(passages_fts)", ["cantilevered"], db=db)
    assert hit["rows"][0] == ["wright"]
    assert lib.query("SELECT url FROM sources", db=db)["rows"] == [["https://example.org/wright"]]
    monkeypatch.setattr(lib, "QUERY_ROWS", 2)
    assert lib.query("SELECT id FROM passages", db=db)["truncated"]
    monkeypatch.setattr(lib, "QUERY_SECONDS", 0.05)
    forever = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT count(*) FROM c"
    assert "stopped" in lib.query(forever, db=db)["error"]


def test_activity_is_logged(corpus):
    import json
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    lib.search("roof", db=db)
    lib.find("agent", "hair", db=db)
    lib.query("SELECT 1", db=db)
    events = [json.loads(line)["event"] for line in lib.LOG.read_text().splitlines()]
    assert {"index", "search", "search_agents", "query"} <= set(events)


def test_hybrid_search_finds_by_words_and_filters_by_person(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    hits = lib.search("overhangs roof", db=db)
    assert hits[0]["person"] == "wright" and "Roofs" in hits[0]["heading"]
    assert "sources" not in hits[0]  # provenance only on request
    assert lib.search("overhangs roof", db=db, provenance=True)[0]["sources"] == ["https://example.org/wright"]
    assert all(h["person"] == "trixie" for h in lib.search("colour", person="trixie", db=db))


def test_vectors_are_kept_under_the_model_and_its_dims(corpus):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)
    con = lib.connect(db)
    blob = con.execute("SELECT vec FROM vectors WHERE model = ? LIMIT 1", (lib.KEY,)).fetchone()[0]
    assert len(blob) == 4 * lib.DIMS


def test_search_works_by_words_when_embeddings_are_down(corpus, monkeypatch):
    root, db = corpus
    lib.index(root, db, log=lambda *_: None)

    def down(*a, **k):
        raise OSError("no endpoint")
    monkeypatch.setattr(lib, "embed", down)
    assert lib.search("Cherokee", db=db)[0]["person"] == "wright"


def test_invocation_names_come_from_the_plugin_manifest(corpus):
    root, db = corpus
    (root / "plugins/architects/.claude-plugin/plugin.json").write_text('{"name": "great-architects"}')
    lib.index(root, db, log=lambda *_: None)
    names = {r[0] for r in lib.query("SELECT invoke_as FROM skills", db=db)["rows"]}
    assert "great-architects:hadid-ground" in names and "trixie-makeup" in names
