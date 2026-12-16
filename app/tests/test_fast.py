import pytest

from bridge import fast


class Server:
    def __init__(self):
        self.sent = []

    def command(self, cmd):
        self.sent.append(cmd)
        return "Summoned new Lightning Bolt" if "lightning" in cmd else "ok"


def view(rcon, player):
    return (0.5, 64.0, 0.5), 0.0, 30.0


def look(rcon, pos, yaw, pitch):
    return (0, 63, 6), (0, 64, 5)


def run(prompt, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    s = Server()
    done = fast.run(s, "Steve", prompt, look, view)
    return done, s.sent


@pytest.mark.parametrize("prompt", [
    "Phoebe", "Put a whole bunch of sheep there.", "bunch of pigs here", "Add spiders.", "more sheep", "Add more.", "more", "Add sheet.", "sheep.", "Pigs!", "Turn those spiders into pigs.",
    "Set those sheep on fire.", "set them on fire", "Make them giant.", "make the cows tiny", "Make one rainbow",
    "Lightning", "make it explode", "blow up those spiders", "blow them up", "ok, now set them on fire", "Okay now make them huge.", "and then lightning", "Alright, make it night now.", "Make them blow up.", "make the sheep explode", "Make it night.", "make it nighttime.", "daytime", "make it stormy", "stop time", "Make my player go a lot faster",
    "jump higher", "night vision", "make me giant", "Make me normal", "take me to the castle",
    "put another one over there", "Undo that.", "Make them bigger.", "make the pigs smaller", "Light them on fire.", "make me bigger"])
def test_demo_phrases_are_fast(prompt):
    assert fast.match(prompt), prompt


@pytest.mark.parametrize("prompt", [
    "make logical commits", "Build Fallingwater on a lake", "put the Water Lilies painting in front of me",
    "make the beach look like Monet painted it", "bunch of dragons here", "what effort is used?"])
def test_everything_else_goes_to_the_model(prompt):
    found = fast.match(prompt)
    assert not found or found[1][0].startswith("bunch")   # a matched phrase with an unknown mob does nothing


def test_phoebe_starts_its_chain(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(fast.subprocess, "Popen", lambda args, **kw: started.append(args))
    done, sent = run("Phoebe!", tmp_path, monkeypatch)
    assert started and started[0][-6:] == ["chain", "phoebe", "0", "64", "5", "Steve"]
    assert len(done) == 1 and sent == []


def test_them_means_what_the_fast_path_last_made(tmp_path, monkeypatch):
    run("bunch of cows here", tmp_path, monkeypatch)
    _done, sent = run("set them on fire", tmp_path, monkeypatch)
    assert "type=cow" in sent[-1] and "Fire:200s" in sent[-1]


def test_an_unknown_mob_does_nothing(tmp_path, monkeypatch):
    done, sent = run("bunch of dragons here", tmp_path, monkeypatch)
    assert done is None and sent == []


def test_a_chain_chimes_after_every_step(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(fast.time, "sleep", lambda s: None)
    s = Server()
    done = fast.run_chain(s, "Steve", "phoebe", (0, 64, 5))
    bells = [i for i, c in enumerate(s.sent) if fast.CHIME in c]
    assert len(done) == len(fast.CHAINS["phoebe"]) == len(bells) == 5
    assert sum(c.startswith("summon sheep") for c in s.sent) == fast.BUNCH
    order = ["summon sheep", "jeb_", "base set 2", "base set 5", "explosion_emitter"]
    last = -1
    for word in order:
        at = next(i for i, c in enumerate(s.sent) if word in c)
        assert at > last, word
        last = at
    pitches = [float(s.sent[i].split()[-1]) for i in bells]
    assert pitches == sorted(pitches)


def test_add_more_means_more_of_the_last_mob(tmp_path, monkeypatch):
    run("bunch of spiders here", tmp_path, monkeypatch)
    _done, sent = run("Add more.", tmp_path, monkeypatch)
    assert sum(c.startswith("summon spider") for c in sent) == fast.BUNCH


def test_one_word_phrases_are_not_taken_for_mob_names():
    for word in ("explode", "lightning", "undo", "night", "phoebe"):
        found = fast.match(word)
        assert found and "bunch" not in repr(found[0].__code__.co_names), word


def test_explode_blows_up_them_when_there_are_some(tmp_path, monkeypatch):
    run("bunch of sheep here", tmp_path, monkeypatch)
    _done, sent = run("explode.", tmp_path, monkeypatch)
    assert any("explosion_emitter" in c and "type=sheep" in c for c in sent)
    assert not any(c.startswith("summon tnt") for c in sent)


def test_slash_runs_the_command_as_said():
    class Rcon:
        sent = []

        def command(self, c):
            self.sent.append(c)
            return "ok"

    for said, sent in [("slash give me a diamond sword", "give steve diamond_sword"),
                       ("Slash time set day.", "time set day"),
                       ("slash give me diamond_sword 3", "give steve diamond_sword 3"),
                       ("slash summon pig", "execute at steve run summon pig"),
                       ("slash tp me 100 80 -40", "tp steve 100 80 -40")]:
        rule, m = fast.match(said)
        ctx = fast.Ctx(Rcon(), "steve", None, None)
        rule(ctx, m)
        assert Rcon.sent[-1] == sent


def test_saved_build_phrases_are_fast_only_for_a_whole_match():
    assert fast.match("Put the hearth house there.")[1][1] == "hearth house"
    assert fast.match("Put another RuPaul over there.")[1][1] == "rupaul"
    assert fast.match("Make a little stone platform right there.") is None


def test_blocked_prompts_are_told_to_the_model_later(tmp_path, monkeypatch):
    monkeypatch.setattr(fast, "UNTOLD", tmp_path / "untold.json")
    fast.remember_untold("sheep", ["summoned 12 sheep"])
    fast.remember_untold("Put the hearth house there.", ["putting hearth_house (4 files)"])
    assert fast.take_untold() == ['"sheep": summoned 12 sheep',
                                  '"Put the hearth house there.": putting hearth_house (4 files)']
    assert fast.take_untold() == []


@pytest.mark.parametrize("prompt,number", [("go to 7", "7"), ("Go to 12.", "12"), ("take me to number 3", "3")])
def test_go_to_a_number_is_a_numbered_test_build(prompt, number, monkeypatch):
    ran = []
    monkeypatch.setattr(fast, "detached", lambda c, args, what: ran.append(args))
    action, m = fast.match(prompt)
    action(None, m)
    assert ran == [["go", f"rate-{number}"]]


def test_take_me_to_a_named_build_still_goes_by_name(monkeypatch):
    ran = []
    monkeypatch.setattr(fast, "detached", lambda c, args, what: ran.append(args))
    action, m = fast.match("take me to the castle")
    action(None, m)
    assert ran == [["go", "castle"]]


@pytest.mark.parametrize("value, blocks", [(None, True), ("1", True), ("0", False), ("off", False)])
def test_fast_path_skips_the_model_by_default(monkeypatch, value, blocks):
    if value is None:
        monkeypatch.delenv("CRAFT_FAST_BLOCK", raising=False)
    else:
        monkeypatch.setenv("CRAFT_FAST_BLOCK", value)
    assert fast.blocks_model() is blocks
