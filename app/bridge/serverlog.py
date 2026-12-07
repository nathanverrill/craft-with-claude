"""Keep the Minecraft server's own log in app/logs/minecraft/, addresses removed.

The server writes `logs/latest.log` in its folder and compresses each finished
day's log beside it (`YYYY-MM-DD-N.log.gz`); nothing deletes them. Its folder
is closed to Claude Code (it holds the settings), and the container's copy
(`docker compose logs`) keeps only the newest 200 MB, which a busy session
fills in a few hours. So the bridge copies the log out as it grows, with every
network address replaced by `<address>`: finished logs once each, and
latest.log from where the last copy stopped. It runs when each turn ends (the
Stop hook's `stats collect`) and on `bridge logs`. Player names stay.
"""

import gzip
import hashlib
import json
import re
from pathlib import Path

SOURCE = Path("server/logs")
DEST = Path("logs/minecraft")
STATE = ".copied.json"  # in DEST: how far latest.log has been copied
HEAD = 512  # at most this much of latest.log's first line tells one log from the next

IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?(?![\w.])")
# hex groups and colons: an IPv6 address if it has "::" or at least five colons (a time has two)
IPV6 = re.compile(r"(?<![\w:])\[?[0-9A-Fa-f:]*:[0-9A-Fa-f:]*(?:%\w+)?\]?(?::\d{1,5})?(?![\w:])")


def redact(text: str) -> str:
    """The text with every IPv4 and IPv6 address (and its port) replaced."""
    text = IPV4.sub("<address>", text)

    def six(m: re.Match) -> str:
        core = m.group(0).strip("[]")
        return "<address>" if "::" in core or core.count(":") >= 5 else m.group(0)
    return IPV6.sub(six, text)


def copy(source: Path | None = None, dest: Path | None = None) -> tuple[int, int]:
    """Copy what is new; return (finished logs copied, bytes of latest.log added)."""
    source, dest = source or SOURCE, dest or DEST
    if not source.is_dir():
        return 0, 0
    dest.mkdir(parents=True, exist_ok=True)
    state_file = dest / STATE
    try:
        state = json.loads(state_file.read_text())
    except (OSError, ValueError):
        state = {}
    finished = 0
    for gz in sorted(source.glob("*.log.gz")):
        out = dest / gz.name
        if out.exists():
            continue
        text = gzip.decompress(gz.read_bytes()).decode("utf-8", "replace")
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_bytes(gzip.compress(redact(text).encode()))
        tmp.replace(out)
        finished += 1
    added = 0
    latest = source / "latest.log"
    if latest.is_file():
        with latest.open("rb") as fh:
            head = hashlib.sha256(fh.readline(HEAD)).hexdigest()  # its first line, with its time
            size = latest.stat().st_size
            start = state.get("offset", 0) if state.get("head") == head and state.get("offset", 0) <= size else 0
            fh.seek(start)
            new = fh.read(size - start)
        new = new[:new.rfind(b"\n") + 1]  # whole lines only: the rest comes next time
        mode = "a" if start else "w"
        with (dest / "latest.log").open(mode, encoding="utf-8") as out:
            out.write(redact(new.decode("utf-8", "replace")))
        added = len(new)
        state = {"head": head, "offset": start + len(new)}
        state_file.write_text(json.dumps(state))
    return finished, added
