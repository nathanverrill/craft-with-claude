"""`bridge play`: one step from a fresh clone to a world you can join.

Says "let's rock" (or "play") in Claude Code and this runs: it checks Docker,
makes or refreshes app/.env, starts the server if it is not already up, waits
until it answers, gives a brand-new server the one restart Geyser needs, and
says how to join. Running it again when everything is up only says so.
Nothing secret is printed: the password and address stay in app/.env and
app/JOIN.txt.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

# Geyser writes its config on the first start; the restart after that applies
# the Bedrock settings to it. Only its existence is checked, never its contents.
GEYSER_CONFIG = Path("server/plugins/Geyser-Spigot/config.yml")
JOIN_HELP = ("Java Edition on this computer: add the server dev.craftwithclaude.com. "
             "Bedrock (phone, tablet, Xbox): the address is in app/JOIN.txt "
             "(run `open app/JOIN.txt` to see it).")


def docker_ready(run=subprocess.run) -> bool:
    try:
        return run(["docker", "info"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


def wait_until_up(alive, sleep=time.sleep, limit: float = 600, step: float = 5,
                  say=print) -> bool:
    """Poll `alive()` until the server answers, saying every half minute that
    it is still starting (the first start downloads it and takes a few minutes)."""
    waited = 0.0
    while waited < limit:
        if alive():
            return True
        sleep(step)
        waited += step
        if waited % 30 == 0:
            say(f"Still starting ({int(waited)} s)...")
    return False


def play(setup, alive, run=subprocess.run, sleep=time.sleep, say=print,
         geyser: Path = GEYSER_CONFIG) -> int:
    """Bring everything up. `setup` makes or refreshes .env; `alive()` is True
    once the server answers RCON. Returns a process exit code."""
    if not docker_ready(run):
        say("Docker isn't running. Install Docker Desktop (docker.com) or open it, "
            "then say \"let's rock\" again. That is the one step only you can do.")
        return 1
    setup()
    if alive():
        say("The server is already running. " + JOIN_HELP)
        return 0
    first = not geyser.exists()
    if first:
        say("Starting the Minecraft server for the first time: it downloads the server, "
            "which takes a few minutes. Starting it accepts the Minecraft EULA "
            "(https://aka.ms/MinecraftEULA).")
    else:
        say("Starting the Minecraft server...")
    run(["docker", "compose", "up", "-d"], check=True, capture_output=True)
    if not wait_until_up(alive, sleep, say=say):
        say("The server did not answer within 10 minutes. "
            "Ask Claude to look at `docker compose --project-directory app logs`.")
        return 1
    if first:
        say("First start done; restarting once to switch on Bedrock and console players...")
        run(["docker", "compose", "restart"], check=True, capture_output=True)
        sleep(10)  # let the old process go before asking whether it answers
        if not wait_until_up(alive, sleep, say=say):
            say("The server did not come back after the restart. "
                "Ask Claude to look at the logs.")
            return 1
    say("Ready. " + JOIN_HELP + " Then look somewhere in the game and say what to build.")
    return 0
