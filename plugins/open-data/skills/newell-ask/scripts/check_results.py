#!/usr/bin/env python3
"""Check saved replies in the Ergast form (Jolpica-F1) before using them. No network.

    check_results.py results*.json laps*.json

Tells missing pages, double rows, laps that contradict the results and shared
finishing positions. Exit code 1 if there is a fault.
"""
import json
import sys
from collections import Counter, defaultdict

ROWS = ("Results", "SprintResults", "QualifyingResults", "PitStops")


def read(replies):
    """Rows by kind, and what each query promised: kind -> set of totals."""
    rows, totals = defaultdict(list), defaultdict(set)
    for reply in replies:
        data = reply["MRData"]
        for race in data.get("RaceTable", {}).get("Races", []):
            key = (int(race["season"]), int(race["round"]))
            for kind in ROWS:
                for row in race.get(kind, []):
                    rows[kind].append((key, row))
                if race.get(kind):
                    totals[kind].add((data["url"], int(data["total"])))
            for lap in race.get("Laps", []):
                for row in lap["Timings"]:
                    rows["Laps"].append((key, {**row, "lap": int(lap["number"])}))
                totals["Laps"].add((data["url"], int(data["total"])))
    return rows, totals


def check(replies):
    """(faults, notes) as two lists of sentences."""
    rows, totals = read(replies)
    faults, notes = [], []
    if not rows:
        return ["no rows at all: not held, not yet in, or the wrong question"], notes
    for kind, promised in totals.items():
        want, have = sum(n for _, n in promised), len(rows[kind])
        if have < want:
            faults.append(f"{kind}: {have} rows of {want}: pages are missing")
        if have > want:
            faults.append(f"{kind}: {have} rows, {want} promised: something was saved twice")

    done, places = {}, defaultdict(list)
    for key, r in rows["Results"]:
        who = (key, r["Driver"]["driverId"])
        done[who] = max(done.get(who, 0), int(r["laps"]))
        if r["positionText"].isdigit():
            places[key, r["positionText"]].append(who[1])
    for (key, place), names in sorted(places.items()):
        if len(names) > 1:
            notes.append(f"{key[0]}/{key[1]}: place {place} is shared by {', '.join(names)}")

    driven, spots = defaultdict(list), Counter()
    for key, r in rows["Laps"]:
        driven[key, r["driverId"]].append(r["lap"])
        if r.get("position"):
            spots[key, r["lap"], r["position"]] += 1
        else:
            faults.append(f"{key[0]}/{key[1]}: {r['driverId']} lap {r['lap']} has no position")
    for (key, lap, place), n in sorted(spots.items()):
        if n > 1:
            faults.append(f"{key[0]}/{key[1]}: lap {lap} has {n} cars in place {place}")
    for (key, name), laps in sorted(driven.items()):
        tag = f"{key[0]}/{key[1]}: {name}"
        if len(set(laps)) < len(laps):
            faults.append(f"{tag} has a lap twice")
        if (key, name) not in done:
            continue
        last = done[key, name]
        late = sorted(n for n in set(laps) if n > last)
        gaps = sorted(set(range(1, last + 1)) - set(laps))
        if late:
            faults.append(f"{tag} completed {last} laps but has lap {late[0]}"
                          + (f" and {len(late) - 1} more" if len(late) > 1 else ""))
        if gaps:
            faults.append(f"{tag}: {len(gaps)} of {last} laps missing, first lap {gaps[0]}")
    return faults, notes


def main(paths):
    if not paths:
        print(__doc__)
        return 2
    replies = []
    for path in paths:
        with open(path, encoding="utf-8") as file:
            replies.append(json.load(file))
    faults, notes = check(replies)
    for line in faults:
        print("FAULT", line)
    for line in notes:
        print("note ", line)
    print(f"{len(paths)} files, {len(faults)} faults, {len(notes)} notes")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
