"""OpenF1 (openf1.org) historical data, fetched once and cached.

Unofficial F1 timing data, CC BY-NC-SA 4.0: personal, non-commercial use, credit openf1.org.
The cache lives in app/out/openf1/ (gitignored); the data never goes in the repo.
Free tier: 3 requests a second, 30 a minute, so calls are spaced 2.1 s apart.

    python3 app/generators/openf1.py fetch-race 2025 "Monte Carlo"
    python3 app/generators/openf1.py frame-laps <session_key> [...]   # 5 fastest cars, positions only
    python3 app/generators/openf1.py pit-passes <session_key> [...]  # 4 cars through the pit lane
    python3 app/generators/openf1.py car-laps <session_key> [...]    # car data for the frame laps
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
CACHE = APP / "out" / "openf1"
BASE = "https://api.openf1.org/v1/"
_last = [0.0]


def get(endpoint: str, _tag: str = "", **params) -> list:
    """One OpenF1 query, from the cache when it has been fetched before (_tag prefixes the cache file,
    so data fetched for another purpose is not read as fastest laps)."""
    q = urllib.parse.urlencode(sorted(params.items()), safe="<>:")
    name = (_tag + "_" if _tag else "") + endpoint + "_" + q.replace("&", "_").replace("=", "-").replace("<", "lt").replace(">", "gt").replace(":", "")
    path = CACHE / (name[:180] + ".json")
    if path.exists():
        return json.loads(path.read_text())
    wait = 2.1 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(BASE + endpoint + "?" + q, headers={"User-Agent": "craft-with-claude-fetch"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.load(r)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(20)
                continue
            if e.code == 404:  # OpenF1 answers "not found" when a query has no rows
                data = []
                break
            raise
    _last[0] = time.time()
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))
    return data


def race_session(year: int, circuit: str) -> dict:
    s = get("sessions", year=year, circuit_short_name=circuit, session_name="Race")
    if not s:
        raise SystemExit(f"no {year} race at {circuit}")
    return s[0]


def fastest_laps(session_key: int) -> dict:
    """driver_number -> its fastest timed lap (dict from the laps endpoint)."""
    best = {}
    for lap in get("laps", session_key=session_key):
        if not lap.get("lap_duration") or lap.get("is_pit_out_lap") or not lap.get("date_start"):
            continue
        d = lap["driver_number"]
        if d not in best or lap["lap_duration"] < best[d]["lap_duration"]:
            best[d] = lap
    return best


def lap_window(lap: dict) -> tuple[str, str]:
    from datetime import datetime, timedelta
    t0 = datetime.fromisoformat(lap["date_start"])
    t1 = t0 + timedelta(seconds=lap["lap_duration"])
    return t0.isoformat(), t1.isoformat()


def fetch_race(year: int, circuit: str) -> dict:
    s = race_session(year, circuit)
    key = s["session_key"]
    get("drivers", session_key=key)
    best = fastest_laps(key)
    for d, lap in sorted(best.items()):
        a, b = lap_window(lap)
        get("location", session_key=key, driver_number=d, **{"date>": a, "date<": b})
        get("car_data", session_key=key, driver_number=d, **{"date>": a, "date<": b})
    return {"session_key": key, "drivers": len(best)}


def fetch_frame_laps(session_key: int, n: int = 5) -> list[int]:
    """Positions only, for the n fastest cars' best laps: enough to fit a circuit's F1 frame."""
    best = sorted(fastest_laps(session_key).items(), key=lambda x: x[1]["lap_duration"])[:n]
    for d, lap in best:
        a, b = lap_window(lap)
        get("location", session_key=session_key, driver_number=d, **{"date>": a, "date<": b})
    return [d for d, _ in best]


def fetch_car_laps(session_key: int, n: int = 5) -> list[int]:
    """Car data (speed, throttle, brake, gear, rpm) for the same n fastest laps fetch_frame_laps took."""
    best = sorted(fastest_laps(session_key).items(), key=lambda x: x[1]["lap_duration"])[:n]
    for d, lap in best:
        a, b = lap_window(lap)
        get("car_data", session_key=session_key, driver_number=d, **{"date>": a, "date<": b})
    return [d for d, _ in best]


PIT_BEFORE_S, PIT_AFTER_S = 50, 45   # around an out-lap's start (crossing the line in the pit lane)


def fetch_pit_passes(session_key: int, n: int = 4) -> int:
    """Positions of n cars through the pit lane: windows around their out-laps' start, one stop each."""
    from datetime import datetime, timedelta
    outs = [l for l in get("laps", session_key=session_key)
            if l.get("is_pit_out_lap") and l.get("date_start") and (l.get("lap_number") or 0) > 1]
    seen, got = set(), 0
    for lap in sorted(outs, key=lambda l: l["date_start"]):
        if lap["driver_number"] in seen:
            continue
        seen.add(lap["driver_number"])
        t = datetime.fromisoformat(lap["date_start"])
        rows = get("location", _tag="pit", session_key=session_key, driver_number=lap["driver_number"],
                   **{"date>": (t - timedelta(seconds=PIT_BEFORE_S)).isoformat(),
                      "date<": (t + timedelta(seconds=PIT_AFTER_S)).isoformat()})
        got += bool(rows)
        if got >= n:
            break
    return got


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "fetch-race":
        r = fetch_race(int(sys.argv[2]), sys.argv[3])
        print(f"cached race session {r['session_key']}: fastest laps of {r['drivers']} drivers in {CACHE}")
    elif len(sys.argv) >= 3 and sys.argv[1] == "frame-laps":
        for k in sys.argv[2:]:
            print(k, fetch_frame_laps(int(k)))
    elif len(sys.argv) >= 3 and sys.argv[1] == "car-laps":
        for k in sys.argv[2:]:
            print(k, fetch_car_laps(int(k)))
    elif len(sys.argv) >= 3 and sys.argv[1] == "pit-passes":
        for k in sys.argv[2:]:
            print(k, fetch_pit_passes(int(k)), "pit passes")
    else:
        print(__doc__)
