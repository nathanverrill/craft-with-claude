"""The F1 circuits on the in-game sidebar: done, being built (with a percentage), and how many wait.

Run from app/: `python3 generators/f1_sidebar.py` once, or `--every 300` to keep it current.
The sidebar has one slot and 15 lines, so the circuits not started are one line with
their count. Scores only order the lines; what shows on the right is set per line
(Java 1.20.3+; Bedrock players see the plain numbers).

A circuit is done when its slug is in DONE below (it was finished and checked, beacons
cleared); one with ground, track or buildings tiles listed is being built; the rest wait.
Its percentage is the share of ground and building tiles in (a rough measure).
"""

import json
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
OBJ = "f1done"
DONE = ["spa", "suzuka", "monaco", "rwanda", "red_bull_ring", "hungaroring", "portimao", "marina_bay", "silverstone", "istanbul_park", "bahrain", "baku", "madring", "jeddah", "lusail", "shanghai", "yas_marina", "monza", "albert_park", "montreal", "interlagos", "las_vegas", "cota", "mexico_city", "miami"]
NAMES = {
    "spa": "Spa", "suzuka": "Suzuka", "monaco": "Monaco", "rwanda": "Rwanda", "silverstone": "Silverstone",
    "monza": "Monza", "red_bull_ring": "Red Bull Ring", "hungaroring": "Hungaroring", "portimao": "Portimão",
    "istanbul_park": "Istanbul Park", "baku": "Baku", "madring": "Madring", "bahrain": "Bahrain",
    "jeddah": "Jeddah", "lusail": "Lusail", "yas_marina": "Yas Marina", "shanghai": "Shanghai",
    "marina_bay": "Marina Bay", "albert_park": "Albert Park", "montreal": "Montréal", "cota": "COTA",
    "mexico_city": "Mexico City", "interlagos": "Interlagos", "las_vegas": "Las Vegas", "miami": "Miami",
}


def done_count(slug: str, part: str) -> int:
    try:
        return len(json.loads((APP / "builds" / slug / f"{part}_done.json").read_text()))
    except (OSError, ValueError):
        return 0


def tiles(slug: str) -> int:
    x1, z1, x2, z2 = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
    return ((x2 - x1) // 128 + 1) * ((z2 - z1) // 128 + 1)


def lines() -> list[tuple[str, str, int, str]]:
    """(entry, shown text, order score, number shown) from top to bottom."""
    building, waiting = [], []
    for slug in NAMES:
        if slug in DONE:
            continue
        if any(done_count(slug, p) for p in ("ground", "track", "buildings")):
            t = tiles(slug)
            pct = min(99, round(100 * (done_count(slug, "ground") + done_count(slug, "buildings")) / (2 * t)))
            building.append((slug, pct))
        else:
            waiting.append(slug)
    out = [("h_done", '{"text":"Done","color":"green","bold":true}', 1000, "")]
    out += [(s, json.dumps({"text": " " + NAMES[s], "color": "white"}), 900 - i, "✔") for i, s in enumerate(DONE)]
    out.append(("h_build", '{"text":"Building","color":"yellow","bold":true}', 800, ""))
    for i, (s, pct) in enumerate(sorted(building, key=lambda b: -b[1])):
        out.append((s, json.dumps({"text": " " + NAMES[s], "color": "white"}), 700 - i, f"{pct}%"))
    out.append(("h_wait", json.dumps({"text": f"Not started: {len(waiting)}", "color": "gray"}), 1, ""))
    return out


def bridge(command: str) -> str:
    return subprocess.run([sys.executable, "-m", "bridge", "cmd", command], cwd=APP,
                          capture_output=True, text=True).stdout


def show() -> None:
    bridge(f"scoreboard objectives remove {OBJ}")  # start clean: entries that moved section go
    bridge(f'scoreboard objectives add {OBJ} dummy {{"text":"F1 circuits","color":"gold","bold":true}}')
    for entry, text, score, number in lines():
        bridge(f"scoreboard players set {entry} {OBJ} {score}")
        bridge(f"scoreboard players display name {entry} {OBJ} {text}")
        fmt = f'fixed {json.dumps({"text": number, "color": "aqua"})}' if number else "blank"
        bridge(f"scoreboard players display numberformat {entry} {OBJ} {fmt}")
    bridge(f"scoreboard objectives setdisplay sidebar {OBJ}")


if __name__ == "__main__":
    every = int(sys.argv[sys.argv.index("--every") + 1]) if "--every" in sys.argv else 0
    while True:
        show()
        if not every:
            break
        time.sleep(every)
