"""The harness names itself; nothing assumes Claude."""

from bridge import harness


def test_reads_the_environment():
    assert harness._from_env({"OPENCODE_PID": "1"}) == "OpenCode"
    assert harness._from_env({"CLAUDECODE": "1"}) == "Claude Code"
    assert harness._from_env({"CODEX_HOME": "/x"}) == "Codex"
    assert harness._from_env({}) is None


def test_opencode_is_detected(monkeypatch):
    monkeypatch.delenv("CRAFT_HARNESS", raising=False)
    monkeypatch.setenv("OPENCODE", "1")
    assert harness.name() == "OpenCode"


def test_claude_code_is_detected(monkeypatch):
    monkeypatch.delenv("CRAFT_HARNESS", raising=False)
    for key in ("OPENCODE", "OPENCODE_PID"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CLAUDECODE", "1")
    assert harness.name() == "Claude Code"


def test_an_override_wins(monkeypatch):
    monkeypatch.setenv("OPENCODE", "1")
    monkeypatch.setenv("CRAFT_HARNESS", "My Harness")
    assert harness.name() == "My Harness"


def test_agent_labels_use_real_names():
    from bridge.status import HARNESS, agent_label
    assert agent_label("claude") == HARNESS
    assert agent_label("wright") == "Frank Lloyd Wright"
    assert agent_label("cortez") == "Cortezerino"
    assert agent_label("mystery") == "mystery"
