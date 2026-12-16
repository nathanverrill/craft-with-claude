"""Minimal Source RCON client (the protocol Minecraft servers speak)."""

import os
import socket
import struct

AUTH, COMMAND = 3, 2
MAX_PIECE = 4096  # the server splits longer replies into pieces of this many bytes
GRACE = 0.25  # seconds to wait for another piece after a full one


class RconError(Exception):
    pass


# BRIDGE_OFFLINE=1: an offline build window, the server stopped. Builders' programs that talk
# RCON themselves run unchanged: the chunk-loading and save commands they send are answered as
# done (the region files are the world), "list" says nobody is online (so a wait for the server
# ends at once), and anything that would change the world over RCON is refused, never dropped.
OFFLINE_REPLIES = (
    ("forceload query", "No force loaded chunks were found in minecraft:overworld"),
    ("forceload", "Marked chunks for force loading (offline: the region files are always loaded)"),
    ("execute if loaded", "Test passed"), ("execute unless loaded", "Test failed"),
    ("save-all", "Saved the game"), ("save-off", "Automatic saving is now disabled"),
    ("save-on", "Automatic saving is now enabled"),
    ("list", "There are 0 of a max of 20 players online: "),
    ("tps", "TPS from last 1m, 5m, 15m: offline"), ("time query", "The time is 0"),
    ("bossbar", ""), ("title", ""), ("tellraw", ""), ("say", ""), ("playsound", ""), ("particle", ""),
    ("scoreboard", ""), ("gamerule", ""), ("tell ", ""), ("msg ", ""),
)


class _NoSocket:
    """Stands in for the connection during an offline window: settings and closing do nothing."""
    def settimeout(self, *_):
        pass

    def close(self):
        pass


def offline() -> bool:
    return os.environ.get("BRIDGE_OFFLINE", "").strip().lower() in ("1", "true", "yes")


class Rcon:
    def __init__(self, host: str, port: int, password: str, timeout: float = 10):
        self.offline = offline()
        if self.offline:
            self.sock = _NoSocket()
            return
        try:
            self.sock = socket.create_connection((host, port), timeout=timeout)
        except OSError as e:
            raise RconError(
                f"Cannot reach the server at {host}:{port} ({e}). "
                "Is it running? Try: docker compose up -d"
            ) from e
        self._send(AUTH, password)
        if self._recv()[0] == -1:
            raise RconError("RCON password rejected. Check RCON_PASSWORD in .env")

    def command(self, cmd: str) -> str:
        """Run a command and return its full reply.

        The server splits long replies into pieces and never says how many: a
        short piece is the last; after a full one, wait briefly for another.
        """
        if self.offline:
            c = cmd.strip().lstrip("/")
            for start, reply in OFFLINE_REPLIES:
                if c.startswith(start):
                    return reply
            raise RconError(f"offline build window (BRIDGE_OFFLINE=1): the server is stopped, so "
                            f"'{c[:60]}' was not run")
        self._send(COMMAND, cmd)
        parts = []
        while True:
            body = self._recv()[1]
            parts.append(body)
            if len(body.encode()) < MAX_PIECE or not self._more_coming():
                break
        reply = "".join(parts)
        try:  # app/actions.json; a failing action must never break the command
            from . import actions
            actions.after(cmd, reply)
        except Exception:
            pass
        return reply

    def close(self) -> None:
        if self.sock:
            self.sock.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _send(self, kind: int, body: str) -> None:
        payload = struct.pack("<ii", 0, kind) + body.encode() + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(payload)) + payload)

    def _more_coming(self) -> bool:
        previous = self.sock.gettimeout()
        self.sock.settimeout(GRACE)
        try:
            return bool(self.sock.recv(1, socket.MSG_PEEK))  # b"" means closed
        except TimeoutError:
            return False
        finally:
            self.sock.settimeout(previous)

    def _recv(self) -> tuple[int, str]:
        (length,) = struct.unpack("<i", self._read(4))
        data = self._read(length)
        (request_id,) = struct.unpack("<i", data[:4])
        return request_id, data[8:-2].decode(errors="replace")

    def _read(self, n: int) -> bytes:
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise RconError("Server closed the RCON connection")
            buf += chunk
        return buf
