"""Print every F1 circuit's progress as a table (tiles done per pass) and which builder loops run.

Run from app/: `python3 generators/f1_progress.py`. Reads only the done lists and frames.
"""
import json
import subprocess
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
ORDER = ["spa", "suzuka", "monaco", "marina_bay", "las_vegas", "rwanda", "silverstone", "monza",
         "red_bull_ring", "hungaroring", "portimao", "istanbul_park", "baku", "madring", "bahrain",
         "jeddah", "lusail", "yas_marina", "shanghai", "albert_park", "montreal", "cota", "mexico_city",
         "interlagos", "miami"]
FINISHED = {"spa", "suzuka", "monaco", "rwanda", "red_bull_ring", "hungaroring", "portimao", "marina_bay", "silverstone", "istanbul_park", "bahrain", "baku", "madring", "jeddah", "lusail", "shanghai", "yas_marina", "monza", "albert_park", "montreal", "interlagos", "las_vegas", "cota", "mexico_city", "miami"}


def count(slug, part):
    try:
        return len(json.loads((APP / "builds" / slug / f"{part}_done.json").read_text()))
    except (OSError, ValueError):
        return 0


def tiles(slug):
    x1, z1, x2, z2 = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
    return ((x2 - x1) // 128 + 1) * ((z2 - z1) // 128 + 1)


def running():
    out = subprocess.run(["pgrep", "-fl", "builds/|builds\\."], capture_output=True, text=True).stdout
    found = {}
    for slug in ORDER:
        parts = [p for p in ("ground", "track", "buildings") if f"{slug}/{p}" in out or f"{slug}.{p}" in out]
        if f"{slug}/ground/finish.sh" in out:
            parts.append("ground")
        found[slug] = sorted(set(parts))
    return found


def main():
    run = running()
    print(f"{'circuit':14} {'ground':>9} {'track':>6} {'bldgs':>9}  state")
    for slug in ORDER:
        t = tiles(slug)
        g, tr, b = count(slug, "ground"), count(slug, "track"), count(slug, "buildings")
        if slug in FINISHED:
            state = "done"
        elif run[slug]:
            state = "building: " + ", ".join(run[slug])
        elif g or tr or b:
            state = "started, no loop running"
        else:
            state = "not started"
        print(f"{slug:14} {g:4}/{t:<4} {tr:6} {b:4}/{t:<4}  {state}")


if __name__ == "__main__":
    main()
