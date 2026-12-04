"""`bridge web`: a page on the home network for speaking requests from a phone.

The phone can be in airplane mode on the home Wi-Fi: it only talks to this
computer. Open the page, tap the box, use the keyboard's microphone, send.

- A known phrase ("sheep", "set them on fire", "make it night") runs at once
  through the fast path: no model, no internet needed for the request.
- Anything else goes to Claude Code on this computer, one headless run per
  request (`claude -p`), and its answer comes back to the page.

The page asks for the player's gamertag once and keeps it on the phone; every request
is done for that player, who must be in the game.

The page needs a pairing code. It is made once, kept in app/.env as WEB_TOKEN,
and the page's address with the code is written to app/PHONE.txt for the person
to open (never printed). Without the code nothing is run. The page can only do
what a spoken request can: fast phrases and requests to Claude, never raw
server commands. It listens on the home network only, like the game ports.
"""

from __future__ import annotations

import hmac
import json
import os
import re
import secrets
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

PORT = 8765
PLAYER = re.compile(r"\.?[A-Za-z0-9_]{1,32}")  # Java names, and Bedrock names with their "."
SLASH = re.compile(r"^\s*(?:forward )?slash\b", re.IGNORECASE)
PHONE = Path("PHONE.txt")  # the page's address with the code, for the person to open
REPLIES = Path("out/web-replies.json")
MAX_TEXT = 500
KEEP = 30  # replies kept for the page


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


def ask_claude(text: str, player: str, root: Path, run=subprocess.run) -> str:
    """One headless Claude Code run in the project, with its rules and hooks, for this player."""
    try:
        out = run(["claude", "-p", text], cwd=root, capture_output=True, text=True, timeout=3600,
                  env={**os.environ, "MC_PLAYER": player})  # "me" in this request is this player
    except FileNotFoundError:
        return "Claude Code isn't installed on this computer."
    except subprocess.TimeoutExpired:
        return "That took over an hour and was stopped."
    answer = (out.stdout or "").strip() or (out.stderr or "").strip()
    return answer[-1500:] or "Done."


def handle(text: str, player: str, fast_match, fast_run, claude, replies: Replies,
           online=lambda name: name,
           background=lambda f: threading.Thread(target=f, daemon=True).start()) -> dict:
    """Route one request for a player: a known phrase runs now, anything else goes to Claude.
    `online` returns the player's name as the game knows it, or None if they aren't in the game."""
    text, player = clean_text(text), clean_text(player).strip()
    if not PLAYER.fullmatch(player):
        return {"ok": False, "error": "Enter your gamertag first."}
    if not text:
        return {"ok": False, "error": "Say something first."}
    name = online(player)
    if not name:
        return {"ok": False, "error": f"{player} isn't in the game right now."}
    player = name
    if fast_match(text) and not SLASH.match(text):  # raw server commands only at the computer
        try:
            done = fast_run(text, player)
        except Exception as e:  # no server: say so on the page
            rid = replies.add(text, "failed", f"Couldn't reach the game: {e}"[:300], player)
            return {"ok": False, "id": rid, "error": "Couldn't reach the game."}
        if done:
            rid = replies.add(text, "done", "; ".join(done), player)
            return {"ok": True, "id": rid, "fast": True}
    rid = replies.add(text, "working", "", player)

    def go():
        replies.update(rid, "done", claude(text, player))
    background(go)
    return {"ok": True, "id": rid, "fast": False}


PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Craft with Claude</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#f4f1ea,#15171a);--ink:light-dark(#15171a,#ece9e4);--mute:light-dark(#5d6168,#a3a7ad);--card:light-dark(#fff,#1e2125);--grass:#4f9a33;--rule:light-dark(#ddd8cf,#2c3035)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.45 system-ui,sans-serif;padding:16px;max-width:640px;margin-inline:auto}
h1{font-size:22px;margin:4px 0 12px}
.note{font-size:13px;color:var(--mute);margin:0 0 14px}
form{display:flex;gap:8px;position:sticky;top:0;background:var(--bg);padding:6px 0 12px}
textarea{flex:1;font:18px/1.35 inherit;min-height:64px;padding:12px;border-radius:12px;border:2px solid var(--rule);background:var(--card);color:var(--ink);resize:vertical}
textarea:focus,input:focus{outline:none;border-color:var(--grass)}
input{flex:1;font:18px inherit;padding:12px;border-radius:12px;border:2px solid var(--rule);background:var(--card);color:var(--ink)}
#who a{color:var(--grass)}
button{min-width:84px;font:600 18px inherit;border:0;border-radius:12px;background:var(--grass);color:#fff}
button:disabled{opacity:.5}
ul{list-style:none;padding:0;margin:0;display:grid;gap:8px}
li{background:var(--card);border:1px solid var(--rule);border-radius:12px;padding:10px 12px}
.said{font-weight:600}.ans{color:var(--mute);margin-top:4px;white-space:pre-wrap}
.state{font-size:13px;float:right;color:var(--mute)}.state.done{color:var(--grass)}.state.failed{color:#c0392b}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px}
.chips button{min-width:0;font:15px inherit;padding:8px 12px;background:var(--card);color:var(--ink);border:1px solid var(--rule)}
#err{color:#c0392b;min-height:20px;font-size:15px}
</style></head><body>
<h1>Craft with Claude</h1>
<p class="note">Tap the box, then the keyboard's microphone, and say what to build. Works with the phone in airplane mode on the home Wi-Fi.</p>
<p class="note" id="who"></p>
<form id="g" hidden><input id="p" placeholder="Your gamertag" autocomplete="nickname" autocapitalize="off" spellcheck="false"><button>Save</button></form>
<form id="f"><textarea id="t" placeholder="Put a bunch of sheep there" autofocus enterkeyhint="send"></textarea><button id="b">Send</button></form>
<div class="chips" id="chips"></div>
<div id="err"></div>
<ul id="list"></ul>
<script>
{
const q=new URLSearchParams(location.search);let tok=q.get('t');
try{if(tok)localStorage.setItem('cwc-token',tok);else tok=localStorage.getItem('cwc-token')}catch(e){}
if(tok&&q.get('t'))history.replaceState(null,'',location.pathname);
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
if(!tok)$('err').textContent='Open the address in app/PHONE.txt once on this phone to pair it.';
let player='';try{player=localStorage.getItem('cwc-player')||''}catch(e){}
function who(){$('g').hidden=!!player;$('f').hidden=!player;
 $('who').innerHTML=player?`Playing as <b>${esc(player)}</b> · <a href="#" id="chg">change</a>`:'Who are you in the game? Enter your gamertag.';
 if(player)$('chg').onclick=e=>{e.preventDefault();$('p').value=player;player='';who()}}
$('g').addEventListener('submit',e=>{e.preventDefault();player=$('p').value.trim();try{localStorage.setItem('cwc-player',player)}catch(e){}who()});
who();
['Sheep','Make them giant','Set them on fire','Lightning','Make it night','Make it day','Undo'].forEach(p=>{const c=document.createElement('button');c.type='button';c.textContent=p;c.onclick=()=>send(p);$('chips').append(c)});
async function send(text){text=text.trim();if(!text)return;$('b').disabled=true;$('err').textContent='';
 try{const r=await fetch('/say',{method:'POST',headers:{'Content-Type':'application/json','X-Token':tok||''},body:JSON.stringify({text,player})});
  const j=await r.json();if(!j.ok)$('err').textContent=j.error||'Not sent.';else $('t').value='';}
 catch(e){$('err').textContent='Can\\'t reach the computer. Is it on the same Wi-Fi?'}
 $('b').disabled=false;poll()}
$('f').addEventListener('submit',e=>{e.preventDefault();send($('t').value)});
$('t').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send($('t').value)}});
async function poll(){if(!tok)return;try{const r=await fetch('/replies',{headers:{'X-Token':tok}});if(!r.ok)return;const items=await r.json();
 $('list').innerHTML=items.slice().reverse().map(i=>`<li><span class="state ${esc(i.state)}">${esc(i.state)}</span><div class="said">${esc(i.text)}${i.player?` <span class="note">(${esc(i.player)})</span>`:''}</div>${i.answer?`<div class="ans">${esc(i.answer)}</div>`:''}</li>`).join('')}catch(e){}}
poll();setInterval(poll,2000);
}
</script></body></html>"""


def make_handler(token: str, route, replies: Replies):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet: requests are logged by the bridge
            pass

        def _send(self, code: int, body, kind="application/json"):
            data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _token(self):
            return self.headers.get("X-Token") or parse_qs(urlparse(self.path).query).get("t", [None])[0]

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                return self._send(200, PAGE, "text/html")
            if path == "/replies":
                if not token_ok(self._token(), token):
                    return self._send(403, {"ok": False, "error": "Not paired."})
                return self._send(200, replies.items)
            self._send(404, {"ok": False})

        def do_POST(self):
            if urlparse(self.path).path != "/say":
                return self._send(404, {"ok": False})
            if not token_ok(self._token(), token):
                return self._send(403, {"ok": False, "error": "Not paired: open the address in app/PHONE.txt."})
            size = int(self.headers.get("Content-Length") or 0)
            if size > 4096:
                return self._send(413, {"ok": False, "error": "Too long."})
            try:
                body = json.loads(self.rfile.read(size) or b"{}")
            except ValueError:
                return self._send(400, {"ok": False, "error": "Bad request."})
            self._send(200, route(body.get("text", ""), body.get("player", "")))
    return Handler


def pairing(get_token, set_token, ip: str | None, port: int, phone: Path = PHONE) -> str:
    """The pairing code (made once) and app/PHONE.txt with the page's address."""
    token = get_token() or ""
    if not token:
        token = secrets.token_urlsafe(18)
        set_token(token)
    host = ip or "<this computer's address>"
    phone.write_text(
        "Speak requests from your phone\n\n"
        "1. Put the phone on the same Wi-Fi as this computer (airplane mode is fine with Wi-Fi on).\n"
        f"2. Open this address once, which pairs the phone:\n   http://{host}:{port}/?t={token}\n"
        f"3. After that, http://{host}:{port}/ works on its own. Add it to the home screen.\n\n"
        "Keep the address private: anyone with it on your Wi-Fi can send requests.\n")
    return token


def serve(token: str, route, replies: Replies, port: int = PORT, host: str = "0.0.0.0") -> None:
    server = ThreadingHTTPServer((host, port), make_handler(token, route, replies))
    print(f"The phone page is running on port {port}. Its address is in app/PHONE.txt "
          "(open it yourself; it is not shown here). Stop it with Ctrl-C.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
