"""Pass requests from Claude Code to a local model server unchanged, and keep a copy of each.

    python3 app/scripts/capture_proxy.py --listen 8090 --to http://127.0.0.1:8080 --out app/logs/captures

Point Claude Code at the proxy (LOCAL_URL=http://127.0.0.1:8090) to see exactly what the model
receives: the system prompt, the tool list, the messages, and which model each request names
(a subagent's requests are separate, with its own prompt). Responses stream through as they
arrive (server-sent events), and are saved too. Local only; standard library only.
"""
import argparse
import http.client
import itertools
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

COUNTER = itertools.count(1)
LOCK = threading.Lock()


class Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # close after each response: no lengths needed for a stream

    def log_message(self, *args):
        pass

    def _forward(self, method: str):
        length = int(self.headers.get("content-length") or 0)
        body = self.rfile.read(length) if length else b""
        with LOCK:
            n = next(COUNTER)
        began = time.time()
        target = urlsplit(self.server.to)
        conn = http.client.HTTPConnection(target.hostname, target.port, timeout=600)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length")}
        conn.request(method, self.path, body=body, headers=headers)
        resp = conn.getresponse()
        self.send_response(resp.status)
        for k, v in resp.getheaders():
            if k.lower() not in ("transfer-encoding", "connection", "content-length"):
                self.send_header(k, v)
        self.end_headers()
        chunks = []
        first = None
        while True:
            chunk = resp.read1(65536) if hasattr(resp, "read1") else resp.read(65536)
            if not chunk:
                break
            first = first or time.time()
            chunks.append(chunk)
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except OSError:
                break
        if method == "POST" and self.path.startswith("/v1/messages"):
            self._save(n, body, b"".join(chunks), began, first)

    def _save(self, n, body, reply, began, first):
        try:
            req = json.loads(body)
        except ValueError:
            req = {"raw": body.decode(errors="replace")}
        record = {
            "n": n, "at": began, "path": self.path, "seconds": round(time.time() - began, 2),
            "first_byte_s": round(first - began, 2) if first else None,
            "model": req.get("model"), "stream": req.get("stream"), "max_tokens": req.get("max_tokens"),
            "system": req.get("system"), "tools": req.get("tools"), "messages": req.get("messages"),
            "extra": {k: v for k, v in req.items() if k not in ("model", "stream", "max_tokens", "system",
                                                                "tools", "messages")},
            "reply": reply.decode(errors="replace"),
        }
        out = self.server.out / f"{n:04d}.json"
        out.write_text(json.dumps(record, indent=1))

    def do_POST(self):
        self._forward("POST")

    def do_GET(self):
        self._forward("GET")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", type=int, default=8090)
    ap.add_argument("--to", default="http://127.0.0.1:8080")
    ap.add_argument("--out", default="app/logs/captures")
    args = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.listen), Proxy)
    server.to = args.to
    server.out = Path(args.out)
    server.out.mkdir(parents=True, exist_ok=True)
    print(f"Capturing on http://127.0.0.1:{args.listen} -> {args.to}, into {server.out}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
