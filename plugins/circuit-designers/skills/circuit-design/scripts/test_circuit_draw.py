"""Run with: python3 -m pytest test_circuit_draw.py"""
import math

import pytest

import circuit_draw as cd

LAP = """start 0 0 0
width 15
S 600
width 12
L 60 90 T1
S 300 *
L 60 90
S 500 *
L 60 90
S 200
L 60 90
z 0 10
z 900 30
keep 300 160 50
"""


def test_lap_closes_and_follows_its_items():
    lap, rows, names, total = cd.draw(LAP)
    assert math.dist(rows[0][:2], rows[-1][:2]) < 6
    assert [round(i[1]) for i in lap["items"] if i[0] == "S"] == [600, 200, 600, 200]
    assert total == pytest.approx(1600 + 2 * math.pi * 60, abs=0.1)
    assert names[0][0] == "T1"


def test_width_is_eased_and_height_reaches_its_points():
    _, rows, _, _ = cd.draw(LAP)
    assert rows[0][3] == 15 and min(r[3] for r in rows) == 12
    assert max(abs(a[3] - b[3]) for a, b in zip(rows, rows[1:])) <= 5.3 / 20
    assert rows[0][2] == pytest.approx(10) and max(r[2] for r in rows) == pytest.approx(30, abs=0.1)


def test_says_why_a_lap_cannot_close():
    with pytest.raises(ValueError, match="360"):
        cd.draw("S 100\nL 50 90\n")
    with pytest.raises(ValueError, match="misses the start"):
        cd.draw(LAP.replace(" *", ""))
    with pytest.raises(ValueError, match="line 2"):
        cd.draw("S 100\nleft 50 90\n")


def test_writes_files_and_reports_the_keep_out(tmp_path, capsys):
    f = tmp_path / "lap.txt"
    f.write_text(LAP)
    assert cd.main([str(f), str(tmp_path / "o.csv"), "--svg", str(tmp_path / "o.svg")]) == 0
    assert "110 m outside" in capsys.readouterr().out
    assert (tmp_path / "o.csv").read_text().startswith("x,y,z,width\n")
    assert "T1</text>" in (tmp_path / "o.svg").read_text()
