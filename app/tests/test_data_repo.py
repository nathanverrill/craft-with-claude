"""The private data repo keeps only what its terms allow, and says how to get the rest."""
import csv
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generators"))

import data_repo  # noqa: E402


def _out(tmp_path: Path) -> Path:
    out = tmp_path / "out"
    (out / "geo" / "tiles" / "esri" / "18" / "1").mkdir(parents=True)
    (out / "geo" / "tiles" / "usgs" / "16" / "1").mkdir(parents=True)
    (out / "geo" / "tiles" / "esri" / "18" / "1" / "2.jpg").write_bytes(b"photo")
    (out / "geo" / "tiles" / "usgs" / "16" / "1" / "2.jpg").write_bytes(b"photo")
    (out / "geo" / "spa.osm.json").write_text(json.dumps({"bbox": [50.4, 5.9, 50.5, 6.0], "features": []}))
    (out / "geo" / "spa.esri.z18.json").write_text("{}")
    (out / "geo" / "0123456789abcdef01234567").write_text("{}")
    (out / "sources" / "multiviewer").mkdir(parents=True)
    (out / "sources" / "multiviewer" / "spa.json").write_text("{}")
    (out / "openf1").mkdir()
    (out / "openf1" / "laps_session_key-1.json").write_text("[]")
    (out / "builds_not_data.json").write_text("{}")
    return out


def test_terms_decide_what_is_kept(tmp_path):
    rows = {r["path"]: r for r in data_repo.scan(_out(tmp_path))}
    kept = {p for p, r in rows.items() if r["kept"] == "yes"}
    assert "circuits/spa/osm.json" in kept
    assert "circuits/spa/multiviewer.json" in kept
    assert "openf1/laps_session_key-1.json" in kept
    assert "tiles/usgs/16/1/2.jpg" in kept  # public domain
    assert "circuits/spa/pictures/spa.esri.z18.json" in kept  # the index, not the pictures
    # Esri pictures and the raw HTTP cache are never copied.
    assert rows["app/out/geo/tiles/esri/18/1/2.jpg"]["kept"] == "no"
    assert rows["app/out/geo/0123456789abcdef01234567"]["kept"] == "no"
    assert not any("builds_not_data" in p for p in rows)


def test_everything_not_kept_says_how_and_why(tmp_path):
    for r in data_repo.scan(_out(tmp_path)):
        assert r["how"] and r["licence"] and len(r["sha256"]) == 64
        if r["kept"] == "no":
            assert r["why"], r["path"]
    for key, src in data_repo.SOURCES.items():
        assert src["licence"] and src["how"], key
        assert src["keep"] or src.get("why"), key


def test_osm_command_is_exact(tmp_path):
    row = next(r for r in data_repo.scan(_out(tmp_path)) if r["source"] == "osm")
    assert "--bbox 50.400000 5.900000 50.500000 6.000000 --name spa --online" in row["how"]


def test_sync_copies_and_catalogues(tmp_path):
    out, repo = _out(tmp_path), tmp_path / "data"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    data_repo.sync(repo, out)
    assert (repo / "circuits/spa/osm.json").exists()
    assert not (repo / "tiles/esri").exists()
    with (repo / "catalogue.csv").open() as f:
        assert len(list(csv.DictReader(f))) == 7
    db = sqlite3.connect(repo / "catalogue.sqlite")
    assert db.execute("SELECT count(*) FROM files WHERE kept='no'").fetchone()[0] == 2
    assert "esri" in (repo / "LOOKUP.md").read_text()


def test_fia_event_notes_go_to_their_circuit():
    """The FIA's circuit and pit lane maps are kept privately under the circuit they belong to."""
    from generators.data_repo import classify
    row = classify("sources/fia/monaco/2026_circuit_pit_lane_maps.pdf")
    assert row["source"] == "fia" and row["circuit"] == "monaco"
    assert row["dest"] == "circuits/monaco/fia/2026_circuit_pit_lane_maps.pdf"
