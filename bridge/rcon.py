"""Minimal Source RCON client (the protocol Minecraft servers speak)."""

import socket
import struct

AUTH, COMMAND = 3, 2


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
        self._send(COMMAND, cmd)
        return self._recv()[1]

    def close(self) -> None:
        self.sock.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _send(self, kind: int, body: str) -> None:
        payload = struct.pack("<ii", 0, kind) + body.encode() + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(payload)) + payload)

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
