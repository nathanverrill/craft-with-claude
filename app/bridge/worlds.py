"""World versions: one folder per version in server/, the active one named by
LEVEL in .env (the server's level-name). Switching is a restart, nothing moves.

Each world keeps its own build list and undo snapshots in builds/.worlds/<level>/,
so `bridge list` and `bridge undo` always match the world that is loaded.
A release is archived whole as backups/<level>.tar.gz: the world folder and,
beside it, its build list (index.json and .undo/).

    python3 -m bridge world              # the active world, the others, the archives
    python3 -m bridge world new v3       # switch to a new, empty world-v3 (fresh terrain)
    python3 -m bridge world load v2      # switch back to world-v2
    python3 -m bridge world save         # archive the active world to backups/
"""

import json
import os
import re
import subprocess
import tarfile
import time
from pathlib import Path

DEFAULT = "world"
NAME = re.compile(r"[A-Za-z0-9_-]{1,40}")
SERVER = Path("server")
BACKUPS = Path("backups")
LEDGERS = Path("builds/.worlds")


def level() -> str:
    """The active world's folder name (LEVEL in .env, else `world`)."""
    name = os.environ.get("LEVEL", "").strip() or DEFAULT
    if not NAME.fullmatch(name):
        raise SystemExit(f"LEVEL in app/.env is not a plain folder name: {name!r}")
    return name


def world_name(value: str) -> str:
    """`v3` or `3` means world-v3; any other plain name is used as it is."""
    value = value.strip()
    if re.fullmatch(r"v?\d+", value):
        value = "world-v" + value.lstrip("v")
    if not NAME.fullmatch(value):
        raise SystemExit("A world name is letters, digits, - and _ only, e.g. v3 or world-v3")
    return value


def ledger_dir(name: str | None = None) -> Path:
    """Where a world's build list and undo snapshots live. The plain `world`
    keeps the old place (builds/index.json) if a list is already there."""
    name = name or level()
    if name == DEFAULT and Path("builds/index.json").exists():
        return Path("builds")
    return LEDGERS / name


def region_dir(name: str | None = None) -> str:
    return f"{SERVER}/{name or level()}/dimensions/minecraft/overworld/region"


def pack_dir(name: str | None = None) -> str:
    return f"{SERVER}/{name or level()}/datapacks/tmp_builds"


def is_world(path: Path) -> bool:
    return (path / "level.dat").is_file()


def worlds() -> list[str]:
    return sorted(p.name for p in SERVER.iterdir() if p.is_dir() and is_world(p)) \
        if SERVER.is_dir() else []


def archives() -> list[str]:
    return sorted(p.name for p in BACKUPS.glob("world-v*")) if BACKUPS.is_dir() else []


def describe() -> str:
    active = level()
    lines = [f"Active world: {active}"]
    others = [w for w in worlds() if w != active]
    if others:
        lines.append("Other worlds in app/server/ (load with `bridge world load <name>`): "
                     + ", ".join(others))
    saved = archives()
    if saved:
        lines.append("Archived in app/backups/: " + ", ".join(saved))
    return "\n".join(lines)


def restart_server() -> None:
    """Recreate the server container so it reads the new LEVEL."""
    result = subprocess.run(["docker", "compose", "--project-directory", ".", "up", "-d"],
                            check=False, capture_output=True, text=True)
    if result.returncode:
        raise SystemExit("LEVEL is set, but the server did not restart. Run: "
                         "docker compose --project-directory app up -d")


# A superflat world: bedrock, 60 stone, 3 dirt, grass (top at y=0), plains, no features or lakes.
FLAT_SETTINGS = json.dumps({
    "layers": [{"block": "minecraft:bedrock", "height": 1}, {"block": "minecraft:stone", "height": 60},
               {"block": "minecraft:dirt", "height": 3}, {"block": "minecraft:grass_block", "height": 1}],
    "biome": "minecraft:plains", "features": False, "lakes": False}, separators=(",", ":"))


def switch(name: str, set_env, *, new: bool, restart=restart_server, flat: bool = False) -> str:
    """Point LEVEL at `name` and restart. `new` must not exist yet; a load must.
    `flat` generates the new world as superflat; the settings go only to this
    start (not .env), since an existing world keeps the generator it was made with."""
    if flat and not new:
        raise SystemExit("--flat is only for a new world")
    exists = is_world(SERVER / name)
    if new and exists:
        raise SystemExit(f"{name} already exists: use `bridge world load {name}`, "
                         "or pick a new name")
    if not new and not exists:
        hint = (f" It is archived in app/backups/{name}: move its world folder to "
                f"app/server/{name} first.") if (BACKUPS / name).exists() or \
            (BACKUPS / f"{name}.tar.gz").exists() else ""
        raise SystemExit(f"No world called {name} in app/server/.{hint}")
    if name == level():
        return f"{name} is already the active world."
    set_env("LEVEL", name)
    os.environ["LEVEL"] = name
    if flat:
        os.environ["LEVEL_TYPE"] = "minecraft:flat"
        os.environ["GENERATOR_SETTINGS"] = FLAT_SETTINGS
    restart()
    if new:
        return (f"Switched to a new world, {name}: the server is restarting and generating "
                f"{'flat' if flat else 'fresh'} terrain. Its build list starts empty.")
    return f"Switched to {name}: the server is restarting with it."


def save(name: str | None = None, flush=None) -> Path:
    """Archive the active world and its build list as backups/<name>.tar.gz
    (name defaults to the world's own; an existing archive is never replaced)."""
    active = level()
    world = SERVER / active
    if not is_world(world):
        raise SystemExit(f"No world folder for {active} in app/server/ yet")
    if flush:
        flush()
    BACKUPS.mkdir(exist_ok=True)
    out = BACKUPS / f"{name or active}.tar.gz"
    if out.exists():
        out = BACKUPS / f"{name or active}-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    ledger = ledger_dir(active)
    with tarfile.open(out, "w:gz") as tar:
        tar.add(world, arcname=active, filter=lambda t: None if t.name.endswith("session.lock") else t)
        for item in ("index.json", ".undo"):
            if (ledger / item).exists():
                tar.add(ledger / item, arcname=item)
    return out
