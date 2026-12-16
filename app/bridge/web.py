"""`bridge web`: a page on the home network for speaking requests from a phone.

Hold the button and speak: the audio is turned into text on this computer
(whisper.cpp). A known phrase runs at once through the fast path, with no
internet; anything else is one headless Claude Code run (`claude -p`).

The microphone needs HTTPS, so the page uses a certificate authority made on
this computer, which the phone trusts once. Every request needs the pairing
code (WEB_TOKEN in app/.env; the address with it is written to app/PHONE.txt,
never printed) and a gamertag of a player in the game. The page can send fast
phrases and requests to Claude, never raw server commands.
"""

from __future__ import annotations

import difflib
import fcntl
import hmac
import json
import os
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
import time
import unicodedata
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = 8765
HOME_PORT = 8766  # CRAFT_HOME_PORT: the home page, on this computer only (http://localhost:8766)
PLAYER = re.compile(r"\.?[A-Za-z0-9_]{1,32}")  # Java names, and Bedrock names with their "."
SLASH = re.compile(r"^\s*(?:forward )?slash\b", re.IGNORECASE)
PHONE = Path("PHONE.txt")  # the page's address with the code, for the person to open
REPLIES = Path("out/web-replies.json")
STEPS = Path("out/web-steps.json")  # reply id -> its steps, written by the run working on it
MAX_STEPS = 12  # steps kept per reply
MAX_TEXT = 500
KEEP = 30  # replies kept for the page
CERTS = Path("out/web")  # the certificate authority and certificate made on this computer
WHISPER = "http://127.0.0.1:8178/inference"  # whisper.cpp's server, started by `bridge web`
MAX_AUDIO = 8 * 1024 * 1024


def clean_text(text: str) -> str:
    """One line of plain text, no control characters, at most MAX_TEXT long."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(text))
    return " ".join(text.split())[:MAX_TEXT]


def token_ok(given: str | None, token: str) -> bool:
    return bool(token) and bool(given) and hmac.compare_digest(given.encode(), token.encode())


class Replies:
    """The latest requests and their answers, shared with the page."""

    def __init__(self, path: Path = REPLIES):
        self.path, self.lock = path, threading.Lock()
        try:
            self.items = json.loads(path.read_text())
        except (OSError, ValueError):
            self.items = []

    def add(self, text: str, state: str, answer: str = "", player: str = "") -> int:
        with self.lock:
            rid = (self.items[-1]["id"] + 1) if self.items else 1
            self.items.append({"id": rid, "text": text, "player": player, "state": state,
                               "answer": answer, "at": time.time()})
            self.items = self.items[-KEEP:]
            self._save()
            return rid

    def update(self, rid: int, state: str, answer: str) -> None:
        with self.lock:
            for item in self.items:
                if item["id"] == rid:
                    item.update(state=state, answer=answer)
            self._save()

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(exist_ok=True)
            self.path.write_text(json.dumps(self.items))
        except OSError:
            pass

    def view(self, steps: Path = STEPS) -> list[dict]:
        """The replies for the page, each with the steps its run has taken so far."""
        done = read_steps(steps)
        with self.lock:
            return [{**item, "steps": done.get(str(item["id"]), [])} for item in self.items]


def read_steps(path: Path = STEPS) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def add_step(rid: int, step: str, path: Path = STEPS) -> None:
    """Add a step to a reply's card. Called by the bridge in the run working on that
    reply (another process than the page's), so the steps are a file of their own,
    changed under a lock; the page's own replies file is never written from outside."""
    step = clean_text(step)[:120]
    if not step:
        return
    path.parent.mkdir(exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        steps = read_steps(path)
        kept = steps.get(str(rid), [])
        if kept[-1:] != [step]:
            steps[str(rid)] = (kept + [step])[-MAX_STEPS:]
        newest = sorted(steps, key=int)[-KEEP:]  # only replies the page still shows
        path.write_text(json.dumps({k: steps[k] for k in newest}))


def claude_env(player: str, reply: int | None = None) -> dict:
    """The environment for a phone request: "me" is this player, and Claude Code uses its own
    sign-in, not an ANTHROPIC_API_KEY that happens to be in the shell this page was started from.
    With `reply`, the run has a status of its own (CRAFT_RUN_ID) and writes its steps to that
    reply's card (CRAFT_REPLY_ID)."""
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CRAFT_RUN_ID", "CRAFT_REPLY_ID")}
    env["MC_PLAYER"] = player
    if reply is not None:
        env.update(CRAFT_REPLY_ID=str(reply), CRAFT_RUN_ID=f"phone{reply}")
    return env


def claude_reachable(host: str = "api.anthropic.com", timeout: float = 1.5) -> bool:
    """With no internet this fails at once, so the page answers now instead of queueing."""
    try:
        socket.create_connection((host, 443), timeout=timeout).close()
        return True
    except OSError:
        return False


def ask_claude(text: str, player: str, root: Path, run=subprocess.run, reachable=claude_reachable,
               reply: int | None = None) -> str:
    """One headless Claude Code run in the project for this player. The prompt goes in on
    stdin, so text such as "update" or "--help" is never read as a command or an option."""
    if not reachable():
        return ("Not a quick phrase, and Claude needs the internet, which isn't there. "
                "Try again (it heard: \"" + text[:120] + "\"), or say it in English.")
    try:
        out = run(["claude", "-p"], input=text, cwd=root, capture_output=True, text=True, timeout=3600,
                  env=claude_env(player, reply))
    except FileNotFoundError:
        return "Claude Code isn't installed on this computer."
    except subprocess.TimeoutExpired:
        return "That took over an hour and was stopped."
    answer = (out.stdout or "").strip() or (out.stderr or "").strip()
    return answer[-1500:] or "Done."


# Words that pick a quick phrase when whisper's English misses, per language, tried in
# this order (actions before animals, so "ovejas gigantes" makes them giant). Accents,
# Hebrew vowel marks and Greek final sigma are ignored, and near-misses of four letters
# or more count: "ovea" is "oveja", "fego" is "fuego".
WORDS = {
    "es": [
        (("deshacer", "deshaz"), "undo"),
        (("otra", "otro", "copia", "ultra", "utra"), "put another one there"),  # "otra" is often heard as "ultra"
        (("explotar", "explota", "exploten", "explosion", "revienta"), "blow them up"),
        (("fuego", "quemar", "quema", "prende", "prendeles", "incendia"), "set them on fire"),
        (("gigante", "gigantes", "grandes", "enormes"), "make them giant"),
        (("pequenas", "pequenos", "chiquitas", "chiquitos", "diminutas"), "make them tiny"),
        (("noche",), "night"),
        (("dia",), "day"),
        (("llueva", "lluvia", "llover"), "make it rain"),
        (("rayo", "relampago", "trueno"), "lightning"),
        (("oveja", "ovejas"), "sheep"),
        (("cerdo", "cerdos", "chancho", "chanchos"), "pigs"),
        (("vaca", "vacas"), "cows"),
        (("arana", "aranas"), "spiders"),
        (("gallina", "gallinas", "pollo", "pollos"), "chickens"),
    ],
    "el": [
        (("αναιρεση", "ακυρωση", "ακυρο"), "undo"),
        (("αλλο", "αλλη", "αντιγραφο"), "put another one there"),
        (("εκρηξη", "ανατιναξε", "ανατιναξη", "σκασε"), "blow them up"),
        (("φωτια", "καψε", "καψτα", "καψου"), "set them on fire"),
        (("γιγαντες", "γιγαντια", "γιγαντιο", "τεραστια", "τεραστιο"), "make them giant"),
        (("μικρα", "μικροσκοπικα", "μικροι"), "make them tiny"),
        (("νυχτα",), "night"),
        (("μερα", "ημερα"), "day"),
        (("βροχη", "βρεξε"), "make it rain"),
        (("κεραυνος", "κεραυνο", "αστραπη"), "lightning"),
        (("προβατα", "προβατο"), "sheep"),
        (("γουρουνια", "γουρουνι"), "pigs"),
        (("αγελαδες", "αγελαδα"), "cows"),
        (("αραχνες", "αραχνη"), "spiders"),
        (("κοτες", "κοτα"), "chickens"),
    ],
    "he": [
        (("בטל", "ביטול", "תבטל"), "undo"),
        (("עוד", "אחר", "אחרת"), "put another one there"),
        (("פיצוץ", "פוצץ", "תפוצץ", "תפוצצו"), "blow them up"),
        (("אש", "שרוף", "תשרוף", "שריפה"), "set them on fire"),
        (("ענק", "ענקים", "ענקיים", "ענקיות"), "make them giant"),
        (("קטנים", "קטנות", "קטנטנים"), "make them tiny"),
        (("לילה",), "night"),
        (("יום",), "day"),
        (("גשם",), "make it rain"),
        (("ברק", "ברקים"), "lightning"),
        (("כבש", "כבשים", "כבשה"), "sheep"),
        (("חזיר", "חזירים"), "pigs"),
        (("פרה", "פרות"), "cows"),
        (("עכביש", "עכבישים"), "spiders"),
        (("תרנגולת", "תרנגולות"), "chickens"),
    ],
}
HEBREW_PREFIXES = "הולבשכמ"  # "the", "and", "to", "in"... written joined to the next word
# A request to make something ("crear un caballo gigante...") is a build for Claude, even when
# one of its words ("gigante") is also a quick phrase. These words, a "make a/an" pair, or more
# than QUICK_MAX_WORDS words mean it is not a quick phrase.
BUILD_WORDS = {"crear", "crea", "creame", "creen", "construye", "construyeme", "construir", "construyan", "disena",
               "disename", "disenado", "disenada", "disenados", "disenadas", "edifica", "dibuja",
               "φτιαξε", "φτιαξτε", "χτισε", "χτιστε", "δημιουργησε", "σχεδιασε", "σχεδιασμενο", "σχεδιασμενη",
               "בנה", "תבנה", "תבני", "צור", "תצור", "תיצור", "עצב", "תעצב"}
MAKE_A = {("haz", "un"), ("haz", "una"), ("hazme", "un"), ("hazme", "una"), ("pon", "un"), ("pon", "una"),
          ("κανε", "ενα"), ("κανε", "μια")}
QUICK_MAX_WORDS = 6


def plain(text: str) -> str:
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return text.replace("ς", "σ")


def word_quick(text: str, language: str = "") -> str:
    """The quick phrase a rough transcript most likely means, or ''. The given
    language's words are tried first, then every other language's."""
    words = re.findall(r"\w+", plain(text))
    if (len(words) > QUICK_MAX_WORDS or any(w in BUILD_WORDS for w in words)
            or any(pair in MAKE_A for pair in zip(words, words[1:]))):
        return ""  # a request to build something: Claude's
    language = {"spanish": "es", "greek": "el", "hebrew": "he"}.get(language.lower(), language.lower())
    order = [language] if language in WORDS else []
    order += [code for code in WORDS if code not in order]
    for code in order:
        for keys, phrase in WORDS[code]:
            keys = [plain(k) for k in keys]
            for w in words:
                forms = [w] + ([w[1:], w[2:]] if code == "he" and w[:1] in HEBREW_PREFIXES else [])
                for f in forms:
                    if len(f) >= 2 and f in keys:
                        return phrase
                    if len(f) >= 4 and difflib.get_close_matches(f, keys, n=1, cutoff=0.8):
                        return phrase
    return ""


def handle(text: str, player: str, fast_match, fast_run, claude, replies: Replies,
           online=lambda name: name, spoken: dict | None = None, tell=lambda player, line: None, only: str = "",
           background=lambda f: threading.Thread(target=f, daemon=True).start()) -> dict:
    """Route one request for a player: a known phrase runs now, anything else goes to Claude.
    `online` returns the player's name as the game knows it, or None if they aren't in the game.
    `spoken` is what whisper heard: for another language, its English is tried as a known phrase,
    and Claude gets the words as said, marked with the language. With `only` set (a language being
    learned), speech in another language is turned back, and typed requests go to Claude to judge."""
    text, player = clean_text(text), clean_text(player).strip()
    if not PLAYER.fullmatch(player):
        return {"ok": False, "error": "Enter your gamertag first."}
    if not text:
        return {"ok": False, "error": "Say something first."}
    name = online(player)
    if not name:
        return {"ok": False, "error": f"{player} isn't in the game right now."}
    player = name
    language = ((spoken or {}).get("language") or "english").capitalize()
    if only and spoken and language.lower() != only:
        return {"ok": False, "error": f"{only.capitalize()} only: say it in {only.capitalize()}."}
    phrase = (spoken or {}).get("english", "") if language != "English" else text
    if only and not spoken:
        phrase = ""  # typed: Claude judges the language
    if not (phrase and fast_match(phrase)) and not only:
        # whisper's English missed, or it took the Spanish for another language: try the words
        phrase = word_quick(text, (spoken or {}).get("language", "")) or phrase
    if phrase and fast_match(phrase) and not SLASH.match(phrase):  # raw server commands only at the computer
        try:
            done = fast_run(phrase, player)
        except Exception as e:  # no server: say so on the page
            rid = replies.add(text, "failed", f"Couldn't reach the game: {e}"[:300], player)
            return {"ok": False, "id": rid, "error": "Couldn't reach the game."}
        if done:
            note = "; ".join(done)
            if language != "English":
                note = f"Translated from {language}: {phrase}. {note}"
                tell(player, f"Translated from {language}: {phrase}")
            rid = replies.add(text, "done", note, player)
            return {"ok": True, "id": rid, "fast": True}
    rid = replies.add(text, "working", "", player)
    prompt = text if language == "English" else f"({language}) {text}"

    def go():
        replies.update(rid, "done", claude(prompt, player, rid))
    background(go)
    return {"ok": True, "id": rid, "fast": False}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>Craft with Claude</title>
<meta name="theme-color" content="#0a0e24">
<style>
/* A night sky over the world: the talk button is a glowing beacon block whose beam rises into the sky,
   and turns hot pink while it listens. System fonts only: the page must work with no internet. */
:root{color-scheme:dark;--ink:#f4f2ff;--mute:#aab1d9;--glass:rgba(255,255,255,.07);--glass2:rgba(255,255,255,.12);--line:rgba(255,255,255,.16);
 --cyan:#5ef2ff;--teal:#1fb5c9;--deep:#0b4a66;--pink:#ff4f8b;--hot:#ffb36b;--ok:#6dffa8;--bad:#ff6b7d;--gold:#ffd66b}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
[hidden]{display:none!important}
html{background:#070a1c}
body{margin:0 auto;max-width:560px;min-height:100dvh;padding:max(16px,env(safe-area-inset-top)) 16px 40px;color:var(--ink);
 --font:ui-rounded,"SF Pro Rounded",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font:17px/1.45 var(--font);position:relative;overflow-x:hidden}
body::before{content:"";position:fixed;inset:0;z-index:-2;
 background:radial-gradient(1.5px 1.5px at 12% 18%,#fff9 50%,transparent),radial-gradient(1px 1px at 78% 12%,#fff8 50%,transparent),
 radial-gradient(1.5px 1.5px at 64% 30%,#fff7 50%,transparent),radial-gradient(1px 1px at 30% 8%,#fffa 50%,transparent),
 radial-gradient(1px 1px at 88% 40%,#fff6 50%,transparent),radial-gradient(1.5px 1.5px at 8% 46%,#fff6 50%,transparent),
 radial-gradient(1px 1px at 46% 22%,#fff8 50%,transparent),radial-gradient(1px 1px at 22% 34%,#fff5 50%,transparent),
 radial-gradient(120% 55% at 50% 108%,#ff7a3d66,transparent 62%),radial-gradient(90% 60% at 50% 30%,#2b2f86aa,transparent 70%),
 linear-gradient(#060918,#111641 55%,#3b2252)}
body::after{content:"";position:fixed;left:-10%;right:-10%;bottom:-2px;height:90px;z-index:-1;opacity:.9;
 background:linear-gradient(#1c2a1f,#0c120d);clip-path:polygon(0 60%,6% 60%,6% 40%,14% 40%,14% 55%,22% 55%,22% 30%,30% 30%,30% 50%,40% 50%,40% 35%,48% 35%,48% 58%,58% 58%,58% 25%,66% 25%,66% 45%,76% 45%,76% 32%,86% 32%,86% 52%,94% 52%,94% 38%,100% 38%,100% 100%,0 100%)}
h1{margin:4px 0 2px;font-size:30px;line-height:1.05;font-weight:900;letter-spacing:-.02em;text-align:center;
 background:linear-gradient(90deg,var(--cyan),#c9b8ff 50%,var(--hot));-webkit-background-clip:text;background-clip:text;color:transparent;
 filter:drop-shadow(0 2px 12px #5ef2ff44)}
.note{font-size:14px;color:var(--mute);margin:0}
#who{text-align:center;margin:6px auto 4px;width:fit-content;max-width:100%;padding:8px 14px;border-radius:999px;background:var(--glass);border:1px solid var(--line);backdrop-filter:blur(8px)}
#who b{color:var(--ink)}
#who a,.note a{color:var(--cyan);font-weight:700;text-decoration:none;padding:4px 2px}
#talk{position:relative;display:grid;place-items:center;width:min(80vw,360px);aspect-ratio:1;margin:clamp(34px,9vh,80px) auto 26px;border:0;border-radius:24%;
 color:#032b3a;font:900 clamp(26px,7.5vw,34px)/1.1 var(--font);letter-spacing:-.01em;cursor:pointer;
 background:repeating-linear-gradient(0deg,#ffffff10 0 2px,transparent 2px 25%),repeating-linear-gradient(90deg,#ffffff10 0 2px,transparent 2px 25%),
  radial-gradient(circle at 32% 26%,#e6fffd,var(--cyan) 30%,var(--teal) 62%,var(--deep));
 box-shadow:inset 0 10px 0 #ffffff55,inset 0 -16px 0 #00000038,inset 10px 0 0 #ffffff22,inset -10px 0 0 #00000022,
  0 16px 0 #07324a,0 16px 0 2px #04202f,0 30px 60px #000a,0 0 70px #5ef2ff66;
 transition:transform .12s ease,box-shadow .12s ease,background .2s ease;
 touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none;text-shadow:0 1px 0 #ffffff88;isolation:isolate}
#talk::before{content:"";position:absolute;left:50%;bottom:55%;width:34%;height:120vh;transform:translateX(-50%);z-index:-1;pointer-events:none;
 background:linear-gradient(to top,#5ef2ffcc,#5ef2ff33 40%,transparent 80%);filter:blur(6px);border-radius:40%;opacity:.75;transition:opacity .2s,background .2s}
#talk::after{content:"";position:absolute;inset:-14px;border-radius:30%;border:3px solid #5ef2ff55;pointer-events:none;opacity:0}
#talk:active{transform:translateY(8px)}
#talk.on{color:#3b0016;transform:translateY(8px) scale(1.03);
 background:repeating-linear-gradient(0deg,#ffffff12 0 2px,transparent 2px 25%),repeating-linear-gradient(90deg,#ffffff12 0 2px,transparent 2px 25%),
  radial-gradient(circle at 32% 26%,#fff0f6,var(--pink) 34%,#c2185b 66%,#5a0a2c);
 box-shadow:inset 0 10px 0 #ffffff55,inset 0 -16px 0 #00000038,0 8px 0 #4a0722,0 20px 50px #000a,0 0 90px #ff4f8bbb;animation:pulse .9s ease-in-out infinite}
#talk.on::before{opacity:1;background:linear-gradient(to top,#ff4f8bee,#ffb36b55 45%,transparent 85%)}
#talk.on::after{border-color:#ff4f8b99;animation:ring 1.1s ease-out infinite}
#talk:disabled{cursor:wait;color:#2c2400;background:radial-gradient(circle at 32% 26%,#fffbe8,var(--gold) 36%,#c99a1d 68%,#5c4205);
 box-shadow:inset 0 10px 0 #ffffff55,inset 0 -16px 0 #00000038,0 16px 0 #4a3505,0 30px 60px #000a,0 0 70px #ffd66b88;animation:think 1.2s linear infinite}
#talk:disabled::before{opacity:1;background:linear-gradient(to top,#ffd66bdd,#ffd66b33 45%,transparent 85%)}
#talk:focus-visible{outline:4px solid #fff;outline-offset:8px}
@keyframes pulse{50%{box-shadow:inset 0 10px 0 #ffffff55,inset 0 -16px 0 #00000038,0 8px 0 #4a0722,0 20px 50px #000a,0 0 130px #ff4f8bff}}
@keyframes ring{from{opacity:.9;transform:scale(.96)}to{opacity:0;transform:scale(1.25)}}
@keyframes think{50%{filter:brightness(1.15)}}
.tag{text-align:center;margin:0 0 8px;font-size:16px;color:#cfd3ee}
#talk.wait{cursor:default;color:#1b1f3a;animation:none;filter:none;font-size:clamp(20px,5.5vw,26px);
 background:radial-gradient(circle at 32% 26%,#f1f3ff,#a9b1d6 40%,#66709a 72%,#2c3254);
 box-shadow:inset 0 10px 0 #ffffff44,inset 0 -16px 0 #00000030,0 16px 0 #1d2340,0 30px 60px #000a}
#talk.wait::before{opacity:.25;background:linear-gradient(to top,#c9d0ffaa,transparent 70%)}
.more{margin:18px auto 0;text-align:center}
.more summary{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:8px 18px;border-radius:999px;cursor:pointer;
 list-style:none;color:var(--cyan);font-weight:800;background:var(--glass);border:1px solid var(--line)}
.more summary::-webkit-details-marker{display:none}
.more summary::after{content:"";width:8px;height:8px;border-right:2px solid currentColor;border-bottom:2px solid currentColor;transform:rotate(45deg) translateY(-2px);transition:transform .2s}
.more[open] summary::after{transform:rotate(-135deg) translateY(-2px)}
.tray{text-align:left;margin-top:12px;padding:16px 18px;border-radius:18px;background:rgba(16,20,52,.82);border:1px solid var(--line);
 animation:drop .25s ease-out;color:#dfe2f6;font-size:15.5px}
.tray p{margin:0 0 10px}.try{font-weight:800;color:var(--ink)!important;margin-bottom:6px!important}
.ex{display:grid;gap:8px;margin:0 0 12px}
.ex button{text-align:left;min-height:44px;padding:10px 14px;border-radius:14px;border:1px solid #5ef2ff55;background:#5ef2ff14;color:var(--ink);font:600 15.5px var(--font);cursor:pointer}
.ex button:active{background:#5ef2ff33}
.tray .lang{justify-content:flex-start;margin:4px 0 0}
@keyframes drop{from{opacity:0;transform:translateY(-6px)}}
.lang{display:flex;justify-content:center;align-items:center;gap:8px;flex-wrap:wrap;font-size:15px;color:var(--mute);margin:0 0 10px}
.lang select{font:600 16px var(--font);padding:10px 38px 10px 14px;border-radius:999px;border:1px solid var(--line);color:var(--ink);min-height:44px;appearance:none;-webkit-appearance:none;
 background:var(--glass) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1l5 5 5-5' fill='none' stroke='%235ef2ff' stroke-width='2'/%3E%3C/svg%3E") no-repeat right 14px center}
.lang select option{color:#111;background:#fff}
#heard{text-align:center;min-height:28px;font-weight:800;font-size:19px;margin:4px 0 6px;color:#fff;text-shadow:0 0 18px #5ef2ff88}
#err{color:var(--bad);min-height:22px;font-size:15px;text-align:center;font-weight:600}
form{display:flex;gap:8px;margin:8px 0 18px}
input{flex:1;min-width:0;font:17px var(--font);padding:13px 16px;border-radius:16px;border:1px solid var(--line);background:var(--glass);color:var(--ink);backdrop-filter:blur(8px)}
input::placeholder{color:#8d94bf}
input:focus{outline:none;border-color:var(--cyan);box-shadow:0 0 0 3px #5ef2ff33}
form button{min-width:84px;min-height:48px;font:800 17px var(--font);border:0;border-radius:16px;color:#032b3a;cursor:pointer;
 background:linear-gradient(var(--cyan),var(--teal));box-shadow:inset 0 3px 0 #ffffff66,0 5px 0 #07324a}
form button:active{transform:translateY(4px);box-shadow:inset 0 3px 0 #ffffff66,0 1px 0 #07324a}
ul{list-style:none;padding:0;margin:0;display:grid;gap:10px}
li{position:relative;background:rgba(16,20,52,.78);border:1px solid var(--line);border-radius:18px;padding:12px 14px 12px 18px;backdrop-filter:blur(10px);overflow:hidden}
li::before{content:"";position:absolute;left:0;top:0;bottom:0;width:5px;background:var(--mute)}
li:has(.state.done)::before{background:var(--ok)}li:has(.state.failed)::before{background:var(--bad)}li:has(.state.working)::before{background:var(--gold)}
.said{font-weight:700}.said .note{font-weight:400}
.ans{color:#cfd3ee;margin-top:6px;white-space:pre-wrap;font-size:15.5px}
.steps{margin:6px 0 0;font-size:13.5px;color:var(--mute)}
.step{position:relative;padding-left:14px}.step::before{content:"";position:absolute;left:2px;top:.6em;width:6px;height:6px;border-radius:2px;background:var(--line)}
.step.now{color:var(--gold);font-weight:700}.step.now::before{background:var(--gold);box-shadow:0 0 8px var(--gold)}
.state{float:right;margin:0 0 4px 10px;font-size:12px;font-weight:800;padding:3px 10px;border-radius:999px;background:var(--glass2);color:var(--mute)}
.state.done{color:#062b16;background:var(--ok)}.state.failed{color:#3a0009;background:var(--bad)}
.state.working{color:#2c2400;background:linear-gradient(90deg,var(--gold),#fff3c4,var(--gold));background-size:200% 100%;animation:shine 1.4s linear infinite}
@keyframes shine{to{background-position:-200% 0}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>
<h1>Craft with Claude</h1>
<p class="tag">Say it. Claude builds it.</p>
<details class="more" id="menu"><summary>Player, language and help</summary><div class="tray">
<form id="g"><label class="lang" id="online" hidden>Playing as <select id="ps"></select></label><input id="p" placeholder="Your Minecraft name" autocomplete="nickname" autocapitalize="off" spellcheck="false"><button>Save</button></form>
<label class="lang">I'm speaking <select id="lang"><option value="">The phone's language</option><option value="auto">Any language (guess)</option><option value="en">English</option><option value="es">Español</option><option value="fr">Français</option><option value="de">Deutsch</option><option value="it">Italiano</option><option value="pt">Português</option><option value="nl">Nederlands</option><option value="el">Ελληνικά</option><option value="he">עברית</option><option value="ar">العربية</option><option value="hi">हिन्दी</option><option value="ja">日本語</option><option value="ko">한국어</option><option value="zh">中文</option><option value="pl">Polski</option><option value="ru">Русский</option><option value="uk">Українська</option><option value="tr">Türkçe</option><option value="sv">Svenska</option><option value="fi">Suomi</option></select></label>
<p>Describe anything and Claude builds it in your Minecraft world while you watch: a house, a castle, a giant statue, a painting on a wall. It picks expert builders modelled on real architects, artists and Minecraft builders.</p>
<p>Use your Minecraft name (gamertag), and be in the game when you ask. Hold the button while you talk, or type.</p>
<p class="try">Try saying</p>
<div class="ex"><button type="button" data-say="Sheep">Sheep</button><button type="button" data-say="Make them bigger">Make them bigger</button><button type="button" data-say="Light them on fire">Light them on fire</button><button type="button" data-say="Blow them up">Blow them up</button><button type="button" data-say="Make a house by Frank Lloyd Wright">Make a house by Frank Lloyd Wright</button></div>
<p>Try them in order: the first four happen at once, the house takes a few minutes. Speak in any language.</p>
</div></details>
<p class="note" id="who"></p>
<button id="talk" type="button">Hold to talk</button>
<div id="heard"></div>
<div id="err"></div>
<form id="f"><input id="t" dir="auto" placeholder="Or type here" enterkeyhint="send"><button>Send</button></form>
<ul id="list"></ul>
<script>
{
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const q=new URLSearchParams(location.search);let tok=q.get('t'),player='';
let speech='';
try{if(tok)localStorage.setItem('cwc-token',tok);else tok=localStorage.getItem('cwc-token');player=localStorage.getItem('cwc-player')||'';speech=localStorage.getItem('cwc-speech')||''}catch(e){}
$('lang').value=speech;if($('lang').value!==speech){speech='';$('lang').value=''}
$('lang').addEventListener('change',()=>{speech=$('lang').value;try{localStorage.setItem('cwc-speech',speech)}catch(e){}});
if(q.get('t'))history.replaceState(null,'',location.pathname);
if(!tok)$('err').textContent='Open the address in app/PHONE.txt once on this phone to pair it.';
let talkLabel='Hold to talk';
function who(){$('f').hidden=!player;$('talk').disabled=!player;$('talk').classList.toggle('wait',!player);
 $('talk').textContent=player?talkLabel:'Choose your player in the menu above';
 $('who').hidden=!player;
 $('who').innerHTML=player?`Playing as <b>${esc(player)}</b>`:'';
 if(!player)$('menu').open=true;
 online()}
function pick(name){player=name;try{localStorage.setItem('cwc-player',player)}catch(e){}$('menu').open=false;who()}
async function online(){const box=$('online'),sel=$('ps');
 const typed=on=>{box.hidden=!on;$('p').hidden=on};
 try{const r=await fetch('/players',{headers:{'X-Token':tok||''}});const j=await r.json();const ps=j.players||[];
  if(!ps.length){typed(false);return}
  sel.innerHTML=ps.map(n=>`<option${n===player?' selected':''}>${esc(n)}</option>`).join('');typed(true);
 }catch(e){typed(false)}}
$('g').addEventListener('submit',e=>{e.preventDefault();const n=$('online').hidden?$('p').value.trim():$('ps').value;if(n)pick(n)});
who();
const micOK=window.isSecureContext&&navigator.mediaDevices&&navigator.mediaDevices.getUserMedia;
if(!micOK){talkLabel='Set up the microphone';if(player)$('talk').textContent=talkLabel;$('talk').onclick=()=>{location.href='/setup'}}
async function post(path,body,type){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':type,'X-Token':tok||'','X-Player':player,'X-Language':(navigator.languages&&navigator.languages[0])||navigator.language||'','X-Speech-Language':speech},body});
 return r.json()}
async function sendText(text){text=text.trim();if(!text)return;$('err').textContent='';
 try{const j=await post('/say',JSON.stringify({text,player}),'application/json');if(!j.ok)$('err').textContent=j.error||'Not sent.';else $('t').value=''}
 catch(e){$('err').textContent="Can't reach the computer. Is it on the same Wi-Fi?"}
 poll()}
$('f').addEventListener('submit',e=>{e.preventDefault();sendText($('t').value)});
document.querySelectorAll('.ex button').forEach(b=>b.addEventListener('click',()=>{$('t').value=b.dataset.say;(player?$('t'):$('p')).focus()}));
// Hold to talk: record while held, send when let go.
let ctx,stream,src,proc,chunks=[],began=0,rec=false;
// Phones only start audio inside the touch itself, so the audio is created and resumed before
// anything is awaited. The microphone stays open between presses; if the phone has taken it
// away (keyboard dictation, a call, the screen locking), it is opened again.
async function openMic(){
 if(stream)stream.getTracks().forEach(t=>t.stop());if(src)src.disconnect();
 stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
 src=ctx.createMediaStreamSource(stream);
 if(!proc){proc=ctx.createScriptProcessor(4096,1,1);
  proc.onaudioprocess=ev=>{if(rec)chunks.push(new Float32Array(ev.inputBuffer.getChannelData(0)))};
  proc.connect(ctx.destination)}
 src.connect(proc)}
const live=()=>stream&&stream.getAudioTracks().some(t=>t.readyState==='live'&&!t.muted);
async function down(e){if(!micOK||rec)return;e.preventDefault();rec=true;began=Date.now();chunks=[];
 try{e.target.setPointerCapture(e.pointerId)}catch(x){}
 if(!ctx)ctx=new (window.AudioContext||window.webkitAudioContext)();
 const resumed=ctx.resume();
 $('talk').classList.add('on');$('talk').textContent='Listening…';$('heard').textContent='';$('err').textContent='';
 try{if(!live())await openMic();await resumed}
 catch(err){rec=false;reset();$('err').textContent='The microphone is blocked: allow it for this page.'}}
async function up(e){if(!rec)return;e.preventDefault();rec=false;
 if(Date.now()-began<400){reset();$('err').textContent='Hold the button down while you talk.';return}
 if(!chunks.length){reset();const tr=stream&&stream.getAudioTracks()[0];
  $('err').textContent='No sound reached the page (audio '+(ctx?ctx.state:'none')+', microphone '+(tr?tr.readyState+(tr.muted?' muted':''):'none')+'). Try again.';stream&&stream.getTracks().forEach(t=>t.stop());stream=null;return}
 $('talk').textContent='Sending…';$('talk').disabled=true;
 try{const j=await post('/listen',wav(chunks,ctx.sampleRate),'audio/wav');
  $('heard').textContent=j.heard?'“'+j.heard+'”':'';if(!j.ok)$('err').textContent=j.error||'Not sent.'}
 catch(x){$('err').textContent="Can't reach the computer. Is it on the same Wi-Fi?"}
 reset();poll()}
function reset(){$('talk').classList.remove('on');$('talk').disabled=false;$('talk').textContent='Hold to talk'}
function wav(parts,rate){let len=0;for(const p of parts)len+=p.length;const data=new Float32Array(len);let o=0;for(const p of parts){data.set(p,o);o+=p.length}
 const step=rate/16000,n=Math.floor(len/step),pcm=new Int16Array(n);
 for(let i=0;i<n;i++){const s=Math.max(-1,Math.min(1,data[Math.floor(i*step)]));pcm[i]=s<0?s*32768:s*32767}
 const buf=new ArrayBuffer(44+n*2),v=new DataView(buf),w=(p,s)=>{for(let i=0;i<s.length;i++)v.setUint8(p+i,s.charCodeAt(i))};
 w(0,'RIFF');v.setUint32(4,36+n*2,true);w(8,'WAVE');w(12,'fmt ');v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true);
 v.setUint32(24,16000,true);v.setUint32(28,32000,true);v.setUint16(32,2,true);v.setUint16(34,16,true);w(36,'data');v.setUint32(40,n*2,true);
 new Int16Array(buf,44).set(pcm);return new Blob([buf],{type:'audio/wav'})}
const t=$('talk');t.addEventListener('pointerdown',down);['pointerup','pointercancel'].forEach(ev=>t.addEventListener(ev,up));
t.addEventListener('contextmenu',e=>e.preventDefault());
function steps(i){const s=i.steps||[];if(!s.length)return'';
 return `<div class="steps">${s.map((t,n)=>`<div class="step${i.state==='working'&&n===s.length-1?' now':''}" dir="auto">${esc(t)}</div>`).join('')}</div>`}
async function poll(){if(!tok)return;try{const r=await fetch('/replies',{headers:{'X-Token':tok}});if(!r.ok)return;const items=await r.json();
 $('list').innerHTML=items.slice().reverse().map(i=>`<li><span class="state ${esc(i.state)}">${esc(i.state)}</span><div class="said" dir="auto">${esc(i.text)}${i.player?` <span class="note">(${esc(i.player)})</span>`:''}</div>${steps(i)}${i.answer?`<div class="ans" dir="auto">${esc(i.answer)}</div>`:''}</li>`).join('')}catch(e){}}
poll();setInterval(poll,2000);
}
</script></body></html>"""

def home_page(page: str = None) -> str:
    """The home page on this computer: the phone page as it is, plus a QR code that
    opens the app on a phone. It is served only on localhost, so it needs no pairing."""
    page = PAGE if page is None else page
    css = (".qr{text-align:center;margin:22px auto 6px;max-width:320px;padding:18px 18px 14px;border-radius:22px;"
           "background:rgba(16,20,52,.82);border:1px solid var(--line);backdrop-filter:blur(10px)}"
           ".qr h2{margin:0 0 10px;font-size:20px;font-weight:900}"
           ".qr img{display:block;width:100%;max-width:240px;aspect-ratio:1;margin:0 auto 10px;border-radius:14px;"
           "background:#fff;padding:8px;image-rendering:pixelated}"
           ".qr p{margin:0;font-size:14px;color:var(--mute)}"
           "@media(min-width:1000px){.qr{position:fixed;right:max(24px,calc(50vw - 620px));top:50%;"
           "transform:translateY(-50%);width:300px;margin:0}}")
    aside = ('<aside class="qr"><h2>Play from your phone</h2>'
             '<img src="/qr.png" alt="QR code that opens Craft with Claude on your phone" '
             "onerror=\"this.replaceWith(Object.assign(document.createElement('p'),"
             "{textContent:'Start the phone page to get its code.'}))\">"
             "<p>Scan with your phone's camera, on the same Wi-Fi as this computer. "
             "The first time, the phone warns the connection isn't private: tap continue.</p></aside>")
    page = page.replace("</style>", css + "</style>", 1)
    page = page.replace('<script>', aside + '\n<script>', 1)
    page = page.replace("let tok=q.get('t'),player='';", "let tok='local',player='';", 1)
    return page


SETUP = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Set up the microphone</title>
<style>body{font:17px/1.5 system-ui,sans-serif;max-width:600px;margin:0 auto;padding:16px}a{color:#4f9a33}li{margin:8px 0}</style></head><body>
<h1>Set up the microphone</h1>
<p>Phones only let a page use the microphone over a trusted secure connection. Trust this computer once:</p>
<ol>
<li><a href="/ca.pem">Download this computer's certificate</a>.</li>
<li><b>iPhone:</b> Settings &gt; General &gt; VPN &amp; Device Management: install "Craft with Claude". Then Settings &gt; General &gt; About &gt; Certificate Trust Settings: turn it on.</li>
<li><b>Android:</b> Settings &gt; Security &gt; Encryption &amp; credentials &gt; Install a certificate &gt; CA certificate: choose the file.</li>
<li>Open the page again from app/PHONE.txt. Hold the button and allow the microphone.</li>
</ol>
<p>Typing in the box works without any of this.</p>
</body></html>"""


def ensure_certs(ip: str, folder: Path = CERTS, run=subprocess.run) -> tuple[Path, Path, Path]:
    """A local certificate authority, which the phone trusts once, and a certificate for this
    computer's address signed by it, remade when the address changes. Returns (ca, cert, key)."""
    folder.mkdir(parents=True, exist_ok=True)
    ca, ca_key, cert, key = folder / "ca.pem", folder / "ca.key", folder / "cert.pem", folder / "cert.key"
    if not ca.exists():
        run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650", "-keyout", str(ca_key),
             "-out", str(ca), "-subj", "/CN=Craft with Claude (this computer)",
             "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign,cRLSign"],
            check=True, capture_output=True)
    stamp = folder / "cert.ip"
    if not cert.exists() or not stamp.exists() or stamp.read_text() != ip:
        ext = folder / "cert.ext"
        ext.write_text(f"subjectAltName=IP:{ip},DNS:localhost\nextendedKeyUsage=serverAuth\nbasicConstraints=CA:FALSE\n")
        run(["openssl", "req", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key), "-out", str(folder / "cert.csr"),
             "-subj", f"/CN={ip}"], check=True, capture_output=True)
        run(["openssl", "x509", "-req", "-in", str(folder / "cert.csr"), "-CA", str(ca), "-CAkey", str(ca_key),
             "-CAcreateserial", "-days", "825", "-out", str(cert), "-extfile", str(ext)], check=True, capture_output=True)
        stamp.write_text(ip)
    for f in (ca_key, key):
        f.chmod(0o600)
    return ca, cert, key


def language_code(value: str) -> str:
    """"es-ES,es;q=0.9" -> "es"; "" for anything that isn't a language code."""
    code = (value or "").split(",")[0].split(";")[0].strip().lower().replace("_", "-").split("-")[0]
    return code if re.fullmatch(r"[a-z]{2,3}", code) else ""


def players_online() -> list[str]:
    """The players in the game now (Bedrock names start with a dot); none if the server is down."""
    try:
        from .common import connect
        from .where import online_players
        with connect() as rcon:
            return sorted(online_players(rcon), key=str.lower)
    except Exception:  # noqa: BLE001  (a down server just means nobody to pick)
        return []


def speech_language(browser: str = "", chosen: str = "") -> str:
    """The language whisper should hear. In order: what the player picked on the page
    ("auto" to let whisper guess), CRAFT_SPEECH_LANGUAGE, the phone's own language when it
    isn't English ("es-ES" -> "es"), else "auto". An English phone still guesses, so someone
    speaking Spanish on it is heard."""
    if (chosen or "").strip().lower() == "auto":
        return "auto"
    if code := language_code(chosen):
        return code
    if setting := language_code(os.environ.get("CRAFT_SPEECH_LANGUAGE", "")):
        return setting
    code = language_code(browser)
    return code if code and code != "en" else "auto"


def whisper(wav: bytes, url: str = WHISPER, translate: bool = False, language: str = "auto") -> dict:
    """One request to whisper.cpp's server on this computer: the text and the language heard."""
    b = secrets.token_hex(8)
    field = lambda name, value: f'\r\n--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}'
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n").encode() + wav + (
            field("response_format", "verbose_json") + field("language", language or "auto")
            + field("translate", "true" if translate else "false") + f"\r\n--{b}--\r\n").encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def transcribe(wav: bytes, language: str = "auto", url: str = WHISPER) -> dict:
    """What was said, in its own language, and for another language also whisper's English.
    `language` is what speech_language chose ("auto" lets whisper guess)."""
    said = whisper(wav, url, language=language)
    heard = {"text": clean_text(said.get("text", "")), "language": said.get("language") or "english"}
    if heard["text"] and heard["language"] != "english":
        heard["english"] = clean_text(whisper(wav, url, translate=True, language=language).get("text", ""))
    return heard


def make_handler(token: str, route, replies: Replies, listen=transcribe, ca: Path | None = None,
                 home: bool = False, qr: Path | None = None):
    """With `home`, the handler serves the home page on localhost: no pairing needed,
    and the phone's QR code at /qr.png."""
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # requests are logged by the bridge
            pass

        def _send(self, code: int, body, kind="application/json"):
            data = body if isinstance(body, bytes) else body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + ("" if kind.startswith("application/x-x509") else "; charset=utf-8"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _token(self):
            return self.headers.get("X-Token") or parse_qs(urlparse(self.path).query).get("t", [None])[0]

        def _local_only(self) -> bool:
            """The home page answers only this computer's own pages: the Host must be
            localhost (no DNS rebinding) and a request's Origin, when sent, this page
            (no other website posting requests through the browser)."""
            def local(value: str) -> bool:
                host = urlparse(value if "//" in value else "//" + value).hostname or ""
                return host in ("localhost", "127.0.0.1")
            origin = self.headers.get("Origin")
            return local(self.headers.get("Host", "")) and (origin is None or local(origin))

        def do_GET(self):
            path = urlparse(self.path).path
            if home and not self._local_only():
                return self._send(403, {"ok": False})
            if path == "/":
                return self._send(200, home_page() if home else PAGE, "text/html")
            if home and path == "/qr.png":
                if qr and qr.exists():
                    return self._send(200, qr.read_bytes(), "image/png")
                return self._send(404, {"ok": False})
            if path == "/setup":
                return self._send(200, SETUP, "text/html")
            if path == "/ca.pem" and ca and ca.exists():  # the public certificate only
                return self._send(200, ca.read_bytes(), "application/x-x509-ca-cert")
            if path == "/players":  # who is online, to pick a name from
                if not home and not token_ok(self._token(), token):
                    return self._send(403, {"ok": False, "error": "Not paired."})
                return self._send(200, {"ok": True, "players": players_online()})
            if path == "/replies":
                if not home and not token_ok(self._token(), token):
                    return self._send(403, {"ok": False, "error": "Not paired."})
                return self._send(200, replies.view())
            self._send(404, {"ok": False})

        def do_POST(self):
            path = urlparse(self.path).path
            if home and not self._local_only():
                return self._send(403, {"ok": False})
            if path not in ("/say", "/listen"):
                return self._send(404, {"ok": False})
            if not home and not token_ok(self._token(), token):
                return self._send(403, {"ok": False, "error": "Not paired: open the address in app/PHONE.txt."})
            try:
                size = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                size = -1
            if size < 0:
                return self._send(400, {"ok": False, "error": "Bad request."})
            if size > (MAX_AUDIO if path == "/listen" else 4096):
                return self._send(413, {"ok": False, "error": "Too long."})
            raw = self.rfile.read(size)
            if path == "/listen":
                try:
                    hint = speech_language(self.headers.get("X-Language", ""), self.headers.get("X-Speech-Language", ""))
                    heard = listen(raw, hint) if hint != "auto" else listen(raw)
                except urllib.error.HTTPError:  # whisper could not read the recording
                    return self._send(200, {"ok": False, "error": "Didn't catch that. Hold the button down while you talk."})
                except OSError:
                    return self._send(200, {"ok": False, "error": "Speech-to-text isn't running on the computer."})
                if not heard["text"]:
                    return self._send(200, {"ok": False, "error": "Didn't catch that. Try again."})
                return self._send(200, {**route(heard["text"], self.headers.get("X-Player", ""), heard),
                                        "heard": heard["text"]})
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                body = None
            if not isinstance(body, dict):
                return self._send(400, {"ok": False, "error": "Bad request."})
            self._send(200, route(str(body.get("text", "")), str(body.get("player", "")), None))
    return Handler


def pairing(get_token, set_token, ip: str | None, port: int, phone: Path = PHONE) -> str:
    """The pairing code (made once) and app/PHONE.txt with the page's address."""
    token = get_token() or ""
    if not token:
        token = secrets.token_urlsafe(18)
        set_token(token)
    host = ip or "<this computer's address>"
    phone.touch(mode=0o600)
    phone.chmod(0o600)  # it holds the pairing code
    phone.write_text(
        "Speak requests from your phone\n\n"
        "1. Put the phone on the same Wi-Fi as this computer (airplane mode is fine with Wi-Fi on).\n"
        f"2. Open this address once, which pairs the phone:\n   https://{host}:{port}/?t={token}\n"
        "   The first time, the phone warns that the connection is not private: continue.\n"
        "3. For hold-to-talk, trust this computer once: on the page, tap \"Set up the microphone\".\n"
        f"4. After that, https://{host}:{port}/ works on its own. Add it to the home screen.\n\n"
        "Keep the address private: anyone with it on your Wi-Fi can send requests.\n")
    if ip and shutil.which("qrencode"):  # app/PHONE.png
        subprocess.run(["qrencode", "-s", "12", "-m", "2", "-o", str(phone.with_suffix(".png")),
                        f"https://{host}:{port}/?t={token}"], check=False)
    return token


def serve(token: str, route, replies: Replies, port: int = PORT, host: str = "0.0.0.0",
          certs: tuple[Path, Path, Path] | None = None, listen=transcribe) -> None:
    ca = certs[0] if certs else None
    server = ThreadingHTTPServer((host, port), make_handler(token, route, replies, listen, ca))
    home_port = int(os.environ.get("CRAFT_HOME_PORT", HOME_PORT) or HOME_PORT)
    try:  # the home page: plain http on localhost only, where a browser allows the microphone
        home = ThreadingHTTPServer(("127.0.0.1", home_port),
                                   make_handler(token, route, replies, listen, ca, home=True,
                                                qr=PHONE.with_suffix(".png")))
        threading.Thread(target=home.serve_forever, daemon=True).start()
        print(f"The home page is at http://localhost:{home_port}/ on this computer.")
    except OSError as e:
        print(f"The home page could not start on port {home_port}: {e}")
    if certs:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(str(certs[1]), str(certs[2]))
        server.socket = context.wrap_socket(server.socket, server_side=True)
    print(f"The phone page is running on port {port}. Its address is in app/PHONE.txt "
          "(open it yourself; it is not shown here). Stop it with Ctrl-C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
