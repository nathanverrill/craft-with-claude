import socket
import struct
import threading

from bridge.rcon import Rcon


def _packet(request_id: int, kind: int, body: str) -> bytes:
    payload = struct.pack("<ii", request_id, kind) + body.encode() + b"\x00\x00"
    return struct.pack("<i", len(payload)) + payload


def _read_packet(conn):
    def read(n):
        buf = b""
        while len(buf) < n:
            buf += conn.recv(n - len(buf))
        return buf

    (length,) = struct.unpack("<i", read(4))
    data = read(length)
    request_id, kind = struct.unpack("<ii", data[:8])
    return request_id, kind, data[8:-2].decode()


def _serve(listener, reply_pieces):
    """A fake server: accepts the password, answers one command in pieces
    of at most 4096 bytes, like the real one."""
    conn, _ = listener.accept()
    with conn:
        request_id, _, _ = _read_packet(conn)  # auth
        conn.sendall(_packet(request_id, 2, ""))
        command_id, _, _ = _read_packet(conn)
        for piece in reply_pieces:
            conn.sendall(_packet(command_id, 0, piece))
        conn.recv(1)  # stay connected until the client closes, as the real server does


def test_reply_split_over_several_packets_is_joined():
    pieces = ["a" * 4096, "b" * 4096, "tail"]
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=_serve, args=(listener, pieces))
        thread.start()
        with Rcon("127.0.0.1", listener.getsockname()[1], "pw") as rcon:
            assert rcon.command("list") == "".join(pieces)
        thread.join()


def test_reply_of_exactly_one_full_piece_does_not_hang():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=_serve, args=(listener, ["a" * 4096]))
        thread.start()
        with Rcon("127.0.0.1", listener.getsockname()[1], "pw") as rcon:
            assert rcon.command("list") == "a" * 4096
        thread.join()


def test_empty_reply():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        thread = threading.Thread(target=_serve, args=(listener, [""]))
        thread.start()
        with Rcon("127.0.0.1", listener.getsockname()[1], "pw") as rcon:
            assert rcon.command("save-all") == ""
        thread.join()
