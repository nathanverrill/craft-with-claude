"""Minimal Source RCON client (the protocol Minecraft servers speak)."""

import socket
import struct

AUTH, COMMAND = 3, 2
MAX_PIECE = 4096  # the server splits longer replies into pieces of this many bytes
GRACE = 0.25  # seconds to wait for another piece after a full one


class RconError(Exception):
    pass


class Rcon:
    def __init__(self, host: str, port: int, password: str, timeout: float = 10):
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

        The server splits a reply longer than 4096 bytes into pieces and never
        says how many. A piece shorter than that is the last; after a full
        one, wait briefly in case another follows.
        """
        self._send(COMMAND, cmd)
        parts = []
        while True:
            body = self._recv_body()
            parts.append(body)
            if len(body.encode()) < MAX_PIECE or not self._more_coming():
                break
        reply = "".join(parts)
        try:  # a command may also act outside the game (app/actions.json); that never breaks it
            from . import actions
            actions.after(cmd, reply)
        except Exception:
            pass
        return reply

    def close(self) -> None:
        self.sock.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _send(self, kind: int, body: str) -> None:
        payload = struct.pack("<ii", 0, kind) + body.encode() + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(payload)) + payload)

    def _recv_body(self) -> str:
        return self._recv()[1]

    def _more_coming(self) -> bool:
        """True if another piece arrives within the grace period."""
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
