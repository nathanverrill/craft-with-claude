"""Fetch one OpenF1 session into data/raw/openf1/<session>/race.json.gz, in the same shape as the
Monaco 2025 package: session, drivers, locations per driver as [ms from session start, x, y, z],
and the shared timing records. One request per driver for positions; a file already there is kept.

    python3 mvp/acquire/openf1.py <session_key>

OpenF1 (openf1.org), CC BY-NC-SA 4.0: non-commercial, credit openf1.org.
"""
import gzip, json, sys, time, urllib.request
from datetime import datetime
from pathlib import Path

BASE = "https://api.openf1.org/v1/"
EVENTS = ("laps", "pit", "stints", "race_control", "position", "intervals", "weather", "session_result")


def get(endpoint, **params):
    time.sleep(2.1)                       # free tier: 30 requests a minute
    q = "&".join(f"{k}={v}" for k, v in params.items())
    try:
        with urllib.request.urlopen(f"{BASE}{endpoint}?{q}", timeout=300) as r:
            return json.loads(r.read())
    except Exception as e:
        print(f"{endpoint} {q}: {e}")
        return []


def main():
    key = int(sys.argv[1])
    out = Path(__file__).resolve().parents[1] / "data" / "raw" / "openf1" / str(key) / "race.json.gz"
    if out.exists():
        return print(f"already have {out}")
    session = get("sessions", session_key=key)[0]
    t0 = datetime.fromisoformat(session["date_start"]).timestamp()
    drivers = get("drivers", session_key=key)
    locations = {}
    for d in drivers:
        n = d["driver_number"]
        rows = get("location", session_key=key, driver_number=n)
        locations[str(n)] = [[round((datetime.fromisoformat(r["date"]).timestamp() - t0) * 1000), r["x"], r["y"], r["z"]]
                             for r in rows]
        print(n, len(rows), flush=True)
    events = {e: get(e, session_key=key) for e in EVENTS}
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt") as fh:
        json.dump({"session": session, "time_origin": session["date_start"], "drivers": drivers,
                   "locations": locations, "events": events,
                   "sources": f"{BASE} session_key={key}, fetched {datetime.now():%Y-%m-%d}"}, fh)
    print(f"session {key}: {len(drivers)} drivers, {sum(map(len, locations.values()))} positions -> {out}")


main()
