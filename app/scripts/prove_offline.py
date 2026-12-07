"""Prove the phone page works with no internet. Run it through prove_offline.sh,
which starts it inside app/scripts/offline.sb: a macOS sandbox that refuses every
network connection except to this computer.

1. Control: reaching the internet from inside the sandbox must fail.
2. The game answers over RCON on this computer.
3. `bridge web` (the phone page) and whisper.cpp start inside the sandbox.
4. A typed "sheep" through the page: 12 more sheep in the world.
5. A spoken request for night (made with macOS's own voice, in Spanish by default
   or the language given with --language=es|el|he) through the page's microphone
   route: whisper hears it, and the game turns to night.
6. Every network connection the page and whisper hold goes to this computer
   or the home network, never further.

Writes app/logs/offline-proof-<date>.md and .json. With --keep, the page keeps
running in the sandbox afterwards, for a test from the phone. Nothing secret is
printed: the pairing code is read from app/.env by this script only.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import datetime
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
os.chdir(APP)

from bridge.common import connect, load_env  # noqa: E402
from bridge.where import online_players  # noqa: E402

load_env()
TOKEN = os.environ.get("WEB_TOKEN", "")
BASE = "https://127.0.0.1:8765"
UNVERIFIED = ssl._create_unverified_context()  # the page's own certificate, on this computer
checks: list[dict] = []
LANGUAGE = "es"


def check(name: str, ok: bool, detail: str = "", seconds: float | None = None) -> bool:
    checks.append({"check": name, "ok": bool(ok), "detail": detail, "seconds": seconds})
    print(("PASS " if ok else "FAIL ") + name + (f": {detail}" if detail else ""))
    return ok


def internet_blocked() -> tuple[bool, str]:
    tries = []
    for host, port in (("1.1.1.1", 443), ("8.8.8.8", 53), ("17.253.144.10", 80)):
        try:
            socket.create_connection((host, port), timeout=3).close()
            tries.append(f"{host}:{port} reached")
        except OSError as e:
            tries.append(f"{host}:{port} refused ({e.__class__.__name__})")
    try:
        urllib.request.urlopen("https://www.apple.com", timeout=3)
        tries.append("https://www.apple.com reached")
    except Exception as e:  # DNS or connect refused: both mean no internet
        tries.append(f"https://www.apple.com refused ({e.__class__.__name__})")
    return all("refused" in t for t in tries), "; ".join(tries)


def rcon(cmd: str) -> str:
    with connect() as r:
        return r.command(cmd)


def count(selector: str) -> int:
    reply = rcon(f"execute if entity {selector}")
    return int(reply.rsplit(":", 1)[1]) if "Count" in reply else 0


def daytime() -> int:
    """Ticks into the current day (0 sunrise, 6000 noon, 13000 night). In 26.3 the day
    is a timeline: "Timeline minecraft:day is at 13000 tick(s)"."""
    found = re.search(r"is at (\d+) tick", rcon("time query day"))
    return int(found[1]) % 24000 if found else -1


def player() -> str:
    with connect() as r:
        online = online_players(r)
    for name in os.environ.get("MC_PLAYER", "").split(","):
        if name.strip() in online:
            return name.strip()
    return online[0] if online else ""


def post(path: str, body: bytes, kind: str, who: str) -> dict:
    req = urllib.request.Request(BASE + path, data=body, method="POST", headers={
        "Content-Type": kind, "X-Token": TOKEN, "X-Player": who})
    with urllib.request.urlopen(req, context=UNVERIFIED, timeout=60) as r:
        return json.loads(r.read())


def wait_port(port: int, limit: float = 60) -> bool:
    end = time.time() + limit
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return True
        except OSError:
            time.sleep(0.5)
    return False


def local(addr: str) -> bool:
    try:
        ip = ipaddress.ip_address(addr.strip("[]"))
    except ValueError:
        return addr in ("localhost", "*")
    return ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_unspecified


def connections(pids: list[int]) -> list[str]:
    out = subprocess.run(["lsof", "-a", "-nP", "-i", "-p", ",".join(map(str, pids))],
                         capture_output=True, text=True).stdout.splitlines()[1:]
    return [" ".join(line.split()[-2:]) for line in out]


# Per language: a macOS voice, and phrases for night tried in turn (full sentences first).
LANGUAGES = {
    "es": ("Spanish", "Eddy (Spanish (Mexico))", ("que se haga de noche", "haz que sea de noche", "pon la noche")),
    "el": ("Greek", "Melina", ("κάνε να είναι νύχτα", "νύχτα")),
    "he": ("Hebrew", "Carmit", ("תעשה שיהיה לילה", "לילה")),
}


def main() -> int:
    keep = "--keep" in sys.argv
    code = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--language=")), "es")
    name, voice, phrases = LANGUAGES[code]
    global LANGUAGE
    LANGUAGE = code
    started = datetime.now()
    blocked, detail = internet_blocked()
    if not check("No internet from inside the sandbox (control)", blocked, detail):
        print("The sandbox is not blocking the internet: the proof is void.")
        return report(started, void=True)
    who = player()
    check("The game answers on this computer (RCON, 127.0.0.1)", bool(who),
          f"player online: {'yes' if who else 'no'}")
    if not who:
        return report(started)
    check("Pairing code present in app/.env", bool(TOKEN), "read here, not printed")

    page = subprocess.Popen([sys.executable, "-m", "bridge", "web"], cwd=APP,
                            env={**os.environ, "CRAFT_SPEECH_LANGUAGE": code},
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    up = wait_port(8765) and wait_port(8178, 90)
    check("Phone page and whisper.cpp started inside the sandbox", up, "ports 8765 and 8178")
    if not up:
        page.terminate()
        return report(started)

    before = count("@e[type=sheep]")
    t = time.time()
    reply = post("/say", json.dumps({"text": "sheep", "player": who}).encode(), "application/json", who)
    after, end = before, time.time() + 15  # they arrive one by one
    while time.time() < end and after - before < 12:
        time.sleep(0.5)
        after = count("@e[type=sheep]")
    check('Typed "sheep" runs in the game', reply.get("ok") and after - before >= 12,
          f"sheep {before} -> {after}; reply {reply.get('fast') and 'fast path' or reply}",
          round(time.time() - t, 2))

    # A synthetic voice, so the test needs no person; each phrase is tried in turn
    # and every attempt is reported, failures included.
    attempts, night = [], 0
    for phrase in phrases:
        rcon("time set day")
        with tempfile.TemporaryDirectory() as tmp:
            aiff, wav = Path(tmp, "said.aiff"), Path(tmp, "said.wav")
            subprocess.run(["say", "-v", voice, "-o", str(aiff), phrase], check=True)
            subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)],
                           check=True)
            t = time.time()
            reply = post("/listen", wav.read_bytes(), "audio/wav", who)
        time.sleep(1.5)
        night = daytime()
        attempts.append(f"said {phrase!r}, heard {reply.get('heard', '')!r}, "
                        f"{'fast path' if reply.get('fast') else 'not a quick phrase'}, daytime {night}")
        if 12000 <= night <= 23500:
            break
    check(f"Spoken {name} turns the game to night", 12000 <= night <= 23500, "; ".join(attempts),
          round(time.time() - t, 2))

    held = connections([page.pid] + [int(p) for p in subprocess.run(
        ["pgrep", "-f", "whisper-server"], capture_output=True, text=True).stdout.split()])
    remote = [c for c in held if "->" in c]
    far = [c for c in remote if not local(c.split("->")[1].rsplit(":", 1)[0])]
    check("Every connection the page and whisper hold stays on this computer or the home network",
          not far, f"{len(held)} sockets; beyond the home network: {far or 'none'}")

    if keep:
        print("The phone page is still running in the sandbox (no internet) for a test from the phone. "
              "Stop it with: pkill -f 'bridge web'")
    else:
        page.terminate()
    return report(started)


def report(started: datetime, void: bool = False) -> int:
    ok = not void and checks and all(c["ok"] for c in checks)
    stamp = started.strftime("%Y%m%d-%H%M") + f"-{LANGUAGE}"
    logs = APP / "logs"
    logs.mkdir(exist_ok=True)
    data = {"when": started.isoformat(timespec="seconds"), "passed": bool(ok), "void": void,
            "sandbox": "app/scripts/offline.sb: network-outbound denied except localhost", "checks": checks}
    (logs / f"offline-proof-{stamp}.json").write_text(json.dumps(data, indent=2))
    lines = [f"# Offline proof, {started:%Y-%m-%d %H:%M}", "",
             f"**Result: {'PASSED' if ok else 'VOID' if void else 'FAILED'}.** "
             "The phone page, whisper.cpp and the bridge ran in a macOS sandbox that refuses every network "
             "connection except to this computer.", ""]
    lines += [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']}" + (f" ({c['detail']})" if c["detail"] else "")
              + (f", {c['seconds']} s" if c["seconds"] is not None else "") for c in checks]
    lines += ["", "Not covered: the Minecraft server runs in Docker outside the sandbox; players already signed "
              "in keep playing, but new sign-ins need Mojang or Xbox Live. Requests that need Claude need the "
              "internet or a local model."]
    (logs / f"offline-proof-{stamp}.md").write_text("\n".join(lines) + "\n")
    print(f"Report: app/logs/offline-proof-{stamp}.md")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
