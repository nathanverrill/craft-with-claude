import json

import pytest

from bridge.status import BAR, Status, marker_over, site_of


class FakeRcon:
    def __init__(self, bar_exists=True):
        self.sent, self.bar_exists = [], bar_exists
        self.solid = []  # cells (as strings) that are not air

    def command(self, cmd):
        self.sent.append(cmd)
        if cmd.startswith("execute if block"):
            return "Test failed" if cmd.split()[3:6] in self.solid else "Test passed"
        if cmd.startswith("bossbar get"):
            return "Custom bossbar [x] has a value of 0" if self.bar_exists else "No bossbar exists"
        return ""


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr("bridge.status.time.sleep", lambda s: None)


def status_for(rcon, request="Put a giant red thing on the house"):
    return Status(rcon, request, (10, 64, 10))


def names(sent):
    """Every title that was put on a bar."""
    out = []
    for cmd in sent:
        if " name " in cmd or cmd.startswith("bossbar add"):
            out.append(json.loads(cmd[cmd.index("{"):])["text"])
    return out


def test_bar_shows_what_was_asked_and_no_counts():
    rcon = FakeRcon()
    with status_for(rcon) as status:
        status.begin(200)
        for n in range(1, 201):
            status.progress(n)
    shown = names(rcon.sent)
    assert shown[0] == "Claude: Put a giant red thing on the house"
    assert shown[-1] == "Claude: Put a giant red thing on the house - done"
    assert not any(ch.isdigit() for text in shown for ch in text)  # no "12/50" noise


def test_marker_goes_up_and_comes_down():
    rcon = FakeRcon()
    with status_for(rcon):
        pass
    sent = rcon.sent
    assert "setblock 9 64 9 iron_block" in sent and "setblock 11 64 11 iron_block" in sent
    assert "setblock 10 65 10 beacon" in sent
    assert "setblock 10 66 10 yellow_stained_glass" in sent
    assert "setblock 10 66 10 green_stained_glass" in sent
    assert "fill 10 65 10 10 65 10 air replace beacon" in sent  # taken down again
    assert "fill 10 66 10 10 66 10 air replace green_stained_glass" in sent
    assert sent[-1] == f"bossbar remove {BAR}"


def test_beacon_never_replaces_a_block_that_is_there():
    rcon = FakeRcon()
    rcon.solid = [["10", "64", "10"]]  # the centre of the base is solid ground
    with status_for(rcon):
        pass
    assert not any(c.startswith("setblock 10 64 10") for c in rcon.sent)


def test_beacon_floats_over_the_middle_of_the_build():
    assert marker_over(((100, 70, 50), (120, 90, 60))) == (110, 93, 55)
    assert marker_over(((0, 70, 0), (4, 319, 4))) == (2, 317, 2)  # stays inside the world


def test_beacon_follows_the_build_as_it_grows():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.cover(((0, 64, 0), (10, 70, 10)))
    assert status.origin == (5, 73, 5) and "setblock 5 74 5 beacon" in rcon.sent
    status.cover(((0, 64, 0), (10, 80, 30)))  # a later pass builds higher and further
    assert status.origin == (5, 83, 15)
    assert "fill 5 74 5 5 74 5 air replace beacon" in rcon.sent
    assert "setblock 5 84 15 beacon" in rcon.sent


def test_site_of_reads_every_fill_and_setblock():
    cmds = ["fill 5 64 5 9 70 8 stone", "setblock 2 80 12 glass", "say hi"]
    assert site_of(cmds) == ((2, 64, 5), (9, 80, 12))
    assert site_of(["say hi"]) is None


def test_failure_shows_red():
    rcon = FakeRcon()
    with pytest.raises(RuntimeError), status_for(rcon):
        raise RuntimeError
    assert "setblock 10 66 10 red_stained_glass" in rcon.sent
    assert not any("green_stained_glass" in c for c in rcon.sent)


def test_each_agent_gets_a_bar_that_says_what_it_does():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.agent("scar", "shaping the gorge")
    status.agent("grian", "building the house")
    status.agent("scar", "planting trees")
    assert names(rcon.sent) == ["scar: shaping the gorge", "grian: building the house",
                                "scar: planting trees"]
    status.agent_done("scar")
    assert "bossbar remove craft:agent_scar" in rcon.sent
    status.finish()
    assert "bossbar remove craft:agent_grian" in rcon.sent


def test_agent_names_are_checked():
    with pytest.raises(ValueError):
        status_for(FakeRcon()).agent("x; stop", "bad")


def test_quotes_in_the_request_cannot_break_the_command():
    rcon = FakeRcon()
    status_for(rcon, 'say "hi" {\\} now').start()
    assert names(rcon.sent)[0] == 'Claude: say "hi" {\\} now'


def test_attach_resumes_a_saved_request_and_ignores_a_stale_one(tmp_path):
    path = tmp_path / "status.json"
    saved = status_for(FakeRcon())
    saved.agent("scar", "shaping")
    saved.save(path)
    again = Status.attach(FakeRcon(), path)
    assert again.request == saved.request and again.agents == {"scar": "shaping"}
    assert not again.own
    assert Status.attach(FakeRcon(bar_exists=False), path) is None
    assert not path.exists()
