import json

import pytest

from bridge import stats


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LEVEL", "world-v2")
    return tmp_path


def test_block_cells_counts_each_block_type():
    cells = stats.block_cells(["fill 0 0 0 1 1 1 stone", "fill 0 0 0 0 0 2 air destroy",
                               "setblock 1 2 3 minecraft:oak_leaves[persistent=true]", "say hi"])
    assert cells == {"stone": 8, "air": 3, "oak_leaves": 1}


def test_events_are_appended_with_the_world(app):
    stats.log_event("blocks", label="Hut", cells={"stone": 8})
    stats.log_event("undo", name="Hut")
    rows = stats.read(stats.EVENTS)
    assert [r["kind"] for r in rows] == ["blocks", "undo"]
    assert rows[0]["world"] == "world-v2" and rows[0]["ts"].endswith("Z")


def test_emails_addresses_and_secrets_are_masked_in_the_log(app):
    stats.log_event("heard", prompt="mail jo.doe@example.co.uk from 192.168.1.20:8765, password: hunter2, "
                                    "token=abc123 and sk-ant-0123456789abcdefghij")
    line = stats.EVENTS.read_text()
    for gone in ("jo.doe", "example.co.uk", "192.168", "hunter2", "abc123", "sk-ant"):
        assert gone not in line
    assert "<email>" in line and "<address>" in line and "password: <secret>" in line
    assert stats.private("build a 120-block tower at 10 64 -5 by 26.3") == "build a 120-block tower at 10 64 -5 by 26.3"


def test_a_log_already_written_can_be_scrubbed(app):
    stats.LOGS.mkdir()
    stats.EVENTS.write_text('{"prompt": "ask me@example.com"}\n{"prompt": "a tower"}\n')
    assert stats.scrub(stats.EVENTS) == 1
    assert "me@example.com" not in stats.EVENTS.read_text() and "a tower" in stats.EVENTS.read_text()


def row(kind, ts, **extra):
    return json.dumps({"type": kind, "timestamp": f"2026-12-02T10:00:{ts:02d}.000Z", **extra})


def test_a_session_becomes_turns_with_tokens_tools_and_agents(tmp_path):
    usage = {"input_tokens": 2, "cache_creation_input_tokens": 100,
             "cache_read_input_tokens": 900, "output_tokens": 50,
             "output_tokens_details": {"thinking_tokens": 20}}
    tool = {"type": "tool_use", "id": "t1", "name": "Agent", "input": {}}
    write = {"type": "tool_use", "id": "t2", "name": "Write",
             "input": {"file_path": "/x/a.py", "content": "a\nb\n"}}
    lines = [
        row("user", 0, uuid="u1", message={"role": "user", "content": "build a tower"}),
        # one API message split over two rows: counted once
        row("assistant", 3, message={"id": "m1", "model": "opus", "usage": usage, "content": [tool]}),
        row("assistant", 3, message={"id": "m1", "model": "opus", "usage": usage, "content": [write]}),
        row("user", 4, message={"role": "user", "content": [{"type": "tool_result"}]}),
        row("user", 10, uuid="u2", message={"role": "user", "content": "<task-notification>x"}),
        row("assistant", 12, message={"id": "m2", "model": "opus", "usage": usage, "content": []}),
    ]
    (tmp_path / "s1.jsonl").write_text("\n".join(lines))
    sub = tmp_path / "s1" / "subagents"
    sub.mkdir(parents=True)
    (sub / "agent-a1.meta.json").write_text(json.dumps(
        {"agentType": "synn0", "toolUseId": "t1", "model": "opus"}))
    (sub / "agent-a1.jsonl").write_text("\n".join([
        row("user", 4, message={"role": "user", "content": "go"}),
        row("assistant", 9, message={"id": "m9", "model": "opus", "usage": usage, "content": []})]))
    first, second = stats.parse_session(tmp_path / "s1.jsonl")
    assert first["kind"] == "prompt" and first["prompt"] == "build a tower"
    assert first["first_reply_seconds"] == 3 and first["seconds"] == 4
    assert first["models"]["opus"]["calls"] == 1 and first["models"]["opus"]["cache_read"] == 900
    assert first["tools"] == {"Agent": 1, "Write": 1}
    assert first["files_changed"] == [{"path": "/x/a.py", "op": "write", "lines": 2}]
    (agent,) = first["agents"]
    assert agent["type"] == "synn0" and agent["seconds"] == 5
    assert second["kind"] == "notification"


def test_each_agent_keeps_the_full_prompt_it_was_given(tmp_path):
    brief = "Build a lighthouse.\n" + "Cube at 10 64 -5 facing north. " * 200 + "Mail me@example.com"
    launch = {"type": "tool_use", "id": "t1", "name": "Agent",
              "input": {"subagent_type": "pearl", "description": "lighthouse", "prompt": brief}}
    (tmp_path / "s1.jsonl").write_text("\n".join([
        row("user", 0, uuid="u1", message={"role": "user", "content": "a lighthouse"}),
        row("assistant", 1, message={"id": "m1", "model": "opus", "content": [launch]})]))
    sub = tmp_path / "s1" / "subagents"
    sub.mkdir(parents=True)
    for name, tool_use in (("a1", "t1"), ("a2", "gone")):  # a2: its launching call is not found
        (sub / f"agent-{name}.meta.json").write_text(json.dumps({"agentType": "pearl", "toolUseId": tool_use}))
        (sub / f"agent-{name}.jsonl").write_text(row("user", 2, message={"role": "user", "content": "as received"}))
    (turn,) = stats.parse_session(tmp_path / "s1.jsonl")
    by_id = {a["id"]: a for a in turn["agents"]}
    full = by_id["a1"]["prompt"]
    assert full.startswith("Build a lighthouse.\n") and len(full) > 2000  # whole, not cut short
    assert "me@example.com" not in full and by_id["a1"]["subagent_type"] == "pearl"
    assert by_id["a2"]["prompt"] == "as received"
    assert turn["prompt"] == "a lighthouse"


def test_collect_keeps_turns_after_the_transcript_is_gone(app, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "s1.jsonl").write_text(row("user", 0, uuid="u1",
                                      message={"role": "user", "content": "hello"}))
    assert stats.collect(src) == 1
    (src / "s1.jsonl").unlink()
    assert stats.collect(src) == 1


def test_an_achievement_line_names_what_how_and_by_what():
    s = {"outcome": "Built a pond.", "builds": ["Pond"], "files": [], "prompt": "pond",
         "seconds": 125, "feedback_seconds": 0.8, "cells_placed": 4000, "cells_cleared": 10,
         "tokens": {"input": 10, "cache_write": 90, "cache_read": 900, "output": 100},
         "agents": [{"type": "scar", "model": "claude-opus-5-5", "seconds": 90}]}
    line = stats.achievement(s)
    assert line.startswith("Achieved Built a pond, measured by 2m05s from request to finish")
    assert "4,000 blocks placed" in line and "90% read from cache" in line
    assert "by doing scar (opus-5-5, 1m30s)" in line and line.endswith("Why it matters: ")


def test_every_block_command_is_logged_with_its_error(app, monkeypatch):
    from bridge import placing as bridge

    class Rcon:
        def command(self, c):
            if c.startswith("list"):
                return "There are 0 of a max of 20 players online: "
            return "Successfully filled 8 block(s)" if c.startswith("fill") else "Unknown block type"

    monkeypatch.setenv("BRIDGE_LIVE", "0")
    monkeypatch.setattr(bridge.live.Live, "connect", classmethod(lambda cls: None))
    bridge.send(Rcon(), ["fill 0 0 0 1 1 1 stone", "setblock 5 5 5 dirt"], 0, label="Hut")
    rows = stats.read(stats.BLOCKS)
    assert [r["command"] for r in rows] == ["fill 0 0 0 1 1 1 stone", "setblock 5 5 5 dirt"]
    assert rows[0]["label"] == "Hut" and rows[0]["world"] == "world-v2" and "error" not in rows[0]
    assert rows[1]["error"] == "Unknown block type"


def test_block_log_can_be_turned_off(app, monkeypatch):
    monkeypatch.setenv("CRAFT_LOG_BLOCKS", "0")
    stats.log_blocks(["setblock 0 0 0 stone"], "x", "rcon")
    assert not stats.BLOCKS.exists()


def test_an_empty_token_count_counts_as_none():
    from bridge import stats
    usage = stats.Usage()
    usage.add({"message": {"id": "m1", "model": "claude", "usage": {
        "input_tokens": 5, "cache_creation_input_tokens": None, "cache_read_input_tokens": None,
        "output_tokens": 7, "output_tokens_details": {"thinking_tokens": None}}}})
    m = usage.models["claude"]
    assert (m["input"], m["cache_write"], m["cache_read"], m["output"], m["thinking"]) == (5, 0, 0, 7, 0)
