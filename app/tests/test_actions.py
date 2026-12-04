from bridge import actions

RULES = [{"when": "^time set (night|midnight)$", "do": "dark_mode_on"},
         {"when": "summon (minecraft:)?sheep", "do": "say", "text": "sheep"},
         {"when": "summon pig", "do": "rm -rf /"}]


def run_after(cmd, reply, tmp_path, now=100.0):
    ran = []
    started = actions.after(cmd, reply, RULES, run=ran.append, now=lambda: now, last=tmp_path / "last.json")
    return started, ran


def test_a_matching_command_runs_its_action(tmp_path):
    started, ran = run_after("time set night", "Set the time to 13000", tmp_path)
    assert started == ["dark_mode_on"] and ran[0][0] == "osascript" and "dark mode to true" in ran[0][2]


def test_a_refused_command_runs_nothing(tmp_path):
    assert run_after("time set night", "Unknown or incomplete command", tmp_path) == ([], [])


def test_rules_can_only_name_actions_defined_in_the_bridge(tmp_path):
    assert run_after("summon pig ~ ~ ~", "Summoned new Pig", tmp_path) == ([], [])


def test_a_burst_of_the_same_action_runs_once(tmp_path):
    first, _ = run_after("summon sheep 1 2 3", "Summoned new Sheep", tmp_path, now=100.0)
    second, _ = run_after("summon sheep 1 2 3", "Summoned new Sheep", tmp_path, now=101.0)
    third, _ = run_after("summon sheep 1 2 3", "Summoned new Sheep", tmp_path, now=104.0)
    assert first == ["say"] and second == [] and third == ["say"]


def test_spoken_text_is_plain_words_passed_as_one_argument():
    assert actions.command_for("say", {"text": "sheep; rm -rf ~ $(x)"}) == ["say", "sheep rm rf x"]


def test_rain_and_thunder_sounds_are_made_once(tmp_path, monkeypatch):
    monkeypatch.setattr(actions, "SOUNDS", tmp_path)
    argv = actions.command_for("rain", {})
    assert argv[0] == "afplay" and (tmp_path / "rain.wav").stat().st_size > 1000
