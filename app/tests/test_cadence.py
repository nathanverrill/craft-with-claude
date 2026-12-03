from bridge import cadence


def test_anything_under_a_step_shows_at_one_step():
    assert cadence.shown_at(100.0, 100.3, 1.0) == 101.0
    assert cadence.shown_at(100.0, 100.0, 1.0) == 101.0


def test_later_results_round_up_to_the_next_beat():
    assert cadence.shown_at(0.0, 4.6, 1.0) == 5.0
    assert cadence.shown_at(0.0, 5.0, 1.0) == 5.0
    assert cadence.shown_at(0.0, 5.01, 1.0) == 6.0


def test_the_step_is_a_variable():
    assert cadence.shown_at(0.0, 3.0, 5.0) == 5.0
    assert cadence.shown_at(0.0, 0.2, 0.5) == 0.5


def test_zero_step_turns_it_off():
    assert cadence.shown_at(0.0, 0.3, 0.0) == 0.3
    slept = []
    assert cadence.hold(0.0, 0.0, now=lambda: 0.3, sleep=slept.append) == 0.0 and not slept


def test_hold_sleeps_until_the_beat():
    slept = []
    waited = cadence.hold(10.0, 1.0, now=lambda: 10.4, sleep=slept.append)
    assert abs(waited - 0.6) < 1e-9 and slept == [waited]


def test_hold_never_waits_too_long_and_skips_without_an_arrival():
    slept = []
    assert cadence.hold(0.0, 30.0, now=lambda: 0.1, sleep=slept.append) == cadence.MAX_HOLD
    assert cadence.hold(None, 1.0, sleep=slept.append) == 0.0


def test_arrival_round_trips(tmp_path):
    path = tmp_path / "arrival.json"
    t = cadence.mark_arrival(path=path)
    assert cadence.arrival(path) == t
    assert cadence.arrival(tmp_path / "none.json") is None


def test_by_default_everything_rounds_up_to_the_next_whole_second(monkeypatch):
    monkeypatch.delenv("BRIDGE_CADENCE", raising=False)
    S = cadence.step()
    assert S == 1.0
    assert cadence.shown_at(0.0, 0.3, S) == 1.0
    assert cadence.shown_at(0.0, 1.2, S) == 2.0
    assert cadence.shown_at(0.0, 4.6, S) == 5.0
    assert cadence.shown_at(0.0, 9.4, S) == 10.0


def test_past_ten_seconds_nothing_is_held():
    assert cadence.shown_at(0.0, 12.3, 1.0) == 12.3


def test_a_ladder_can_still_be_set(monkeypatch):
    monkeypatch.setenv("BRIDGE_CADENCE", "0.5, 1, 1.5")
    assert cadence.step() == (0.5, 1.0, 1.5)
    assert cadence.shown_at(0.0, 0.3, cadence.step()) == 0.5
    monkeypatch.setenv("BRIDGE_CADENCE", "0")
    assert cadence.step() == 0.0
