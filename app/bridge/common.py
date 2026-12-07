"""What every part of the bridge shares: where it runs, its settings file, the server connection
and the mark that the world changed since it was last saved.
"""

import os
import re
from pathlib import Path

from .rcon import Rcon

APP = Path(__file__).resolve().parent.parent  # the app folder


START = Path.cwd()  # where the command was run, for the paths it is given and shown


BUILDS_DIR = Path("builds")  # saved builds, gitignored


OK_REPLIES = ("Successfully filled", "No blocks were filled", "Changed the block",
              "Could not set the block")


NUM = r"(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)"


# Only these shapes are ever placed into a server command.
PLAYER_NAME = re.compile(r"\.?[A-Za-z0-9_]{1,32}")


BLOCK_ID = re.compile(r"[a-z0-9_:]+(\[[a-z0-9_=,]+\])?")


def load_env(path: Path = Path(".env")) -> None:
    """Read KEY=VALUE lines from .env without overriding real env vars."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def shown(path) -> str:
    """A path inside app/ as the caller should type it."""
    return os.path.relpath(APP / path, START)


DIRTY = Path("out/.world-changed")  # touched when the bridge changes the world


def mark_changed() -> None:
    DIRTY.parent.mkdir(exist_ok=True)
    DIRTY.touch()


def flush_if_changed(rcon: Rcon, force: bool = False) -> None:
    """`save-all flush` so the region files are current, but only if the bridge
    changed the world since the last flush: every flush prints a message to
    operators in chat. Edits made by hand in the game are not seen: pass --flush."""
    if force or DIRTY.exists() or not any(DIRTY.parent.glob("*.json")):
        rcon.command("save-all flush")
        DIRTY.unlink(missing_ok=True)


def connect() -> Rcon:
    return Rcon(
        os.environ.get("RCON_HOST", "127.0.0.1"),
        int(os.environ.get("RCON_PORT", "25575")),
        os.environ.get("RCON_PASSWORD", ""),
    )


ENV = Path(".env")


def set_env(key: str, value: str, path: Path = ENV) -> None:
    """Set KEY=value in .env, replacing an empty or existing line for KEY."""
    lines = path.read_text().splitlines() if path.exists() else []
    for i, line in enumerate(lines):
        if line.partition("=")[0].strip() == key:
            lines[i] = f"{key}={value}"
            break
    else:
        lines.append(f"{key}={value}")
    path.write_text("\n".join(lines) + "\n")
    path.chmod(0o600)
