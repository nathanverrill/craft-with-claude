"""The fast path: spoken phrases the prompt hook runs by pattern matching, before
the model reads the prompt. The model is then told it is done.

"Those" and "there" mean the spot under the player's crosshair. "Them" means
the mobs the fast path last made or touched, else the mobs around that spot.

Phrases (after lower-casing and dropping punctuation and "please"):
    phoebe                                  sheep one by one, one rainbow, 2x, 5x, then they blow up
    (put a) (whole) bunch of <mobs> (here|there)
    add|spawn|more <mobs> (here|there)
    add more | more                         more of the mob it last made
    <mob>                                   just the name: a bunch of them
    turn (the|those) <mobs> into <mobs>
    set (them|those <mobs>) on fire
    make (them|those <mobs>) giant|bigger|tiny|smaller|normal
    make one rainbow
    lightning
    make it explode | explode | boom        blows up "them" if there are some, else TNT there
    blow (them|those <mobs>) up | blow up (them|those <mobs>)
    make it night|day|noon|midnight
    make it rain|storm|clear|sunny
    stop time | start time
    go faster | make me go faster           (also "make my player go a lot faster")
    jump higher | night vision
    make me giant|tiny|normal
    take me to (the) <build>
    go there | take me there | send me there    the build last named over the hotbar (`bridge names`)
    go to <number>                          a numbered test build (rate-<number>)
    put another one (over) there
    undo (that)
"""

import json
import math
import os
import random
import re
import subprocess
import sys
import time
from pathlib import Path

MOBS = {"sheep", "pig", "cow", "chicken", "horse", "donkey", "mule", "goat", "llama", "rabbit", "fox", "wolf",
        "cat", "ocelot", "panda", "polar_bear", "parrot", "bee", "axolotl", "frog", "turtle", "dolphin",
        "squid", "glow_squid", "cod", "salmon", "villager", "camel", "sniffer", "armadillo", "mooshroom",
        "zombie", "skeleton", "creeper", "spider", "cave_spider", "slime", "witch", "enderman", "husk",
        "stray", "drowned", "phantom", "pillager", "iron_golem", "snow_golem", "allay", "bat", "strider"}
PLURALS = {"wolves": "wolf", "foxes": "fox", "geese": "chicken", "mice": "rabbit", "bunnies": "rabbit",
           "chickens": "chicken", "polar bears": "polar_bear", "iron golems": "iron_golem",
           "snow golems": "snow_golem", "cave spiders": "cave_spider", "glow squids": "glow_squid",
           # what voice typing makes of them
           "sheet": "sheep", "sheets": "sheep", "ship": "sheep", "sheeps": "sheep", "pigeons": "chicken",
           "pics": "pig", "cals": "cow", "cows": "cow", "spider's": "spider", "creepers": "creeper"}
MEMORY = Path("out/fast.json")
BUNCH = 12


def norm(text: str) -> str:
    t = re.sub(r"[^a-z0-9' ]+", " ", text.lower()).replace("'", "")
    t = re.sub(r"\b(please|claude|hey|ok|okay|can you|could you)\b", " ", t)
    t = " ".join(t.split())
    # "ok, now set them on fire", "alright then, make them huge now"
    lead = r"(?:now|and|then|so|alright|all right|right|next|go ahead and|lets|let s|well)"
    while (s := re.sub(rf"^{lead} ", "", t)) != t:
        t = s
    while (s := re.sub(r" (?:now|then|too|as well|right now)$", "", t)) != t:
        t = s
    return t


def mob(word: str | None) -> str | None:
    if not word:
        return None
    w = PLURALS.get(word, word).replace(" ", "_")
    for cand in (w, w.removesuffix("s"), w.removesuffix("es")):
        if cand in MOBS:
            return cand
    return None


class Ctx:
    def __init__(self, rcon, player: str, look_target, player_view, t0: float | None = None):
        self.rcon, self.player = rcon, player
        self.t0, self._held = t0, False  # arrival time: the first command waits for the beat
        self._look, self._view = look_target, player_view
        self._spot = None
        self.done: list[str] = []
        try:
            self.memory = json.loads(MEMORY.read_text())
        except (OSError, ValueError):
            self.memory = {}

    def cmd(self, c: str) -> str:
        if not self._held:  # everything before this was only looking: show it on the beat
            self._held = True
            from . import cadence
            cadence.hold(self.t0)
        return self.rcon.command(c)

    @property
    def spot(self) -> tuple[int, int, int]:
        """The empty cell in front of the block under the crosshair, else 5 ahead."""
        if self._spot is None:
            pos, yaw, pitch = self._view(self.rcon, self.player)
            hit = self._look(self.rcon, pos, yaw, pitch)
            if hit:
                self._spot = hit[1]
            else:
                yr = math.radians(yaw)
                self._spot = (math.floor(pos[0] - 5 * math.sin(yr)), math.floor(pos[1]),
                              math.floor(pos[2] + 5 * math.cos(yr)))
        return self._spot

    def recent(self) -> bool:
        """Whether the fast path made or touched mobs in the last half hour ("them")."""
        return bool(self.memory) and time.time() - self.memory.get("t", 0) < 1800

    def remember(self, kind: str):
        self.memory = {"mob": kind, "spot": list(self.spot), "t": time.time()}
        MEMORY.parent.mkdir(exist_ok=True)
        MEMORY.write_text(json.dumps(self.memory))

    def target(self, word: str | None) -> tuple[str, str]:
        """(selector, words) for 'them' or 'those <mobs>'."""
        kind = mob(word) if word and word not in ("them", "they", "those", "these") else None
        if kind:
            x, y, z = self.spot
            return f"@e[type={kind},x={x},y={y},z={z},distance=..24]", f"the {kind}"
        m = self.memory
        if self.recent():
            x, y, z = m["spot"]
            return f"@e[type={m['mob']},x={x},y={y},z={z},distance=..24]", f"the {m['mob']}"
        x, y, z = self.spot
        return f"@e[type=!player,x={x},y={y},z={z},distance=..16]", "the mobs there"


# -- actions -------------------------------------------------------------------

def bunch(ctx: Ctx, kind: str, n: int = BUNCH):
    x, y, z = ctx.spot
    r = random.Random()
    for _ in range(n):
        ctx.cmd(f"summon {kind} {x + r.randint(-4, 4)} {y} {z + r.randint(-4, 4)}")
    ctx.remember(kind)
    ctx.done.append(f"summoned {n} {kind} at {x} {y} {z}")


def convert(ctx: Ctx, a: str, b: str):
    ctx.cmd(f"execute at {ctx.player} as @e[type={a},distance=..96] at @s run summon {b} ~ ~ ~")
    ctx.cmd(f"execute at {ctx.player} as @e[type={a},distance=..96] run tp @s ~ -200 ~")
    ctx.remember(b)
    ctx.done.append(f"turned the {a} within 96 blocks into {b}")


def fire(ctx: Ctx, word):
    sel, what = ctx.target(word)
    ctx.cmd(f"execute as {sel} run data merge entity @s {{Fire:200s}}")
    ctx.done.append(f"set {what} on fire")


def scale(ctx: Ctx, word, size: str):
    sel, what = ctx.target(word)
    value = {"giant": 5, "huge": 5, "big": 2, "bigger": 2, "tiny": 0.3, "small": 0.5, "smaller": 0.5, "normal": 1}[size]
    ctx.cmd(f"execute as {sel} run attribute @s minecraft:scale base set {value}")
    ctx.done.append(f"made {what} {size} (scale {value})")


def rainbow(ctx: Ctx):
    m = ctx.memory
    x, y, z = m["spot"] if m.get("spot") else ctx.spot
    ctx.cmd(f"execute positioned {x} {y} {z} run data merge entity "
            f"@e[type=sheep,limit=1,sort=nearest,distance=..48] {{CustomName:\"jeb_\"}}")
    ctx.done.append("named the nearest sheep jeb_, which makes it rainbow")


def lightning(ctx: Ctx):
    x, y, z = ctx.spot
    reply = ctx.cmd(f"execute positioned {x} {y} {z} as @e[type=!player,type=!item,distance=..12,limit=6] "
                    f"at @s run summon lightning_bolt ~ ~ ~")
    if "Summoned" not in reply:
        ctx.cmd(f"summon lightning_bolt {x} {y} {z}")
    ctx.done.append(f"struck lightning at {x} {y} {z}")


def explode(ctx: Ctx):
    x, y, z = ctx.spot
    ctx.cmd(f"summon tnt {x} {y} {z} {{fuse:0}}")
    ctx.done.append(f"set off TNT at {x} {y} {z}")


def me(ctx: Ctx, effect: str, level: int = 1):
    ctx.cmd(f"effect give {ctx.player} {effect} infinite {level} true")
    ctx.done.append(f"gave {ctx.player} {effect} {level + 1}")


def me_size(ctx: Ctx, size: str):
    value = {"giant": 4, "huge": 4, "big": 2, "bigger": 2, "tiny": 0.25, "small": 0.5, "smaller": 0.5, "normal": 1}[size]
    ctx.cmd(f"attribute {ctx.player} minecraft:scale base set {value}")
    if size == "normal":
        ctx.cmd(f"effect clear {ctx.player}")
    ctx.done.append(f"made {ctx.player} {size} (scale {value})")


UNTOLD = Path("out/fast-untold.json")


def blocks_model() -> bool:
    """A phrase done here ends the prompt without asking the model, unless CRAFT_FAST_BLOCK=0."""
    return os.environ.get("CRAFT_FAST_BLOCK", "1").strip().lower() not in ("0", "false", "off", "no")


def remember_untold(prompt: str, done: list[str]) -> None:
    """Keep what a blocked prompt did, to tell the model with the next prompt it does see."""
    try:
        items = json.loads(UNTOLD.read_text())
    except (OSError, ValueError):
        items = []
    items = (items + [f'"{prompt}": ' + "; ".join(done)])[-20:]
    try:
        UNTOLD.parent.mkdir(exist_ok=True)
        UNTOLD.write_text(json.dumps(items))
    except OSError:
        pass


def take_untold() -> list[str]:
    try:
        items = json.loads(UNTOLD.read_text())
        UNTOLD.unlink()
        return items
    except (OSError, ValueError):
        return []


def saved_build(ctx: Ctx, name: str):
    """A saved build named in the request, every pass of it, where the player looks. Only when
    every word of the name matches one build; otherwise nothing is done and the model decides."""
    from . import saved
    g = saved.find(name, saved.groups(saved.scan(Path("builds"))), exact=True)
    if g:
        detached(ctx, ["put", *(f"builds/{n}.nbt" for n in g["files"]), "--look", "--say", name],
                 f"putting {g['name']} ({len(g['files'])} file{'s' if len(g['files']) > 1 else ''}) "
                 "where the player looks")


VOICE_ITEMS = re.compile(r"^(give|clear) (\S+) (?:an? |some )?(.+?)(?: (\d+))?$")


def slash(rcon, player: str, text: str) -> list[str]:
    """ "slash <command>": a Minecraft command, run as said. "me" is the player; a spoken item
    ("give me a diamond sword 3") becomes its id (give <player> diamond_sword 3)."""
    c = re.sub(r"\s+", " ", text.strip().rstrip(".!")).strip()
    c = re.sub(r"(?<![\w@])@?me\b", player, c, flags=re.IGNORECASE)
    c = c[0].lower() + c[1:] if c else c
    m = VOICE_ITEMS.match(c)
    if m and " " in m[3] and not re.search(r"[:\[{]", m[3]):
        c = f"{m[1]} {m[2]} {m[3].lower().replace(' ', '_')}" + (f" {m[4]}" if m[4] else "")
    if re.match(r"(summon|setblock|fill|particle|playsound|place) ", c):  # ~ means where the player is
        c = f"execute at {player} run {c}"
    reply = rcon.command(c)
    return [f"ran /{c}: {reply or 'done'}"]


def detached(ctx: Ctx, args: list[str], what: str):
    """Longer actions run in the background so the hook returns at once."""
    subprocess.Popen([sys.executable, "-m", "bridge", *args],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    ctx.done.append(what)


def go_there(ctx: Ctx):
    """To the build last named over the player's hotbar. With none named lately, nothing is
    done here and the model takes the request (it goes to the block looked at)."""
    from . import names
    seen = names.last_named(ctx.player)
    if seen:
        detached(ctx, ["go", f"#{seen['id']}", "--player", ctx.player], f"taking the player to {seen['label']}")


def another(ctx: Ctx):
    saved = sorted(Path("builds").glob("*.nbt"), key=lambda p: p.stat().st_mtime)
    if not saved:
        return
    detached(ctx, ["put", str(saved[-1]), "--look"], f"putting another {saved[-1].stem} where the player looks")


# Chains run in the background: a pause before each step and a rising chime after it.
CHIME = "minecraft:block.note_block.bell"
PITCHES = [1.0, 1.19, 1.41, 1.68, 2.0]  # a rising scale, one note a step
POP = "minecraft:entity.chicken.egg"
ONE_BY_ONE = 0.18  # seconds between sheep


def sheep_one_by_one(ctx: Ctx, n: int = BUNCH):
    """The sheep appear one at a time, each with a soft pop."""
    x, y, z = ctx.spot
    r = random.Random()
    for i in range(n):
        ctx.cmd(f"summon sheep {x + r.randint(-4, 4)} {y} {z + r.randint(-4, 4)}")
        ctx.cmd(f"execute at {ctx.player} run playsound {POP} master {ctx.player} ~ ~ ~ 0.8 {0.8 + i * 0.05:.2f}")
        time.sleep(ONE_BY_ONE)
    ctx.remember("sheep")
    ctx.done.append(f"{n} sheep at {x} {y} {z}, one by one")


def blow_up(ctx: Ctx, word="them"):
    """Each one goes off in an explosion of particles and sound and is gone;
    the ground is left as it was (real TNT would crater the land)."""
    sel, what = ctx.target(word)
    ctx.cmd(f"execute as {sel} at @s run particle minecraft:explosion_emitter ~ ~1 ~")
    ctx.cmd(f"execute at {ctx.player} run playsound minecraft:entity.generic.explode master {ctx.player} ~ ~ ~ 1 0.8")
    ctx.cmd(f"execute as {sel} at @s run tp @s ~ -200 ~")
    ctx.done.append(f"blew up {what}")


# Each step: (seconds to wait before it, what it does). A chime follows every step.
CHAINS = {
    "phoebe": [
        (0.0, sheep_one_by_one),
        (0.8, rainbow),
        (1.8, lambda c: scale(c, "them", "big")),     # twice the size
        (1.8, lambda c: scale(c, "them", "giant")),   # five times
        (1.0, blow_up),
    ],
}


def chime(ctx: Ctx, step: int):
    pitch = PITCHES[min(step, len(PITCHES) - 1)]  # at the player, so it is heard however far the spot is
    ctx.cmd(f"execute at {ctx.player} run playsound {CHIME} master {ctx.player} ~ ~ ~ 1 {pitch}")


def run_chain(rcon, player: str, name: str, spot, look_target=None, player_view=None) -> list[str]:
    """Every step of a chain, after its pause, with a chime after each."""
    ctx = Ctx(rcon, player, look_target, player_view)
    ctx._spot = tuple(spot)
    for i, (pause, step) in enumerate(CHAINS[name]):
        time.sleep(pause)
        step(ctx)
        chime(ctx, i)
    return ctx.done


def start_chain(ctx: Ctx, name: str):
    x, y, z = ctx.spot  # found now, where the player looked when they said it
    detached(ctx, ["chain", name, str(x), str(y), str(z), ctx.player],
             f"started the {name} chain at {x} {y} {z}: sheep one by one, one rainbow, twice the size, "
             "five times the size, then they blow up, each step with a chime")


RULES = [
    (r"phoebe", lambda c, m: start_chain(c, "phoebe")),
    (r"(?:add )?(?:some )?more(?: of them)?(?: (?:here|there|over there))?|add (?:some )?more",
     lambda c, m: bunch(c, c.memory.get("mob", "sheep"))),
    (r"(?:add|spawn|summon|more) ([a-z ]+?)(?: (?:here|there|over there|right there))?",
     lambda c, m: bunch(c, mob(m[1])) if mob(m[1]) and (m[1].endswith("s") or m[1] in PLURALS or m[1] == "sheep") else None),
    (r"(?:put |make |spawn |summon )?(?:a )?(?:whole )?bunch of ([a-z ]+?)(?: (?:here|there|over there|right there|where im looking(?: right now)?))?",
     lambda c, m: bunch(c, mob(m[1])) if mob(m[1]) else None),
    (r"turn (?:the |those |these |all the |all )?([a-z ]+?) into (?:a |an )?([a-z ]+)",
     lambda c, m: convert(c, mob(m[1]), mob(m[2])) if mob(m[1]) and mob(m[2]) else None),
    (r"(?:set|settle|light) (?:them|(?:the |those |these |all the )?([a-z ]+?)) on fire", lambda c, m: fire(c, m[1])),
    (r"make me (giant|huge|bigger|big|tiny|smaller|small|normal)(?: size)?", lambda c, m: me_size(c, m[1])),
    (r"make (?:them|(?:the |those |these )?([a-z ]+?)) (giant|huge|bigger|big|tiny|smaller|small|normal)(?: size)?",
     lambda c, m: scale(c, m[1], m[2])),
    (r"make (?:one|a|a sheep|one sheep) rainbow", lambda c, m: rainbow(c)),
    (r"lightning(?: strike)?", lambda c, m: lightning(c)),
    (r"make (?!it )(?:them|(?:the |those |these |all the )?([a-z ]+?)) (?:blow up|explode)", lambda c, m: blow_up(c, m[1] or "them")),
    (r"blow (?:them|(?:the |those |these |all the )?([a-z ]+?)) up", lambda c, m: blow_up(c, m[1] or "them")),
    (r"blow up (?:them|(?:the |those |these |all the )?([a-z ]+))", lambda c, m: blow_up(c, m[1] or "them")),
    (r"(?:make it )?explode|boom", lambda c, m: blow_up(c, "them") if c.recent() else explode(c)),
    (r"(?:make it )?(night|day|noon|midnight)(?: ?time)?", lambda c, m: (c.cmd(f"time set {m[1]}"), c.done.append(f"set time to {m[1]}"))),
    (r"make it (rain|rainy|storm|stormy|thunder|clear|sunny)",
     lambda c, m: (c.cmd("weather " + {"rain": "rain", "rainy": "rain", "storm": "thunder", "stormy": "thunder",
                                        "thunder": "thunder", "clear": "clear", "sunny": "clear"}[m[1]]),
                   c.done.append(f"made the weather {m[1]}"))),
    (r"stop time", lambda c, m: (c.cmd("gamerule advance_time false"), c.done.append("stopped time"))),
    (r"start time", lambda c, m: (c.cmd("gamerule advance_time true"), c.done.append("started time again"))),
    (r"(?:make me |make my player |let me )?(?:go|run|move) (?:a lot |much |way )?faster", lambda c, m: me(c, "speed", 5)),
    (r"(?:make me |let me )?jump higher", lambda c, m: me(c, "jump_boost", 3)),
    (r"(?:give me )?night vision", lambda c, m: me(c, "night_vision", 0)),
    (r"(?:go|take me|send me|teleport me|tp me) (?:over )?there|go to (?:it|that)", lambda c, m: go_there(c)),
    (r"(?:go|take me) to (?:number |build )?(\d+)", lambda c, m: detached(c, ["go", f"rate-{m[1]}"], f"taking the player to build {m[1]}")),
    (r"take me to (?:the )?([a-z0-9 ]+)", lambda c, m: detached(c, ["go", m[1]], f"taking the player to {m[1]}")),
    (r"put another one (?:over )?there", lambda c, m: another(c)),
    (r"(?:put|place|drop|add|build)(?: down)? (?:a |an |the |another |one more |a copy of )?(.+?) "
     r"(?:over there|right there|there|here|where im looking(?: right now)?)", lambda c, m: saved_build(c, m[1])),
    (r"undo(?: that)?", lambda c, m: detached(c, ["undo"], "undoing the newest build")),
]


SLASH = re.compile(r"^\s*(?:slash|forward slash)[\s,:]+(.+)$", re.IGNORECASE | re.DOTALL)


def match(prompt: str):
    """(rule, match) for a fast phrase, or None."""
    if s := SLASH.match(prompt):  # "slash time set day": the command itself, as said
        return (lambda c, m: c.done.extend(slash(c.rcon, c.player, m[1]))), s
    text = norm(prompt)
    if mob(text) and " " not in text:  # just a mob's name: a bunch of them
        return (lambda c, m: bunch(c, mob(m[0]))), re.fullmatch(r"([a-z]+)", text)
    for pattern, action in RULES:
        m = re.fullmatch(pattern, text)
        if m:
            return action, m
    return None


def run(rcon, player: str, prompt: str, look_target, player_view,
        t0: float | None = None) -> list[str] | None:
    """Do the fast phrase in `prompt`, if it is one. Returns what was done."""
    found = match(prompt)
    if not found:
        return None
    ctx = Ctx(rcon, player, look_target, player_view, t0)
    found[0](ctx, found[1])
    return ctx.done or None
