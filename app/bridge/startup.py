"""Getting going: `setup` (settings and the generated RCON password), `play` ("let's rock")
and `web` (the phone page with whisper.cpp).
"""

import json
import os
import re
import secrets
import shutil
import socket
import sys
from pathlib import Path

from . import stats
from .common import APP, ENV, connect, load_env, set_env
from .rcon import RconError
from .where import look_target, online_players, player_view

def lan_ip() -> str | None:
    """This computer's address on the local network, or None if it has none.
    Choosing a route for a UDP socket sends nothing. BRIDGE_LAN_IP overrides
    it (the offline proof sets it, since its sandbox refuses even that)."""
    if os.environ.get("BRIDGE_LAN_IP"):
        return os.environ["BRIDGE_LAN_IP"]
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 9))  # a reserved test address
            return sock.getsockname()[0]
    except OSError:
        return None


IPV4 = re.compile(r"\d+\.\d+\.\d+\.\d+")


JOIN = Path("JOIN.txt")  # how to join, for the person to open: kept out of command output


def cmd_setup(path: Path = ENV, example: Path = Path(".env.example"), ip=lan_ip,
              join: Path = JOIN) -> None:
    """Make or refresh .env: a generated RCON password the first time, and
    this computer's LAN address for Bedrock players (kept current, unless a
    host name was put there by hand). The password and the address are never
    printed: how to join is written to JOIN.txt for the person to open."""
    if not path.exists():
        path.write_text(example.read_text())
    text = path.read_text()
    if not re.search(r"^RCON_PASSWORD=(?!change-me$).+", text, re.MULTILINE):
        set_env("RCON_PASSWORD", secrets.token_hex(24), path)
        print("Made app/.env with a new RCON password.")
    found = re.search(r"^BEDROCK_ADDRESS=(.*)$", text, re.MULTILINE)
    now, here = (found.group(1).strip() if found else ""), ip()
    if here and here != now and (not now or IPV4.fullmatch(now)):
        set_env("BEDROCK_ADDRESS", here, path)
        print("This computer's network address is set." if not now else
              "This computer's network address changed: restart the server.")
        now = here
    join.write_text(
        "How to join your world\n\n"
        "Java Edition, on this computer: add the server dev.craftwithclaude.com\n"
        + (f"Bedrock (phone, tablet, Windows): add a server with address {now}, port 19132\n"
           if now else "Bedrock: this computer has no network address yet.\n"))
    print("How to join is in app/JOIN.txt (open it yourself; it is not shown here).")


def cmd_play(args) -> int:
    from bridge import play

    def alive() -> bool:
        load_env()
        try:
            connect().command("list")
            return True
        except Exception:
            return False
    return play.play(cmd_setup, alive)


def cmd_setup_action(args) -> None:
    cmd_setup()
    if args.live:  # downloads the mcpq client from PyPI: only when asked
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--target", ".deps",
                        "mcpq==2.0.2"], check=True)
        print("Installed the live-connection client into app/.deps.")
    if args.language:
        only = "" if args.language.lower() == "off" else args.language.lower()
        set_env("CRAFT_LANGUAGE", only)
        print(f"Only requests in {only.capitalize()} are done now." if only else "Requests in any language are done.")


def cmd_web(args) -> None:
    """The phone page, with whisper.cpp's server beside it for speech to text."""
    import subprocess
    from . import fast, web
    token = web.pairing(lambda: os.environ.get("WEB_TOKEN", ""),
                        lambda t: set_env("WEB_TOKEN", t), lan_ip(), args.port)

    def online(name: str):
        """The player as the game knows them (a Bedrock name may be typed without its "."), or None."""
        try:
            with connect() as rcon:
                players = online_players(rcon)
        except (RconError, OSError):
            return None
        for candidate in (name, "." + name):
            for p in players:
                if p.lower() == candidate.lower():
                    return p
        return None

    def run_fast(text: str, player: str):
        with connect() as rcon:
            done = fast.run(rcon, player, text, look_target, player_view)
        stats.log_event("fast", prompt=text[:500], done=done, via="web", player=player)
        return done

    def claude(text: str, player: str, reply: int | None = None) -> str:
        stats.log_event("web", prompt=text[:500], player=player, reply=reply)
        return web.ask_claude(text, player, APP.parent, reply=reply)

    def tell(player: str, line: str) -> None:
        with connect() as rcon:
            rcon.command("tellraw " + player + " " + json.dumps({"text": line, "color": "gray"}))

    model = Path(os.environ.get("WHISPER_MODEL", "~/models/craft/ggml-small.bin")).expanduser()
    whisper = None
    if shutil.which("whisper-server") and model.exists():
        whisper = subprocess.Popen(["whisper-server", "-m", str(model), "--host", "127.0.0.1", "--port", "8178"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        print("Hold-to-talk needs whisper.cpp (brew install whisper-cpp) and its model at "
              f"{model}; typing works without it.")
    ip = lan_ip()
    certs = web.ensure_certs(ip) if ip else None
    replies = web.Replies()
    only = os.environ.get("CRAFT_LANGUAGE", "").lower()
    try:
        web.serve(token, lambda text, player, spoken: web.handle(
            text, player, fast.match, run_fast, claude, replies, online=online, spoken=spoken, tell=tell,
            only=only),
            replies, args.port, certs=certs)
    finally:
        if whisper:
            whisper.terminate()
