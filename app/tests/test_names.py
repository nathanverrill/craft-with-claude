"""Naming the build under the crosshair: arithmetic on the build list's boxes."""
from bridge.names import direction, enters, label, looked_at


def entry(i, name, lo, hi, say=None):
    return {"id": i, "name": name, "say": say, "lo": list(lo), "hi": list(hi)}


def test_a_ray_enters_a_box_ahead_and_misses_one_beside():
    east = direction(-90, 0)  # yaw -90 looks toward +x
    assert abs(enters((0, 64, 0.5), east, (10, 60, -5), (20, 70, 5)) - 10) < 1e-6
    assert enters((0, 64, 0.5), east, (10, 60, 20), (20, 70, 30)) is None
    assert enters((15, 64, 0.5), east, (10, 60, -5), (20, 70, 5)) == 0  # standing inside


def test_the_first_structure_is_named_as_a_whole():
    east = direction(-90, 0)
    items = [
        entry(75, "a large realistic walk-through heart", (10, 60, -10), (30, 80, 10)),
        entry(76, "make the heart more detailed", (10, 60, -10), (30, 80, 10)),
        entry(90, "heart: valves", (12, 62, -2), (18, 70, 2)),  # a pass inside it
        entry(91, "heart (sketch)", (5, 60, -10), (40, 90, 10)),  # never named
        entry(92, "fix", (10, 64, 0), (10, 64, 0)),  # too small
        entry(8, "RuPaul statue", (100, 60, -10), (130, 200, 10)),  # behind it
    ]
    found = looked_at((0, 64, 0.5), east, items, 320)
    assert found["id"] in (75, 76)
    assert looked_at((0, 64, 0.5), direction(90, 0), items, 320) is None  # looking away


def test_a_label_is_short_and_names_the_build_not_its_pass():
    assert label(entry(57, "Gehry horse rework: ribbon-skin body", (0, 0, 0), (9, 9, 9))) == "Gehry horse rework (#57)"
    long = label(entry(70, "make minas tirith from lord of the rings coming up from the ocean", (0, 0, 0), (9, 9, 9)))
    assert long.endswith("... (#70)") and len(long) <= 48
    assert label(entry(3, "x", (0, 0, 0), (9, 9, 9), say="even bigger McLaren: body")) == "Even bigger McLaren (#3)"


def test_go_there_goes_to_the_build_last_named(tmp_path, monkeypatch):
    from bridge import fast, names
    monkeypatch.setattr(names, "SEEN", tmp_path / "looked.json")
    names.remember("steve", entry(75, "a large realistic walk-through heart", (0, 0, 0), (9, 9, 9)), now=100)
    ran = []
    monkeypatch.setattr(fast, "detached", lambda c, args, what: ran.append((args, what)))

    class Ctx:
        player = "steve"
    for prompt in ("go there", "Take me there.", "send me over there", "go to it"):
        action, m = fast.match(prompt)
        monkeypatch.setattr(names.time, "time", lambda: 110)
        action(Ctx(), m)
    assert ran[0] == (["go", "#75", "--player", "steve"], "taking the player to A large realistic walk-through heart (#75)")
    assert len(ran) == 4
    ran.clear()
    monkeypatch.setattr(names.time, "time", lambda: 200)  # named too long ago: the model takes it
    action, m = fast.match("go there")
    action(Ctx(), m)
    assert ran == []


def test_a_name_shows_only_after_a_long_look_and_goes_when_the_look_moves():
    from bridge.names import Dwell
    d = Dwell(15)
    assert d.look("steve", 75, 0) == ""
    assert d.look("steve", 75, 14) == ""  # not yet
    assert d.look("steve", 75, 15) == "show"
    assert d.look("steve", 75, 15.5) == "show"  # kept up while still looking
    assert d.look("steve", 19, 16) == "hide"  # looked away: gone at once
    assert d.look("steve", 19, 30) == ""  # the new build's clock started at 16
    assert d.look("steve", 19, 31) == "show"
    assert d.look("steve", None, 32) == "hide"
    assert d.look("steve", None, 33) == ""
