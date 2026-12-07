import pytest

from bridge.common import set_env
from bridge.spec import parse_params
from bridge.startup import cmd_setup
from bridge.where import player_pose, resolve_player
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


def test_setup_generates_a_password_once(tmp_path, capsys):
    example, env = tmp_path / ".env.example", tmp_path / ".env"
    example.write_text("MC_PLAYER=\nRCON_PASSWORD=change-me\n")
    cmd_setup(env, example, lambda: "10.0.0.5", tmp_path / "JOIN.txt")
    first = env.read_text()
    password = first.split("RCON_PASSWORD=")[1].splitlines()[0]
    assert len(password) == 48
    cmd_setup(env, example, lambda: "10.0.0.5", tmp_path / "JOIN.txt")  # a second run keeps it
    assert env.read_text() == first
    assert "BEDROCK_ADDRESS=10.0.0.5\n" in first
    cmd_setup(env, example, lambda: "10.0.0.9", tmp_path / "JOIN.txt")  # the address changed
    assert "BEDROCK_ADDRESS=10.0.0.9\n" in env.read_text()
    set_env("BEDROCK_ADDRESS", "play.example.com", env)
    cmd_setup(env, example, lambda: "10.0.0.9", tmp_path / "JOIN.txt")  # a host name is left alone
    assert "BEDROCK_ADDRESS=play.example.com\n" in env.read_text()
    said = capsys.readouterr().out
    assert password not in said and "10.0.0" not in said  # neither is ever printed
    assert "10.0.0.9" not in (tmp_path / "JOIN.txt").read_text()  # a host name was set by hand
    assert "play.example.com" in (tmp_path / "JOIN.txt").read_text()


def test_first_lone_player_becomes_me(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("MC_PLAYER=\nRCON_PASSWORD=x\n")
    monkeypatch.delenv("MC_PLAYER", raising=False)
    assert resolve_player(FakeRcon("carol"), None, env) == "carol"
    assert "MC_PLAYER=carol\n" in env.read_text()
    monkeypatch.setenv("MC_PLAYER", "carol")
    resolve_player(FakeRcon("dave"), None, env)  # already set: not replaced
    assert "MC_PLAYER=carol\n" in env.read_text()


def test_set_env_adds_a_missing_key(tmp_path):
    env = tmp_path / ".env"
    set_env("A", "1", env)
    set_env("A", "2", env)
    assert env.read_text() == "A=2\n"
