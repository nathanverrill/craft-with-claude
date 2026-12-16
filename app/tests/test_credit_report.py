"""Skill use read from transcripts (bridge/stats.py) and the credit report built on it
(bridge/credit_report.py)."""

import json

from bridge import credit_report, stats

ROOT = str(stats.REPO).split("/.claude/worktrees/")[0]


def row(kind, ts, **extra):
    return json.dumps({"type": kind, "timestamp": f"2026-12-02T10:00:{ts:02d}.000Z", **extra})


def use(i, name, **inp):
    return {"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}


def said(ts, mid, *blocks):
    usage = {"input_tokens": 1, "cache_creation_input_tokens": 10, "cache_read_input_tokens": 100,
             "output_tokens": 5}
    return row("assistant", ts, message={"id": mid, "model": "opus", "usage": usage, "content": list(blocks)})


def preloaded(ts, name):
    text = f"<command-message>{name}</command-message>\n<command-name>{name}</command-name>\n<skill-format>true</skill-format>"
    return row("user", ts, isMeta=True, message={"role": "user", "content": [{"type": "text", "text": text}]})


def transcript(tmp_path):
    """A session whose one turn starts a scar builder for Monaco."""
    session = tmp_path / "s1.jsonl"
    session.write_text("\n".join([
        row("user", 0, uuid="u1", message={"role": "user", "content": "build Monaco's ground"}),
        said(1, "m1", use(1, "Skill", skill="formula-1:f1-rules"),
             use(2, "Read", file_path=f"{ROOT}/docs/builders/scar.md"),
             use(3, "Read", file_path="/elsewhere/docs/notes.md"),
             use(4, "Agent", description="Monaco ground (scar)")),
    ]) + "\n")
    sub = tmp_path / "s1" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-a1.meta.json").write_text(json.dumps(
        {"agentType": "scar", "description": "Monaco ground (scar)", "toolUseId": "t4"}))
    (sub / "agent-a1.jsonl").write_text("\n".join([
        row("user", 2, message={"role": "user", "content": "the brief"}),
        preloaded(2, "mc-generator"),
        preloaded(2, "scar-build"),
        said(3, "a1", use(10, "Read", file_path=f"{ROOT}/.claude/worktrees/x/.claude/skills/scar-trees/SKILL.md"),
             use(11, "Read", file_path="../plugins/formula-1/skills/f1-rules/SKILL.md")),
        preloaded(4, "scar-caves"),  # after the first reply: an invocation's meta row, not preloaded
        said(5, "a2", use(12, "Skill", skill="scar-caves"),
             use(13, "Bash", command='python3 -m bridge put g.json --say "Monaco: ground tile 3,4" --by scar'),
             use(14, "Bash", command="python3 -m bridge put g.json --say 'Monaco: ground tile 5,6'")),
    ]) + "\n")
    return session


def test_a_turn_and_its_agent_record_the_skills_and_docs_they_used(tmp_path):
    [turn] = stats.parse_session(transcript(tmp_path))
    assert turn["skills"]["invoked"] == {"f1-rules": 1}
    assert turn["docs_read"] == {"docs/builders/scar.md": 1}  # a docs/ outside the project is not counted
    [agent] = turn["agents"]
    assert agent["skills"]["preloaded"] == ["mc-generator", "scar-build"]
    assert agent["skills"]["preloaded_from"] == "transcript"
    assert agent["skills"]["invoked"] == {"scar-caves": 1}
    assert agent["skills"]["read"] == {"scar-trees": 1, "f1-rules": 1}
    assert agent["says"] == ["Monaco: ground tile #,#"]  # digits folded: one entry for every tile


def test_preloaded_skills_fall_back_to_the_agent_definition(tmp_path):
    session = transcript(tmp_path)
    path = tmp_path / "s1" / "subagents" / "agent-a1.jsonl"
    path.write_text("\n".join(l for l in path.read_text().splitlines() if "skill-format" not in l) + "\n")
    [turn] = stats.parse_session(session)
    skills = turn["agents"][0]["skills"]
    assert skills["preloaded_from"] == "definition" and "scar-terraform" in skills["preloaded"]


def test_a_new_version_reads_every_transcript_again(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source = tmp_path / "projects"
    source.mkdir()
    transcript(source)
    stats.collect(source)
    stored = stats.read(stats.TURNS)
    for r in stored:  # as an older version stored it
        r.pop("skills")
    stats.TURNS.write_text("".join(json.dumps(r) + "\n" for r in stored))
    state = json.loads(stats.STATE.read_text())
    state["_version"] = 1
    stats.STATE.write_text(json.dumps(state))
    stats.collect(source)
    assert all("skills" in r for r in stats.read(stats.TURNS))


CIRCUITS = {"spa": ("Spa", ("spa",)), "monaco": ("Monaco", ("monaco",)),
            "las_vegas": ("Las Vegas", ("las vegas", "las_vegas", "lv_")), "marina_bay": ("Marina Bay", ("marina bay",)),
            "cota": ("COTA", ("cota",))}


def test_circuits_are_named_as_words():
    m = lambda text: credit_report.circuits_in(text, CIRCUITS)
    assert m("Monaco ground (scar)") == ["monaco"]
    assert m("spawn a cottage") == []
    assert m("lv_strip tile 2") == ["las_vegas"]
    assert m("Mead lighting briefs Singapore Vegas") == ["las_vegas", "marina_bay"]
    assert m("Spa ground 1 15") == ["spa"]


def turn(prompt, *agents, says=()):
    return {"start": 0, "prompt": prompt, "seconds": 10, "models": {}, "tools": {"Bash": 1},
            "skills": {"preloaded": [], "invoked": {}, "read": {}}, "docs_read": {}, "says": list(says),
            "agents": list(agents)}


def agent(kind, description, seconds, says=(), preloaded=()):
    return {"type": kind, "description": description, "seconds": seconds, "tools": {"Bash": 4},
            "models": {"opus": {"input": 1, "cache_write": 10, "cache_read": 89, "output": 0}},
            "skills": {"preloaded": list(preloaded), "invoked": {}, "read": {}}, "docs_read": {},
            "says": list(says)}


def test_runs_go_to_the_circuits_they_name_and_split_when_they_name_two():
    rows = credit_report.runs([
        turn("start the circuits",
             agent("scar", "Monaco ground (scar)", 100, preloaded=["mc-generator", "scar-build"]),
             agent("rage", "track pass", 50, says=["Monaco: track tile #,#"]),
             agent("mead", "Mead lighting briefs Singapore Vegas", 20)),
        turn("build Monaco and Spa next"),  # the main session planning two: neither
    ], CIRCUITS)
    monaco = credit_report.tally(credit_report.scope(rows, "monaco"))
    assert set(monaco["agents"]) == {"scar", "rage"}
    assert monaco["seconds"] == 150
    assert monaco["skills"]["scar-build"]["seconds"] == 50  # apportioned: half of scar's run
    vegas = credit_report.scope(rows, "las_vegas")
    assert [(r["agent"], w) for r, w in vegas] == [("mead", 0.5)]
    assert not any(r["circuits"] for r in rows if r["agent"] == credit_report.MAIN)


def test_the_report_has_the_header_people_and_blocks():
    turns = [turn("go", agent("scar", "Monaco ground (scar)", 100, preloaded=["mc-generator", "scar-build"]))]
    blocks = ({"monaco": {"Scar": 90, "Rage": 10}}, {"monaco": {"Scar": 60, "Rage": 40}}, {})
    text = credit_report.report(turns, "monaco", block_tally=blocks)
    assert credit_report.HEADER in text.splitlines()[2]
    assert "## Monaco" in text and "apportioned" in text.lower()
    assert "**Scar (Goodtimeswithscar)**" in text and "19 videos read" in text and "docs/builders/scar.md" in text
    assert "| Scar | 60% | 90% | 100% |" in text
    assert "mc-generator" in text.split("shared skills")[1]


def test_research_doc_sources_are_read():
    s = credit_report.sources(credit_report.research_doc("mead"))
    assert s["person"] == "Syd Mead" and s["sources"] > 5 and "channel" not in s
