import json
import threading
import urllib.error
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
    out = web.handle("sheep", "steve", lambda t: True, lambda t, p: ["summoned 12 sheep"], asked.append, replies)
    assert out["ok"] and out["fast"] and not asked
    assert replies.items[-1]["state"] == "done" and "sheep" in replies.items[-1]["answer"]


def test_everything_else_goes_to_claude(tmp_path):
    replies = web.Replies(tmp_path / "r.json")
    out = web.handle("build a castle", "steve", lambda t: False, None, lambda t, p, r=None: "Built a castle.", replies,
                     background=lambda f: f())
    assert out["ok"] and not out["fast"]
    assert replies.items[-1]["state"] == "done" and replies.items[-1]["answer"] == "Built a castle."


def test_no_game_is_reported_not_raised(tmp_path):
    replies = web.Replies(tmp_path / "r.json")

    def boom(t, p):
        raise OSError("connection refused")
    out = web.handle("sheep", "steve", lambda t: True, boom, None, replies)
    assert not out["ok"] and replies.items[-1]["state"] == "failed"


def test_pairing_makes_a_code_once_and_writes_the_address(tmp_path):
    store = {}
    phone = tmp_path / "PHONE.txt"
    t1 = web.pairing(lambda: store.get("t"), lambda t: store.update(t=t), "192.0.2.5", 8765, phone)
    t2 = web.pairing(lambda: store.get("t"), lambda t: store.update(t=t), "192.0.2.5", 8765, phone)
    assert t1 == t2 and f"https://192.0.2.5:8765/?t={t1}" in phone.read_text()


def test_the_server_refuses_without_the_code_and_routes_with_it(tmp_path):
    replies = web.Replies(tmp_path / "r.json")
    route = lambda text, player, spoken: web.handle(text, player, lambda t: True, lambda t, p: ["ok"], None, replies)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler("secret", route, replies))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    try:
        assert b"Craft with Claude" in urllib.request.urlopen(base + "/").read()

        def say(token):
            req = urllib.request.Request(base + "/say", data=json.dumps({"text": "sheep", "player": "steve"}).encode(),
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
    web.handle("slash op somebody", "steve", lambda t: True, lambda t, p: ran.append(t) or ["done"],
               lambda t, p, r=None: asked.append(t) or "ok", replies, background=lambda f: f())
    assert ran == [] and asked == ["slash op somebody"]  # not run as a command; Claude decides



def test_each_request_is_for_the_gamertag_given(tmp_path):
    replies, did = web.Replies(tmp_path / "r.json"), []
    out = web.handle("sheep", "Alex", lambda t: True, lambda t, p: did.append(p) or ["ok"], None,
                     replies, online=lambda name: "." + name)  # a Bedrock player typed without the "."
    assert out["ok"] and did == [".Alex"] and replies.items[-1]["player"] == ".Alex"


def test_no_gamertag_or_offline_player_runs_nothing(tmp_path):
    replies, did = web.Replies(tmp_path / "r.json"), []
    run = lambda t, p: did.append(p) or ["ok"]
    assert "gamertag" in web.handle("sheep", "", lambda t: True, run, None, replies)["error"]
    assert not web.handle("sheep", "bad name!", lambda t: True, run, None, replies)["ok"]
    out = web.handle("sheep", "steve", lambda t: True, run, None, replies, online=lambda name: None)
    assert "isn't in the game" in out["error"] and did == [] and not replies.items


def test_claude_runs_as_the_player(tmp_path):
    seen = {}
    web.ask_claude("build a hut", "steve", tmp_path,
                   run=lambda *a, **k: seen.update(k) or type("R", (), {"stdout": "Built.", "stderr": ""})())
    assert seen["env"]["MC_PLAYER"] == "steve"



def test_hold_to_talk_turns_audio_into_a_request(tmp_path):
    replies, got = web.Replies(tmp_path / "r.json"), []
    route = lambda text, player, spoken: got.append((text, player)) or {"ok": True}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(
        "secret", route, replies, listen=lambda wav: {"text": "make it night" if wav == b"RIFF..." else "", "language": "english"}))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/listen", data=b"RIFF...", headers={
            "Content-Type": "audio/wav", "X-Token": "secret", "X-Player": "steve"})
        answer = json.load(urllib.request.urlopen(req))
        assert answer == {"ok": True, "heard": "make it night"} and got == [("make it night", "steve")]
    finally:
        srv.shutdown()


def test_unreadable_audio_is_not_called_a_missing_server(tmp_path):
    def listen(wav):
        raise urllib.error.HTTPError("http://whisper", 400, "Bad Request", {}, None)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler(
        "secret", lambda t, p, s: {"ok": True}, web.Replies(tmp_path / "r.json"), listen=listen))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/listen", data=b"RIFF", headers={
            "Content-Type": "audio/wav", "X-Token": "secret"})
        assert "Hold the button" in json.load(urllib.request.urlopen(req))["error"]
    finally:
        srv.shutdown()


def test_certificates_are_made_once_for_this_address(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("openssl"):
        return
    ca, cert, key = web.ensure_certs("192.0.2.5", tmp_path)
    first = cert.read_bytes()
    assert web.ensure_certs("192.0.2.5", tmp_path)[1].read_bytes() == first  # same address: kept
    text = subprocess.run(["openssl", "x509", "-in", str(cert), "-noout", "-text"], capture_output=True, text=True).stdout
    assert "IP Address:192.0.2.5" in text
    assert web.ensure_certs("192.0.2.9", tmp_path)[1].read_bytes() != first  # new address: remade


def test_claude_env_uses_the_sign_in(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    env = web.claude_env("Steve")
    assert "ANTHROPIC_API_KEY" not in env and env["MC_PLAYER"] == "Steve"


def test_a_quick_phrase_in_spanish_runs_from_whispers_english(tmp_path):
    replies, ran, told = web.Replies(tmp_path / "r.json"), [], []
    out = web.handle("ovejas", "steve", lambda t: t == "sheep", lambda t, p: ran.append(t) or ["3 sheep"], None,
                     replies, spoken={"text": "ovejas", "language": "spanish", "english": "sheep"},
                     tell=lambda p, line: told.append(line))
    assert out["fast"] and ran == ["sheep"] and told == ["Translated from Spanish: sheep"]
    assert replies.items[-1]["answer"].startswith("Translated from Spanish: sheep.")


def test_other_spanish_goes_to_claude_as_said(tmp_path):
    asked = []
    web.handle("construye una casa", "steve", lambda t: False, None, lambda t, p, r=None: asked.append(t) or "ok",
               web.Replies(tmp_path / "r.json"), background=lambda f: f(),
               spoken={"text": "construye una casa", "language": "spanish", "english": "build a house"})
    assert asked == ["(Spanish) construye una casa"]


def test_spanish_only_turns_back_english_speech(tmp_path):
    ran = []
    out = web.handle("make it night", "steve", lambda t: True, lambda t, p: ran.append(t) or ["night"], None,
                     web.Replies(tmp_path / "r.json"), spoken={"text": "make it night", "language": "english"},
                     only="spanish")
    assert not out["ok"] and "Spanish only" in out["error"] and ran == []


def test_spanish_only_still_runs_spanish_phrases_and_sends_typing_to_claude(tmp_path):
    ran, asked = [], []
    replies = web.Replies(tmp_path / "r.json")
    web.handle("que se haga de noche", "steve", lambda t: t == "night", lambda t, p: ran.append(t) or ["night"],
               None, replies, spoken={"text": "que se haga de noche", "language": "spanish", "english": "night"},
               only="spanish")
    web.handle("make it night", "steve", lambda t: True, lambda t, p: ran.append(t), lambda t, p, r=None: asked.append(t),
               replies, background=lambda f: f(), only="spanish")
    assert ran == ["night"] and asked == ["make it night"]


def test_with_no_internet_claude_is_not_queued(tmp_path):
    ran = []
    out = web.ask_claude("haz un castillo", "steve", tmp_path, run=lambda *a, **k: ran.append(a),
                         reachable=lambda: False)
    assert not ran and "internet" in out and "haz un castillo" in out


def test_rough_spanish_still_finds_the_quick_phrase():
    assert web.word_quick("Ovea fuego.") == "set them on fire"
    assert web.word_quick("Mas ovejas.") == "sheep"
    assert web.word_quick("Quatro ovejas.") == "sheep"
    assert web.word_quick("Hazlas gigantes") == "make them giant"
    assert web.word_quick("¡Qué se hagan de noche!") == "night"
    assert web.word_quick("Pon otra ahí") == "put another one there"
    assert web.word_quick("¡Ultra!") == "put another one there"
    assert web.word_quick("Construye una torre de piedra") == ""


def test_greek_words_find_quick_phrases():
    assert web.word_quick("Φέρε πρόβατα", "greek") == "sheep"
    assert web.word_quick("Κάνε τα γίγαντες") == "make them giant"
    assert web.word_quick("Κάψ' τα, φωτιά!") == "set them on fire"
    assert web.word_quick("Νύχτα") == "night"
    assert web.word_quick("Βάλε άλλο ένα εκεί") == "put another one there"


def test_hebrew_words_find_quick_phrases_through_joined_prefixes():
    assert web.word_quick("תביא כבשים", "hebrew") == "sheep"
    assert web.word_quick("הכבשים") == "sheep"  # "the sheep": ה joined to the word
    assert web.word_quick("אש") == "set them on fire"
    assert web.word_quick("תעשה שיהיה לילה") == "night"
    assert web.word_quick("ובלילה", "he") == "night"  # "and at night": two prefixes


def test_a_plain_request_in_any_of_these_languages_is_not_a_quick_phrase():
    assert web.word_quick("Construye una torre de piedra") == ""
    assert web.word_quick("Χτίσε ένα σπίτι") == ""
    assert web.word_quick("תבנה בית") == ""


def test_a_request_to_make_something_is_not_taken_for_a_quick_word_in_it():
    # "gigante" alone is "make them giant", but here it describes what to build
    assert web.word_quick("crear un caballo gigante disendado por frank gehry", "spanish") == ""
    assert web.word_quick("Crear un caballo gigante diseñado por Frank Gehry") == ""
    assert web.word_quick("Haz una oveja gigante") == ""
    assert web.word_quick("Φτιάξε ένα γιγάντιο άλογο") == ""
    assert web.word_quick("una torre gigante con muchas ovejas alrededor del castillo") == ""  # long: a request
    assert web.word_quick("Hazlas gigantes") == "make them giant"  # short commands still work
    assert web.word_quick("¡Qué se hagan de noche!") == "night"


def test_the_phone_language_tells_whisper_what_to_hear(monkeypatch):
    monkeypatch.delenv("CRAFT_SPEECH_LANGUAGE", raising=False)
    assert web.speech_language("es-ES") == "es"
    assert web.speech_language("es-419,es;q=0.9,en;q=0.8") == "es"
    assert web.speech_language("el") == "el"
    assert web.speech_language("en-US") == "auto"  # an English phone still guesses
    assert web.speech_language("") == "auto"
    assert web.speech_language("<script>") == "auto"
    monkeypatch.setenv("CRAFT_SPEECH_LANGUAGE", "he")
    assert web.speech_language("es-ES") == "he"  # the computer-wide setting wins


def test_the_language_picked_on_the_page_comes_first(monkeypatch):
    monkeypatch.setenv("CRAFT_SPEECH_LANGUAGE", "he")
    assert web.speech_language("es-ES", "fr") == "fr"
    assert web.speech_language("es-ES", "en") == "en"  # English picked: no guessing
    assert web.speech_language("es-ES", "auto") == "auto"  # "any language": whisper guesses
    assert web.speech_language("es-ES", "") == "he"  # nothing picked: the computer's setting
    assert web.speech_language("es-ES", "x\"; rm") == "he"  # not a language code: ignored


def test_the_home_page_shows_the_qr_code_needs_no_pairing_and_refuses_other_sites(tmp_path):
    import http.client
    import threading
    from http.server import ThreadingHTTPServer
    qr = tmp_path / "PHONE.png"
    qr.write_bytes(b"PNGDATA")
    said = []
    route = lambda t, p, s: said.append((t, p)) or {"ok": True}
    srv = ThreadingHTTPServer(("127.0.0.1", 0), web.make_handler("secret", route, web.Replies(tmp_path / "r.json"),
                                                                  home=True, qr=qr))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]

    def req(method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", port)
        c.request(method, path, body=body, headers={"Host": f"localhost:{port}", **(headers or {})})
        r = c.getresponse()
        return r.status, r.read()
    try:
        status, page = req("GET", "/")
        assert status == 200 and b'src="/qr.png"' in page and b"tok='local'" in page
        assert req("GET", "/qr.png") == (200, b"PNGDATA")
        status, _ = req("POST", "/say", b'{"text": "make it night", "player": "steve"}',
                        {"Content-Type": "application/json", "Origin": f"http://localhost:{port}"})
        assert status == 200 and said == [("make it night", "steve")]
        # another website, or a rebound host name, is refused
        status, _ = req("POST", "/say", b'{"text": "x", "player": "steve"}', {"Origin": "https://evil.example"})
        assert status == 403
        status, _ = req("GET", "/", headers={"Host": "evil.example"})
        assert status == 403
        assert len(said) == 1
    finally:
        srv.shutdown()


def test_the_phone_page_still_needs_pairing_and_has_no_qr(tmp_path):
    assert "qr.png" not in web.PAGE
    assert "qr.png" in web.home_page()


def test_players_online_is_empty_when_the_server_is_down(monkeypatch):
    from bridge import common, web

    def down():
        raise OSError("refused")
    monkeypatch.setattr(common, "connect", down)
    assert web.players_online() == []
