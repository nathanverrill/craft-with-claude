"""Run with: python3 -m pytest test_check_saved.py. Made-up data with known answers."""
import csv
import math

import numpy as np
import pytest

import check_saved as c

LENGTH = 4000.0  # a round track
R = LENGTH / math.tau


def race(times, delay=0.0, noise=0.0):
    """Laps that take `times`, each with a fast and a slow half; positions stamped `delay` late."""
    rng = np.random.default_rng(1)
    ends = 100 + np.cumsum([0, *times])
    laps = [{"DriverNumber": "7", "LapNumber": i + 1, "LapStartTime": ends[i], "Time": ends[i + 1],
             "LapTime": d, "Sector1Time": d - 50, "Sector2Time": 20, "Sector3Time": 30, "TrackStatus": "1"}
            for i, d in enumerate(times)]

    def at(t):  # share of the lap done, speed in m/s
        i = int(np.clip(np.searchsorted(ends, t, "right") - 1, 0, len(times) - 1))
        d = times[i]
        u = (t - ends[i]) / d
        return u + 0.05 * math.sin(math.tau * u), LENGTH / d * (1 + 0.05 * math.tau * math.cos(math.tau * u))

    pos, car = [], []
    for t in np.arange(95, ends[-1] + 5, 0.22):
        a = math.tau * at(t)[0]
        pos.append({"SessionTime": t + delay, "X": 10 * (R * math.cos(a) + rng.normal(0, noise)),
                    "Y": 10 * (R * math.sin(a) + rng.normal(0, noise)), "Source": "pos"})
    for t in np.arange(95.1, ends[-1] + 5, 0.24):
        car.append({"SessionTime": t, "Speed": at(t)[1] * 3.6, "Source": "car"})
    return laps, pos, car


VARIED = [80, 95, 82, 110, 78, 90]


def test_times_in_every_form():
    assert c.seconds("0 days 00:01:20.123000") == pytest.approx(80.123)
    assert c.seconds("1:20.5") == 80.5 and c.seconds("01:00:00") == 3600
    assert c.seconds("81.2") == 81.2
    assert c.seconds("NaT") is None and c.seconds(float("nan")) is None
    with pytest.raises(ValueError):
        c.seconds("2024-05-26 13:03:00")


def test_each_lap_fault_is_named():
    laps, _, _ = race([80] * 9)
    laps[1]["PitInTime"] = 200
    laps[2]["PitOutTime"] = 210
    laps[3]["TrackStatus"] = "4"
    laps[5]["Sector2Time"] = "NaT"
    laps[6]["Sector2Time"] = 20.01
    laps[8]["Time"] += 0.5
    f = c.lap_faults(laps)
    assert [f["7", n] for n in range(1, 10)] == [
        [], ["in lap"], ["out lap"], ["not green or yellow"], ["after safety car"],
        ["a time is missing"], ["sectors do not add up"], [], ["does not join the lap before"]]


def test_a_joined_status_after_a_safety_car_is_let_through_as_published():
    laps, _, _ = race([80, 80])
    laps[0]["TrackStatus"] = "14"
    assert c.lap_faults(laps)["7", 2] == []


def test_line_is_one_place_and_a_late_clock_shows():
    laps, pos, _ = race(VARIED)
    starts = [a for _, a, _ in c.good_laps(laps, "7")]
    data = c.stream(pos, "pos", ["X", "Y"])
    _, res = c.line_spread(data, starts)
    assert min(res, key=lambda r: abs(r[0]))[1] < 0.5
    late = data.copy()
    late[:, 0] += 0.5
    _, res = c.line_spread(late, starts)
    assert min(res, key=lambda r: r[1])[0] == pytest.approx(0.5, abs=0.06)


def test_equal_laps_cannot_fix_a_clock():
    laps, pos, _ = race([80] * 6, delay=0.5)
    _, res = c.line_spread(c.stream(pos, "pos", ["X", "Y"]), [a for _, a, _ in c.good_laps(laps, "7")])
    assert max(s for _, s in res) < 0.5  # wrong by half a second, and no offset looks bad


def test_speed_adds_up_to_the_lap_and_a_hole_is_refused():
    laps, _, car = race(VARIED)
    data = c.stream(car, "car", ["Speed"])
    for _, a, b in c.good_laps(laps, "7"):
        assert c.lap_metres(data, a, b) == pytest.approx(LENGTH, abs=6)
    holed = data[(data[:, 0] < 130) | (data[:, 0] > 133)]
    assert c.lap_metres(holed, 100, 180) is None


def test_made_up_rows_and_no_position_are_left_out():
    rows = [{"SessionTime": 1, "X": 5, "Y": 5, "Source": "pos"}, {"SessionTime": 2, "X": 6, "Y": 5, "Source": "car"},
            {"SessionTime": 3, "X": 7, "Y": 5, "Source": "interpolation"}, {"SessionTime": 4, "X": 0, "Y": 0, "Source": "pos"}]
    assert len(c.stream(rows, "pos", ["X", "Y"])) == 1


def test_command_line(tmp_path, capsys):
    names = []
    for name, rows in zip(("laps", "pos", "car"), race(VARIED, noise=1.0)):
        names.append(str(tmp_path / f"{name}.csv"))
        with open(names[-1], "w", newline="") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
    c.main(["laps", names[0]])
    c.main(["line", names[0], names[1]])
    c.main(["distance", names[0], names[2], "--length", "4000"])
    out = capsys.readouterr().out
    print(out)
    assert "6 of 6 laps pass" in out and "against 4000 m" in out and "too wide" in out
