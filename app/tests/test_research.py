"""The research dataset: full prompts, versioned and idempotent collection, the private archive
and redaction. Synthetic data only: never real transcripts or prompts."""
import hashlib
import json
from datetime import UTC, datetime

import pytest

from bridge import research, stats


def row(kind, t, **extra):
    return json.dumps({"type": kind, "timestamp": f"2026-12-01T00:00:{t:02d}+00:00", "version": "9.9.9", **extra})


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CRAFT_RESEARCH_ARCHIVE", str(tmp_path / "archive"))
    return tmp_path


def test_full_prompts_their_lengths_and_what_each_row_holds(app):
    long = "Please build " + "a very long request. " * 200
    pasted = "do this <pasted_content id=1>lots of pasted text</pasted_content id=1>"
    usage = {"input_tokens": 10, "cache_read_input_tokens": 900, "cache_creation_input_tokens": 90}
    lines = [
        row("user", 0, uuid="u1", message={"role": "user", "content": long}),
        row("assistant", 1, message={"id": "m1", "model": "opus", "usage": usage, "content": []}),
        row("user", 2, message={"role": "user", "content": [{"type": "tool_result", "is_error": True}]}),
        row("user", 3, uuid="u2", message={"role": "user", "content": pasted}),
        row("user", 4, uuid="u3", message={"role": "user", "content": "<pasted_content id=2>x</pasted_content id=2>"}),
        row("user", 5, uuid="u4", message={"role": "user", "content": "This session is being continued from a previous conversation..."}),
        row("user", 6, uuid="u5", message={"role": "user", "content": "[Request interrupted by user]"}),
        row("queue-operation", 7, operation="enqueue", content="make it night"),
        row("system", 7, uuid="s1", preventContinuation=True),
    ]
    (app / "s1.jsonl").write_text("\n".join(lines))
    turns = stats.parse_session(app / "s1.jsonl")
    first = turns[0]
    assert first["prompt"] == long and first["prompt_chars"] == len(long) > 2000  # whole, not cut short
    assert first["prompt_words"] == len(long.split()) and first["schema"] == f"turn/{stats.VERSION}"
    assert first["tool_errors"] == 1 and first["peak_context_tokens"] == 1000
    assert first["claude_code_version"] == "9.9.9" and "input_class" in first["derived"]
    assert [t["input_class"] for t in turns] == ["human", "mixed", "pasted", "continuation", "interruption", "human"]
    assert [t["kind"] for t in turns] == ["prompt", "prompt", "prompt", "notification", "notification", "prompt"]
    assert turns[-1]["hook_ended"] and turns[-1]["prompt"] == "make it night"
    assert turns[1]["first_reply_seconds"] is None  # no reply seen: recorded as missing, not as failure


def test_an_empty_launch_prompt_does_not_erase_the_agents_brief(app):
    launch = {"type": "tool_use", "id": "t1", "name": "Agent", "input": {"subagent_type": "pearl", "prompt": ""}}
    (app / "s1.jsonl").write_text("\n".join([
        row("user", 0, uuid="u1", message={"role": "user", "content": "go"}),
        row("assistant", 1, message={"id": "m1", "model": "opus", "content": [launch]})]))
    sub = app / "s1" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-a1.meta.json").write_text(json.dumps({"agentType": "pearl", "toolUseId": "t1"}))
    (sub / "agent-a1.jsonl").write_text(row("user", 2, message={"role": "user", "content": "the brief as received"}))
    (turn,) = stats.parse_session(app / "s1.jsonl")
    assert turn["agents"][0]["prompt"] == "the brief as received" and turn["agents"][0]["brief_chars"] == 21
    (sub / "agent-a1.jsonl").write_text(row("user", 2, isMeta=True, message={"role": "user", "content": "a meta brief"}))
    (turn,) = stats.parse_session(app / "s1.jsonl")
    assert turn["agents"][0]["prompt"] == "a meta brief" and turn["agents"][0]["brief_from_meta_row"]


def test_collection_is_idempotent_and_never_touches_an_older_version(app):
    src = app / "src"
    src.mkdir()
    (src / "s1.jsonl").write_text(row("user", 0, uuid="u1", message={"role": "user", "content": "hello"}))
    (app / "logs").mkdir()
    (app / "logs" / "turns.jsonl").write_text("old version, kept as it was\n")
    assert stats.collect(src) == 1
    before = stats.TURNS.read_text()
    (src / "s1.jsonl").touch()  # seen as changed: read again
    assert stats.collect(src) == 1 and stats.TURNS.read_text() == before  # no duplicate observation
    assert (app / "logs" / "turns.jsonl").read_text() == "old version, kept as it was\n"
    assert stats.TURNS.name == f"turns.v{stats.VERSION}.jsonl"


def test_the_archive_appends_growth_keeps_rewrites_as_versions_and_skips_memory(app):
    src = app / "project"
    (src / "memory").mkdir(parents=True)
    (src / "memory" / "MEMORY.md").write_text("not research data")
    t = src / "s1.jsonl"
    t.write_text("line 1\n")
    assert research.preserve(src)["new"] == 1
    t.write_text("line 1\nline 2\n")
    assert research.preserve(src)["append"] == 1
    assert research.preserve(src)["same"] == 1  # nothing new: nothing done
    t.write_text("rewritten\n")
    assert research.preserve(src)["version"] == 1
    live = research.archive() / "live" / "transcripts"
    assert (live / "s1.jsonl").read_text() == "rewritten\n"
    assert (live / "s1.jsonl.v1").read_text() == "line 1\nline 2\n"
    assert not (live / "memory").exists()
    actions = [json.loads(x)["action"] for x in (research.archive() / "live" / "manifest.jsonl").read_text().splitlines()]
    assert actions == ["new", "append", "version"]
    assert oct((research.archive() / "live").stat().st_mode)[-3:] == "700"


def test_named_terms_are_masked_from_their_hashes_alone(app):
    private = research.archive() / "private"
    private.mkdir(parents=True)
    (private / "redact.sha256").write_text(hashlib.sha256(b"acmecorp").hexdigest() + "\n")
    assert research.redact_terms("Work at AcmeCorp, not acmecorpx.") == "Work at [employer], not acmecorpx."
    assert "acmecorp" not in (private / "redact.sha256").read_text().lower()
    assert stats.mask("AcmeCorp mail me@example.com") == "[employer] mail <email>"


def test_conditions_change_only_when_an_instruction_file_does(app, monkeypatch):
    repo, memory = app / "repo", app / "mem"
    repo.mkdir()
    memory.mkdir()
    (repo / "CLAUDE.md").write_text("rules v1")
    (memory / "MEMORY.md").write_text("index")
    first = research.conditions(repo, memory)
    assert research.conditions(repo, memory)["fingerprint"] == first["fingerprint"]
    (repo / "CLAUDE.md").write_text("rules v2")
    second = research.conditions(repo, memory)
    assert second["fingerprint"] != first["fingerprint"]
    assert set(second["auto_loaded"]) == {"CLAUDE.md", "memory/MEMORY.md"}
    store = research.archive() / "instructions"
    assert (store / first["auto_loaded"]["CLAUDE.md"]).read_text() == "rules v1"  # each version kept once


def test_a_session_whose_turn_end_hook_never_ran_is_collected_later(app):
    src = app / "src"
    src.mkdir()
    t = src / "crashed.jsonl"
    t.write_text(row("user", 0, uuid="u1", message={"role": "user", "content": "first"}))
    assert stats.collect(src) == 1
    with t.open("a") as fh:  # the session went on, then crashed: no hook ran
        fh.write("\n" + row("user", 9, uuid="u2", message={"role": "user", "content": "second"}))
    assert stats.collect(src) == 2  # the next collection, from any session, picks it up


def test_derived_requests_link_observed_events_and_keep_guesses_apart(app):
    from bridge import research_derive as d
    turns = [{"session": "s1", "turn": "u1", "start": 1000.0, "end": 1100.0, "input_class": "human",
              "prompt": "build a tower", "models": {"claude-x": {"input": 10, "output": 10}},
              "agents": [{"models": {"claude-x": {"input": 10, "output": 10}}}]},
             {"session": "s1", "turn": "u2", "start": 1200.0, "input_class": "human", "prompt": "no, taller",
              "models": {"claude-x": {"input": 20, "output": 20}}},
             {"session": "s2", "turn": "v1", "start": 5000.0, "input_class": "human", "prompt": "a wall", "models": {}}]
    iso = lambda t: datetime.fromtimestamp(t, UTC).isoformat()
    events = [{"ts": iso(1001), "kind": "heard", "req": "r1", "prompt": "build a tower"},
              {"ts": iso(1004), "kind": "status", "step": "start", "req": "r1"},
              {"ts": iso(1020), "kind": "blocks", "cells": {"air": 50}, "req": "r1"},  # clearing: not yet visible
              {"ts": iso(1030), "kind": "blocks", "cells": {"stone": 8}, "req": "r1"},
              {"ts": iso(1090), "kind": "credit", "entry": 7, "req": "r1"},
              {"ts": iso(1095), "kind": "status", "step": "done", "req": "r1"},
              {"ts": iso(1300), "kind": "undo", "entry": 7, "ok": True, "req": "r2"},
              {"ts": iso(5001), "kind": "heard", "req": "r3", "prompt": "a wall"}]
    alloc = d.allocate(turns, {"s1": {"claude-x": 1.0}})
    assert round(sum(alloc.values()), 6) == 1.0  # the session's recorded cost, shared, not invented
    reqs = {r["req"]: r for r in d.requests(events, turns, alloc)}
    o = reqs["r1"]["observed"]
    assert o["turn"] == ["s1", "u1"] and o["first_feedback_seconds"] == 3 and o["first_block_seconds"] == 29
    assert o["outcome"] == "done" and o["builds"] == [7] and o["builds_undone_later"] == [7]
    assert reqs["r1"]["estimated"]["api_equivalent_usd"] > 0
    assert reqs["r3"]["estimated"]["api_equivalent_usd"] is None  # no cost record: unknown, not zero
    labels = {i["turn"]: i for i in d.infer(turns)}
    assert labels["u2"]["correction"] and labels["u2"]["inferred"] and not labels["u1"]["correction"]


def test_critic_scores_are_read_with_their_source(tmp_path):
    from bridge import research_derive as d
    (tmp_path / "monaco_fwhip_2.md").write_text("## Score: 7 / 10\n**Accuracy score: 4 / 10**\n")
    rows = d.critic_ratings(tmp_path)
    assert [(r["critic"], r["score_of_10"], r["label"]) for r in rows] == [("fwhip", 7.0, "overall"), ("fwhip", 4.0, "accuracy")]
    assert all(r["source"] == "AI critic agent" for r in rows)
