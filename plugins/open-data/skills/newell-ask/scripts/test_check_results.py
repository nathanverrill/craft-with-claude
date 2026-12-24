"""Made-up races with known faults."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from check_results import check  # noqa: E402


def reply(kind, body, total):
    race = {"season": "1901", "round": "1", kind: body}
    return {"MRData": {"url": f"x/{kind}", "total": str(total), "RaceTable": {"Races": [race]}}}


def result(name, place, laps):
    return {"Driver": {"driverId": name}, "positionText": place, "laps": str(laps)}


def lap(number, *names):
    return {"number": str(number), "Timings": [
        {"driverId": n, "position": str(i + 1), "time": "1:00.000"} for i, n in enumerate(names)]}


RESULTS = reply("Results", [result("ann", "1", 3), result("bob", "2", 3), result("cat", "R", 1)], 3)
LAPS = reply("Laps", [lap(1, "ann", "bob", "cat"), lap(2, "ann", "bob"), lap(3, "bob", "ann")], 7)


def test_a_whole_race_has_no_fault():
    assert check([RESULTS, LAPS]) == ([], [])


def test_a_race_split_over_two_pages_is_joined():
    rows = LAPS["MRData"]["RaceTable"]["Races"][0]["Laps"]
    assert check([RESULTS, reply("Laps", rows[:1], 7), reply("Laps", rows[1:], 7)]) == ([], [])


def test_a_missing_page_is_seen():
    rows = LAPS["MRData"]["RaceTable"]["Races"][0]["Laps"]
    faults, _ = check([RESULTS, reply("Laps", rows[:2], 7)])
    assert "Laps: 5 rows of 7: pages are missing" in faults


def test_a_page_saved_twice_is_seen():
    faults, _ = check([RESULTS, RESULTS])
    assert faults == ["Results: 6 rows, 3 promised: something was saved twice"]


def test_a_lap_after_retiring_is_seen():
    bad = copy.deepcopy(LAPS)
    bad["MRData"]["RaceTable"]["Races"][0]["Laps"][2]["Timings"].append({"driverId": "cat", "time": "1:00.000"})
    bad["MRData"]["total"] = "8"
    faults, _ = check([RESULTS, bad])
    assert faults == ["1901/1: cat lap 3 has no position", "1901/1: cat completed 1 laps but has lap 3"]


def test_a_shared_place_is_a_note_not_a_fault():
    shared = reply("Results", [result("ann", "1", 3), result("bob", "1", 3)], 2)
    assert check([shared]) == ([], ["1901/1: place 1 is shared by ann, bob"])


def test_an_empty_reply_says_so():
    empty = {"MRData": {"url": "x", "total": "0", "RaceTable": {"Races": []}}}
    assert "no rows" in check([empty])[0][0]
