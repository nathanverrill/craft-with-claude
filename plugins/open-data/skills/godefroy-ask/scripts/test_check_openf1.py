"""Run with: python3 -m pytest test_check_openf1.py. Made-up data only."""
import json
import math
from datetime import datetime, timedelta, timezone

import pytest

import check_openf1 as c

T0 = datetime(2025, 5, 25, 13, tzinfo=timezone.utc)


def iso(s):
    return (T0 + timedelta(seconds=s)).isoformat()


def speed(t):  # m/s, with braking
    return 50 + 25 * math.sin(t / 4)


def travelled(t):
    return 50 * t - 100 * (math.cos(t / 4) - 1)


def lap(n, start, secs=80.0, car=1, **kw):
    return {"driver_number": car, "lap_number": n, "date_start": iso(start), "lap_duration": secs,
            "duration_sector_1": 20.0, "duration_sector_2": 30.0, "duration_sector_3": secs - 50.0, **kw}


def test_a_stream_shows_its_rate_gap_zeros_and_repeats():
    ts = [i * 0.25 for i in range(41) if i not in (10, 11, 12)] + [0.0]
    rows = [{"driver_number": 4, "date": iso(t), "x": 0 if t == 5 else 9, "y": 0, "z": 0} for t in ts]
    r = c.stream(rows)[4]
    assert r["longest_gap"] == 1.0 and r["gaps_over"] == 1 and r["repeats"] == 1 and r["no_position"] == 1


def test_missing_laps_wrong_sums_and_start_doubt():
    rows = [lap(1, 0), lap(2, 80.2), lap(4, 240), lap(2, 0, car=7, date_start=None, lap_duration=81.0)]
    r = c.laps(rows)
    assert r["missing"] == {1: [3], 7: [1]} and r["no_start"] == 1
    assert r["sector_sum_wrong"] == [(7, 2)] and r["start_doubt_95"] == pytest.approx(0.2)


@pytest.mark.parametrize("late", [0.0, 0.4, -0.3])
def test_pair_finds_the_unit_and_the_delay(late):
    loc = [{"driver_number": 1, "date": iso(t + late), "x": round(10 * travelled(t)), "y": 0, "z": 0}
           for t in (i * 0.27 for i in range(300))]
    car = [{"driver_number": 1, "date": iso(t), "speed": round(speed(t) * 3.6)} for t in (i * 0.25 for i in range(330))]
    r = c.pair(loc, car)
    assert r["units_a_metre"] == pytest.approx(10, abs=0.05) and r["delay"] == pytest.approx(late, abs=0.051)


def test_two_cars_and_an_error_reply_are_refused(tmp_path):
    with pytest.raises(SystemExit):
        c.pair([{"driver_number": 1}], [{"driver_number": 2}])
    f = tmp_path / "e.json"
    f.write_text(json.dumps({"detail": "No results found."}))
    with pytest.raises(SystemExit):
        c.load(f)
