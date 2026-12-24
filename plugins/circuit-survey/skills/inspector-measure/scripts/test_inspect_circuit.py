"""Run with: python3 -m pytest test_inspect_circuit.py"""
import json
import math
from pathlib import Path

import pytest

import inspect_circuit as ic

DATA = Path(__file__).resolve().parents[4] / "circuits" / "data"


def facts(*rows):
    return {"slug": "test", "facts": [{"id": f"{t}-{n}", "topic": t, "fact": f, "sure": s}
                                      for n, (t, f, s) in enumerate(rows, 1)]}


def items(topic, text, sure="firm", scale=1.0):
    return {i["quantity"]: i for i in ic.checklist(facts((topic, text, sure)), scale)["items"]}


def ring(radius=800.0, width=12.0, clockwise=True, stretch=1.0, n=2000):
    """A round lap in game coordinates (z grows to the south), 10 m of height from side to side."""
    way = 1 if clockwise else -1
    turn = [2 * math.pi * k / n for k in range(n)]
    return {"columns": ["x", "y", "z", "half_width"],
            "stations": [[radius * stretch * math.sin(way * a), 70 + 5 * math.sin(a), -radius * stretch * math.cos(a),
                          width / 2] for a in turn]}


LAP = 2 * math.pi * 800
FACTS = facts(("identity", f"The lap is {LAP / 1000:.3f} km, driven clockwise, with 14 corners.", "firm"),
              ("surface", "The track is 12 m wide.", "firm"),
              ("elevation", "The highest and lowest points are 10 m apart.", "single"))


def inspect(model, u=2.0):
    check = ic.checklist(FACTS)
    got = ic.track(ic.stations(model, 1.0))
    value = {"lap length": got["length_flat_m"], "direction": got["direction"], "track width": got["width_m"]["median"],
             "height range": got["height_range_m"]}
    rows = ic.report(check, [{"item": i["item"], "value": value[i["quantity"]], "u": 0.4 if i["unit"] == "m" and
                              i["quantity"] != "lap length" else u} for i in check["items"] if i["quantity"] in value])
    return {r["quantity"]: r["verdict"] for r in rows}


def test_reads_plain_figures():
    got = items("identity", "The road circuit is 5,793 m, driven clockwise, with 11 corners: 7 to the right and 4 to the left.")
    assert got["lap length"]["lo"] == 5793 and got["corner count"]["lo"] == 11 and got["direction"]["lo"] == "clockwise"
    assert (got["right corners"]["lo"], got["left corners"]["lo"]) == (7, 4)
    got = items("surface", "Track width varies between 12 and 15 m.")["track width"]
    assert (got["lo"], got["hi"], got["kind"], got["status"]) == (12, 15, "range", "use")


def test_split_counts_are_not_the_total():
    assert "corner count" not in items("layout", "There are 11 left and 9 right corners.")


def test_the_past_plans_and_other_layouts_wait_for_a_reader():
    for text in ("Before that it was 5.554 km a lap.", "The proposed lap is 6 km.", "Motorcycles use a 4.592 km lap."):
        assert all(i["status"] == "confirm" for i in ic.checklist(facts(("layout", text, "firm")))["items"])


def test_facts_with_figures_never_vanish():
    got = ic.checklist(facts(("history", "It cost 150 million dollars.", "firm")))
    assert not got["items"] and got["left_out"][0]["fact"] == "history-1"


def test_a_small_kerb_cannot_be_checked_at_one_metre_but_can_at_a_quarter():
    assert items("kerbs", "The apex kerb is 1.6 m wide.")["kerb size"]["too_small"]
    assert not items("kerbs", "The apex kerb is 1.6 m wide.", scale=0.25)["kerb size"]["too_small"]


def test_a_right_model_passes():
    assert inspect(ring()) == {"lap length": "pass", "direction": "pass", "track width": "pass", "height range": "pass",
                               "corner count": "not checked"}


def test_planted_faults_are_found():
    assert inspect(ring(stretch=1.01))["lap length"] == "fail"
    assert inspect(ring(clockwise=False))["direction"] == "fail"
    assert inspect(ring(width=9))["track width"] == "fail"
    assert inspect(ring(stretch=1.01))["direction"] == "pass"


def judge(sure="firm", value=20.0, **m):
    check = ic.checklist(facts(("surface", "The track is 12 m wide.", sure)))
    return ic.report(check, [{"item": check["items"][0]["item"], "value": value, **m}])[0]["verdict"]


def test_verdicts():
    assert judge() == "fail"
    assert judge("inferred") == judge("disputed") == "differs, fact not firm"
    assert judge(value=13.4, u=0.5) == "unclear"      # inside the limit of 1.5, but not clear of it
    assert judge(value=12.0, u=5) == "unclear"        # too coarse a measurement cannot pass
    assert judge(value=12.0, u=0.3, same_source=True) == "agrees, same source"
    assert judge(value=[8, 12], u=0.3) == "fail"      # one narrow place


def test_least_and_most():
    i = items("buildings", "The pit building is more than 340 m long.")["building length"]
    assert i["kind"] == "at_least" and ic.outside(900, i) == 0 and ic.outside(300, i) == 40


def test_refuses_what_it_cannot_judge():
    check = ic.checklist(FACTS)
    one = {"item": check["items"][0]["item"], "value": 1}
    for bad in ([{"item": "test/none-1/1", "value": 1}], [one, one],
                [{"item": check["items"][2]["item"], "value": float("nan")}]):
        with pytest.raises(ValueError):
            ic.report(check, bad)


def test_sample_is_even_and_repeats():
    s = ic.sample(5000, 20, 3)
    assert s == ic.sample(5000, 20, 3) and len(s) == 20 and 0 <= s[0] < 250 and s[-1] < 5000
    assert all(b - a == pytest.approx(250, abs=0.2) for a, b in zip(s, s[1:]))


def test_agreement():
    pairs = [("gravel", "gravel")] * 20 + [("gravel", "asphalt")] * 5 + [("asphalt", "gravel")] * 10 + [("asphalt", "asphalt")] * 15
    got = ic.agree(pairs)
    assert got["agreement"] == 0.7 and got["kappa"] == 0.4   # worked by hand: chance is 0.5
    assert got["of_what_was_built_right"]["gravel"] == 0.8 and got["of_what_is_there_built"]["gravel"] == 0.667


@pytest.mark.skipif(not DATA.exists(), reason="the circuit data is not beside this plugin")
def test_every_circuit_file_can_be_read():
    for p in DATA.glob("*.json"):
        got = ic.checklist(json.loads(p.read_text()))
        assert got["items"] or got["left_out"], p.name


def test_no_fact_is_dropped_and_a_rejoin_distance_is_not_a_length():
    data = {"slug": "x", "facts": [
        {"id": "kerbs-1", "topic": "kerbs", "sure": "single", "fact": "The kerbs are striped red and yellow."},
        {"id": "start-pits-1", "topic": "start-pits", "sure": "firm", "fact": "The pit lane rejoins after Turn 1, about 190 m down the hill."}]}
    got = ic.checklist(data)
    assert [(x["fact"], x["why"]) for x in got["left_out"]] == [("kerbs-1", "by eye")]
    assert all(i["status"] == "confirm" for i in got["items"])
