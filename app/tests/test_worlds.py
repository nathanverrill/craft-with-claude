import tarfile

import pytest

from bridge import ledger, worlds


@pytest.fixture
def app(tmp_path, monkeypatch):
    """An empty app folder to work in, with no LEVEL set."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("LEVEL", raising=False)
    return tmp_path


def make_world(app, name):
    (app / "server" / name).mkdir(parents=True)
    (app / "server" / name / "level.dat").write_bytes(b"x")


def test_world_names():
    assert worlds.world_name("v3") == worlds.world_name("3") == "world-v3"
    assert worlds.world_name("world-v3") == "world-v3"
    assert worlds.world_name("runway") == "runway"
    with pytest.raises(SystemExit):
        worlds.world_name("../server")


def test_level_and_paths_follow_the_setting(app, monkeypatch):
    assert worlds.level() == "world"
    monkeypatch.setenv("LEVEL", "world-v2")
    assert worlds.region_dir() == "server/world-v2/dimensions/minecraft/overworld/region"
    assert worlds.ledger_dir() == worlds.LEDGERS / "world-v2"
    monkeypatch.setenv("LEVEL", "a b")
    with pytest.raises(SystemExit):
        worlds.level()


def test_the_plain_world_keeps_an_old_build_list(app):
    assert worlds.ledger_dir() == worlds.LEDGERS / "world"
    (app / "builds").mkdir()
    (app / "builds" / "index.json").write_text("[]")
    assert str(worlds.ledger_dir()) == "builds"


def test_each_world_has_its_own_build_list(app, monkeypatch):
    monkeypatch.setenv("LEVEL", "world-v1")
    ledger.record(((0, 64, 0), (1, 64, 1)), {(0, 64, 0): "dirt"}, name="Hut")
    monkeypatch.setenv("LEVEL", "world-v2")
    assert ledger.entries() == []
    monkeypatch.setenv("LEVEL", "world-v1")
    (entry,) = ledger.entries()
    assert entry["undo"] == ["1-0.json.gz"]  # a bare name: the list can move with its world
    assert ledger.load_cells(ledger.undo_path(entry["undo"][0])) == {(0, 64, 0): "dirt"}
    ledger.remove(entry["id"])
    assert not list((app / "builds/.worlds/world-v1/.undo").iterdir())


def test_switch_new_and_load(app, monkeypatch):
    make_world(app, "world-v2")
    monkeypatch.setenv("LEVEL", "world-v2")
    settings, restarts = {}, []

    def set_env(key, value):
        settings[key] = value

    with pytest.raises(SystemExit):  # exists already
        worlds.switch("world-v2", set_env, new=True, restart=lambda: restarts.append(1))
    with pytest.raises(SystemExit):  # does not exist
        worlds.switch("world-v1", set_env, new=False, restart=lambda: restarts.append(1))
    worlds.switch("world-v3", set_env, new=True, restart=lambda: restarts.append(1))
    assert settings == {"LEVEL": "world-v3"} and worlds.level() == "world-v3" and restarts
    worlds.switch("world-v2", set_env, new=False, restart=lambda: restarts.append(1))
    assert settings == {"LEVEL": "world-v2"} and len(restarts) == 2


def test_save_archives_the_world_and_its_build_list(app, monkeypatch):
    make_world(app, "world-v2")
    (app / "server/world-v2/session.lock").write_bytes(b"")
    monkeypatch.setenv("LEVEL", "world-v2")
    ledger.record(((0, 64, 0), (1, 64, 1)), {(0, 64, 0): "dirt"}, name="Hut")
    flushed = []
    out = worlds.save(flush=lambda: flushed.append(1))
    assert flushed and out.name == "world-v2.tar.gz"
    with tarfile.open(out) as tar:
        names = set(tar.getnames())
    assert {"world-v2/level.dat", "index.json", ".undo/1-0.json.gz"} <= names
    assert "world-v2/session.lock" not in names
    assert worlds.save().name != "world-v2.tar.gz"  # never replaces an archive
