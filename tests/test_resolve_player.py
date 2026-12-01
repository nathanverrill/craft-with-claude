import pytest

from bridge.__main__ import parse_params, player_pose, resolve_player
from bridge.rcon import RconError


class FakeRcon:
    def __init__(self, *online):
        self.reply = f"There are {len(online)} of a max of 20 players online: " + ", ".join(online)

    def command(self, cmd):
        return self.reply


def test_explicit_name_wins(monkeypatch):
    monkeypatch.setenv("MC_PLAYER", "alice")
    assert resolve_player(FakeRcon("alice"), "bob") == "bob"


def test_first_preferred_player_online(monkeypatch):
    monkeypatch.setenv("MC_PLAYER", "alice,.alice")
    assert resolve_player(FakeRcon(".alice", "carol"), None) == ".alice"
    assert resolve_player(FakeRcon(".alice", "alice"), None) == "alice"


def test_falls_back_to_only_player(monkeypatch):
    monkeypatch.setenv("MC_PLAYER", "alice")
    assert resolve_player(FakeRcon("carol"), None) == "carol"


def test_ambiguous_raises(monkeypatch):
    monkeypatch.delenv("MC_PLAYER", raising=False)
    with pytest.raises(RconError):
        resolve_player(FakeRcon("bob", "carol"), None)


@pytest.mark.parametrize("name", ["@a", "bob run kill", "a\nstop", ""])
def test_player_name_rejected_before_reaching_server(name):
    with pytest.raises(RconError):
        player_pose(None, name)  # rcon is never touched


def test_params_accept_numbers_and_block_ids():
    assert parse_params(["height=30", "block=minecraft:oak_log[axis=y]"]) == {
        "height": 30, "block": "minecraft:oak_log[axis=y]"}


@pytest.mark.parametrize("value", ["stone replace air", "stone\nstop", "stone;op x"])
def test_params_reject_anything_else(value):
    with pytest.raises(SystemExit):
        parse_params([f"block={value}"])
