import pytest

from bridge.rcon import Rcon, RconError


def test_offline_answers_loading_and_refuses_changes(monkeypatch):
    monkeypatch.setenv("BRIDGE_OFFLINE", "1")
    r = Rcon("127.0.0.1", 1, "x")  # nothing is contacted
    assert r.command("execute if loaded 0 64 0").startswith("Test passed")
    assert "0 of a max" in r.command("list")
    assert r.command("forceload add 0 0 15 15")
    with pytest.raises(RconError):
        r.command("fill 0 0 0 1 1 1 stone")
    r.close()
