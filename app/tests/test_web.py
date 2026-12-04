import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

from bridge import web


def test_text_is_one_clean_line_and_capped():
    assert web.clean_text("  make\nit\x07  night ") == "make it night"
    assert len(web.clean_text("a" * 900)) == web.MAX_TEXT


def test_token_must_match_exactly():
    assert web.token_ok("abc", "abc")
    assert not web.token_ok("abd", "abc") and not web.token_ok(None, "abc") and not web.token_ok("", "")


def test_known_phrases_run_now_without_claude(tmp_path):
    replies, asked = web.Replies(tmp_path / "r.json"), []
    out = web.handle("sheep", lambda t: True, lambda t: ["summoned 12 sheep"], asked.append, replies)
    assert out["ok"] and out["fast"] and not asked
    assert replies.items[-1]["state"] == "done" and "sheep" in replies.items[-1]["answer"]


def test_everything_else_goes_to_claude(tmp_path):
    replies = web.Replies(tmp_path / "r.json")
    out = web.handle("build a castle", lambda t: False, None, lambda t: "Built a castle.", replies,
                     background=lambda f: f())
    assert out["ok"] and not out["fast"]
    assert replies.items[-1]["state"] == "done" and replies.items[-1]["answer"] == "Built a castle."


def test_no_game_is_reported_not_raised(tmp_path):
    replies = web.Replies(tmp_path / "r.json")

    def boom(t):
        raise OSError("connection refused")
    out = web.handle("sheep", lambda t: True, boom, None, replies)
    assert not out["ok"] and replies.items[-1]["state"] == "failed"


def test_pairing_makes_a_code_once_and_writes_the_address(tmp_path):
    store = {}
    phone = tmp_path / "PHONE.txt"
    t1 = web.pairing(lambda: store.get("t"), lambda t: store.update(t=t), "192.0.2.5", 8765, phone)
    t2 = web.pairing(lambda: store.get("t"), lambda t: store.update(t=t), "192.0.2.5", 8765, phone)
    assert t1 == t2 and f"http://192.0.2.5:8765/?t={t1}" in phone.read_text()


def test_the_server_refuses_without_the_code_and_routes_with_it(tmp_path):
    replies = web.Replies(tmp_path / "r.json")
    route = lambda text: web.handle(text, lambda t: True, lambda t: ["ok"], None, replies)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler("secret", route, replies))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert b"Craft with Claude" in urllib.request.urlopen(base + "/").read()

        def say(token):
            req = urllib.request.Request(base + "/say", data=json.dumps({"text": "sheep"}).encode(),
                                         headers={"Content-Type": "application/json", "X-Token": token})
            try:
                return urllib.request.urlopen(req).status
            except urllib.error.HTTPError as e:
                return e.code
        assert say("wrong") == 403 and not replies.items
        assert say("secret") == 200 and replies.items[-1]["text"] == "sheep"
    finally:
        srv.shutdown()


def test_slash_commands_are_not_run_from_the_phone(tmp_path):
    ran, asked = [], []
    replies = web.Replies(tmp_path / "r.json")
    web.handle("slash op somebody", lambda t: True, lambda t: ran.append(t) or ["done"],
               lambda t: asked.append(t) or "ok", replies, background=lambda f: f())
    assert ran == [] and asked == ["slash op somebody"]  # not run as a command; Claude decides
