"""Fetch the independent circuit sources the track tools compare and fuse (only with the person's go).

    PYTHONPATH=app python3 app/generators/fetch_sources.py [tumftm] [bacinger] [multiviewer]

Everything goes to gitignored app/out/sources/, each source in its own folder:

  tumftm/       TUMFTM racetrack-database (github.com/TUMFTM/racetrack-database, LGPL-3.0): centre
                lines with track widths from satellite images, and minimum-curvature racing lines
                (racelines/), in local metres, for 14 of the circuits
  bacinger/     bacinger/f1-circuits (github.com/bacinger/f1-circuits, MIT): circuit outlines as
                GeoJSON, coarse, for almost every circuit
  multiviewer/  MultiViewer's circuit data (api.multiviewer.app, unofficial): F1's own track outline
                in F1 position units, corners with numbers, marshal sectors and lights; <slug>.json

The archives are only unpacked and read as data (CSV and JSON), never run.
"""
from __future__ import annotations

import io
import json
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP), str(APP / "generators")]

SRC = APP / "out" / "sources"
CIRCUITS = APP / "generators" / "circuits"
AGENT = {"User-Agent": "craft-with-claude-fetch"}
REPOS = {
    "tumftm": "https://codeload.github.com/TUMFTM/racetrack-database/zip/refs/heads/master",
    "bacinger": "https://codeload.github.com/bacinger/f1-circuits/zip/refs/heads/master",
}
MULTIVIEWER = "https://api.multiviewer.app/api/v1/circuits/{key}/{year}"


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as r:
        return r.read()


def repo(name: str) -> None:
    out = SRC / name
    if any(out.glob("*/")):
        print(f"{name}: already there")
        return
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(fetch(REPOS[name]))) as z:
        keep = [m for m in z.namelist() if m.endswith((".csv", ".geojson", ".json", ".md", "LICENSE"))
                and ".." not in m and not m.startswith("/")]
        z.extractall(out, members=keep)
    print(f"{name}: {len(keep)} files")


def multiviewer() -> None:
    import openf1
    out = SRC / "multiviewer"
    out.mkdir(parents=True, exist_ok=True)
    for d in sorted(CIRCUITS.iterdir()):
        fr = d / "frame.json"
        if not fr.exists() or (out / f"{d.name}.json").exists():
            continue
        sessions = json.loads(fr.read_text()).get("f1_frame", {}).get("fitted_from_sessions") or []
        got = None
        for key in sorted(sessions, reverse=True):
            s = openf1.get("sessions", session_key=key)
            if s:
                got = s[0]
                break
        if not got:
            print(f"multiviewer: {d.name}: no OpenF1 session to name the circuit")
            continue
        try:
            data = fetch(MULTIVIEWER.format(key=got["circuit_key"], year=got["year"]))
        except Exception as e:  # noqa: BLE001
            print(f"multiviewer: {d.name}: {e}")
            continue
        (out / f"{d.name}.json").write_bytes(data)
        print(f"multiviewer: {d.name} (circuit {got['circuit_key']}, {got['year']})")
        time.sleep(1.5)


if __name__ == "__main__":
    wanted = sys.argv[1:] or ["tumftm", "bacinger", "multiviewer"]
    for w in wanted:
        multiviewer() if w == "multiviewer" else repo(w)
