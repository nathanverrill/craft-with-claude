"""`bridge web`: a page on the home network for speaking requests from a phone.

The phone can be in airplane mode on the home Wi-Fi: it only talks to this
computer. Hold the big button, speak, let go: the audio is turned into text on
this computer (whisper.cpp) and sent. The text box below is for typing instead.

The microphone needs HTTPS, so the page uses a certificate made on this
computer; the phone trusts it once (the steps are in app/PHONE.txt).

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
import shutil
import subprocess
import threading
import ssl
import time
import urllib.error
import urllib.request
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


def claude_env(player: str) -> dict:
    """The environment for a phone request: "me" is this player, and Claude Code uses its own
    sign-in, not an ANTHROPIC_API_KEY that happens to be in the shell this page was started from."""
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    return {**env, "MC_PLAYER": player}


def claude_reachable(host: str = "api.anthropic.com", timeout: float = 1.5) -> bool:
    """Whether Claude can be reached now. With no internet this fails at once (no DNS, or
    the connection refused), so the page answers straight away instead of queueing a
    request that would only fail minutes later."""
    import socket
    try:
        socket.create_connection((host, 443), timeout=timeout).close()
        return True
    except OSError:
        return False


def ask_claude(text: str, player: str, root: Path, run=subprocess.run, reachable=claude_reachable) -> str:
    """One headless Claude Code run in the project, with its rules and hooks, for this player."""
    if not reachable():
        return ("Not a quick phrase, and Claude needs the internet, which isn't there. "
                "Try again (it heard: \"" + text[:120] + "\"), or say it in English.")
    try:
        out = run(["claude", "-p", text], cwd=root, capture_output=True, text=True, timeout=3600,
                  env=claude_env(player))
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


def plain(text: str) -> str:
    import unicodedata
    text = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
    return text.replace("ς", "σ")


def word_quick(text: str, language: str = "") -> str:
    """The quick phrase a rough transcript most likely means, or ''. The given
    language's words are tried first, then every other language's."""
    import difflib
    words = re.findall(r"\w+", plain(text))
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
        replies.update(rid, "done", claude(prompt, player))
    background(go)
    return {"ok": True, "id": rid, "fast": False}


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<title>Craft with Claude</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#f4f1ea,#15171a);--ink:light-dark(#15171a,#ece9e4);--mute:light-dark(#5d6168,#a3a7ad);--card:light-dark(#fff,#1e2125);--grass:#4f9a33;--red:#c0392b;--rule:light-dark(#ddd8cf,#2c3035)}
*{box-sizing:border-box}
body{margin:0 auto;background:var(--bg);color:var(--ink);font:17px/1.45 system-ui,sans-serif;padding:14px;max-width:640px}
h1{font-size:20px;margin:2px 0 6px}
.note{font-size:14px;color:var(--mute);margin:0 0 10px}
#who a,.note a{color:var(--grass)}
#talk{display:block;width:min(78vw,340px);aspect-ratio:1;margin:14px auto 10px;border-radius:50%;border:0;background:var(--grass);color:#fff;
 font:700 26px system-ui,sans-serif;box-shadow:0 8px 24px rgba(0,0,0,.25);touch-action:none;user-select:none;-webkit-user-select:none;-webkit-touch-callout:none}
#talk.on{background:var(--red);transform:scale(1.04)}
#talk:disabled{opacity:.5}
#heard{text-align:center;min-height:24px;font-weight:600;margin-bottom:8px}
form{display:flex;gap:8px;margin:6px 0 12px}
input{flex:1;font:17px system-ui,sans-serif;padding:11px;border-radius:12px;border:2px solid var(--rule);background:var(--card);color:var(--ink)}
input:focus{outline:none;border-color:var(--grass)}
form button{min-width:72px;font:600 17px system-ui,sans-serif;border:0;border-radius:12px;background:var(--grass);color:#fff}
ul{list-style:none;padding:0;margin:0;display:grid;gap:8px}
li{background:var(--card);border:1px solid var(--rule);border-radius:12px;padding:10px 12px}
.said{font-weight:600}.ans{color:var(--mute);margin-top:4px;white-space:pre-wrap}
.state{font-size:13px;float:right;color:var(--mute)}.state.done{color:var(--grass)}.state.failed{color:var(--red)}
#err{color:var(--red);min-height:20px;font-size:15px;text-align:center}
</style></head><body>
<h1>Craft with Claude</h1>
<p class="note" id="who"></p>
<form id="g" hidden><input id="p" placeholder="Your gamertag" autocomplete="nickname" autocapitalize="off" spellcheck="false"><button>Save</button></form>
<button id="talk" type="button">Hold to talk</button>
<div id="heard"></div>
<div id="err"></div>
<form id="f"><input id="t" dir="auto" placeholder="Or type here" enterkeyhint="send"><button>Send</button></form>
<ul id="list"></ul>
<script>
{
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const q=new URLSearchParams(location.search);let tok=q.get('t'),player='';
try{if(tok)localStorage.setItem('cwc-token',tok);else tok=localStorage.getItem('cwc-token');player=localStorage.getItem('cwc-player')||''}catch(e){}
if(q.get('t'))history.replaceState(null,'',location.pathname);
if(!tok)$('err').textContent='Open the address in app/PHONE.txt once on this phone to pair it.';
function who(){$('g').hidden=!!player;$('talk').hidden=$('f').hidden=!player;
 $('who').innerHTML=player?`Playing as <b>${esc(player)}</b> · <a href="#" id="chg">change</a>`:'Who are you in the game? Enter your gamertag.';
 if(player)$('chg').onclick=e=>{e.preventDefault();$('p').value=player;player='';who()}}
$('g').addEventListener('submit',e=>{e.preventDefault();player=$('p').value.trim();try{localStorage.setItem('cwc-player',player)}catch(e){}who()});
who();
const micOK=window.isSecureContext&&navigator.mediaDevices&&navigator.mediaDevices.getUserMedia;
if(!micOK){$('talk').textContent='Set up the microphone';$('talk').onclick=()=>{location.href='/setup'}}
async function post(path,body,type){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':type,'X-Token':tok||'','X-Player':player},body});
 return r.json()}
async function sendText(text){text=text.trim();if(!text)return;$('err').textContent='';
 try{const j=await post('/say',JSON.stringify({text,player}),'application/json');if(!j.ok)$('err').textContent=j.error||'Not sent.';else $('t').value=''}
 catch(e){$('err').textContent="Can't reach the computer. Is it on the same Wi-Fi?"}
 poll()}
$('f').addEventListener('submit',e=>{e.preventDefault();sendText($('t').value)});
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
async function poll(){if(!tok)return;try{const r=await fetch('/replies',{headers:{'X-Token':tok}});if(!r.ok)return;const items=await r.json();
 $('list').innerHTML=items.slice().reverse().map(i=>`<li><span class="state ${esc(i.state)}">${esc(i.state)}</span><div class="said" dir="auto">${esc(i.text)}${i.player?` <span class="note">(${esc(i.player)})</span>`:''}</div>${i.answer?`<div class="ans" dir="auto">${esc(i.answer)}</div>`:''}</li>`).join('')}catch(e){}}
poll();setInterval(poll,2000);
}
</script></body></html>"""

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
    """A certificate authority made on this computer, which the phone trusts once, and a
    certificate for this computer's address signed by it (made again if the address changes).
    Returns (authority, certificate, key)."""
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


def whisper(wav: bytes, url: str = WHISPER, translate: bool = False) -> dict:
    """One request to whisper.cpp's server on this computer: the text and the language heard."""
    b = secrets.token_hex(8)
    field = lambda name, value: f'\r\n--{b}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}'
    body = (f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="a.wav"\r\n'
            f"Content-Type: audio/wav\r\n\r\n").encode() + wav + (
            field("response_format", "verbose_json") + field("language", os.environ.get("CRAFT_SPEECH_LANGUAGE", "auto") or "auto")
            + field("translate", "true" if translate else "false") + f"\r\n--{b}--\r\n").encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def transcribe(wav: bytes, url: str = WHISPER) -> dict:
    """What was said, in its own language, and for another language also whisper's English."""
    said = whisper(wav, url)
    heard = {"text": clean_text(said.get("text", "")), "language": said.get("language") or "english"}
    if heard["text"] and heard["language"] != "english":
        heard["english"] = clean_text(whisper(wav, url, translate=True).get("text", ""))
    return heard


def make_handler(token: str, route, replies: Replies, listen=transcribe, ca: Path | None = None):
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

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                return self._send(200, PAGE, "text/html")
            if path == "/setup":
                return self._send(200, SETUP, "text/html")
            if path == "/ca.pem" and ca and ca.exists():  # the public certificate only
                return self._send(200, ca.read_bytes(), "application/x-x509-ca-cert")
            if path == "/replies":
                if not token_ok(self._token(), token):
                    return self._send(403, {"ok": False, "error": "Not paired."})
                return self._send(200, replies.items)
            self._send(404, {"ok": False})

        def do_POST(self):
            path = urlparse(self.path).path
            if path not in ("/say", "/listen"):
                return self._send(404, {"ok": False})
            if not token_ok(self._token(), token):
                return self._send(403, {"ok": False, "error": "Not paired: open the address in app/PHONE.txt."})
            size = int(self.headers.get("Content-Length") or 0)
            if size > (MAX_AUDIO if path == "/listen" else 4096):
                return self._send(413, {"ok": False, "error": "Too long."})
            raw = self.rfile.read(size)
            if path == "/listen":
                try:
                    heard = listen(raw)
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
                return self._send(400, {"ok": False, "error": "Bad request."})
            self._send(200, route(body.get("text", ""), body.get("player", ""), None))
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
        f"2. Open this address once, which pairs the phone:\n   https://{host}:{port}/?t={token}\n"
        "   The first time, the phone warns that the connection is not private: continue.\n"
        "3. For hold-to-talk, trust this computer once: on the page, tap \"Set up the microphone\".\n"
        f"4. After that, https://{host}:{port}/ works on its own. Add it to the home screen.\n\n"
        "Keep the address private: anyone with it on your Wi-Fi can send requests.\n")
    if ip and shutil.which("qrencode"):  # the same address as a QR code to scan: app/PHONE.png
        subprocess.run(["qrencode", "-s", "12", "-m", "2", "-o", str(phone.with_suffix(".png")),
                        f"https://{host}:{port}/?t={token}"], check=False)
    return token


def serve(token: str, route, replies: Replies, port: int = PORT, host: str = "0.0.0.0",
          certs: tuple[Path, Path, Path] | None = None, listen=transcribe) -> None:
    ca = certs[0] if certs else None
    server = ThreadingHTTPServer((host, port), make_handler(token, route, replies, listen, ca))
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
