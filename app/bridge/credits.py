"""The credit lectern: a written book beside a finished build.

When a request that built something is done (`bridge status done`), a lectern
goes on the ground one block outside the build, on the side facing whoever
asked, holding a book of what was asked, who asked, who built it (each agent
and the real person whose technique it practises) and the build's size and
time. It is the one written text WORLD_CONFIG.md allows, so it is placed here,
by its own command, never through the checks that refuse text in grids,
specs and `cmd`. It joins the build's entry in the build list, so undoing the
build removes it; the same text is kept in builds/credits/<number>.txt.
`bridge credits "#N"` places it again for an earlier build.
"""

import os
import re
import textwrap
import time
from pathlib import Path

from . import ledger

ROOT = Path(__file__).resolve().parents[2]  # the repo: .claude/agents and plugins/*/agents
SAVED = Path("builds/credits")
WIDTH, HEIGHT, MAX_PAGES, MAX_TITLE = 19, 14, 20, 32
CONTROL = re.compile(r"[\x00-\x09\x0b-\x1f\x7f-\x9f§  ]")  # and § (formatting codes)
SIDES = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPPOSITE = {"north": "south", "south": "north", "west": "east", "east": "west"}
FOOTER = ["Techniques studied from public work. Not affiliated with or endorsed by the people named.",
          "Craft with Claude · github.com/nathanverrill/craft-with-claude"]


def on() -> bool:
    return os.environ.get("BRIDGE_CREDITS", "on").strip().lower() not in ("0", "off", "false", "no")


# -- the text -----------------------------------------------------------------
def plain(text) -> str:
    """Text with nothing that formats or controls: newlines kept, all else one space."""
    text = str(text).replace("\r\n", "\n").replace("\r", "\n")
    return CONTROL.sub(" ", text)


def snbt(text: str) -> str:
    """A double-quoted SNBT string that holds `text` and nothing more: backslashes,
    quotes and newlines escaped, anything outside ASCII as \\u escapes, so no page
    can end the string or the command."""
    out = []
    for ch in plain(text):
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ord(ch) < 128:
            out.append(ch)
        elif ord(ch) <= 0xFFFF:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(f"\\U{ord(ch):08x}")
    return '"' + "".join(out) + '"'


def pages(sections: list[list[str]]) -> list[str]:
    """Book pages from sections of paragraphs: each section starts a page, lines are
    wrapped to fit a page's width and a page holds HEIGHT lines; at most MAX_PAGES."""
    out = []
    for section in sections:
        lines = []
        for para in section:
            lines += textwrap.wrap(" ".join(plain(para).split()), WIDTH, break_long_words=True) or [""]
        while lines and not lines[-1]:
            lines.pop()
        for i in range(0, max(1, len(lines)), HEIGHT):
            out.append("\n".join(lines[i:i + HEIGHT]))
    return out[:MAX_PAGES]


def book_block(title: str, texts: list[str], facing: str) -> str:
    """The lectern with its book, as setblock's block argument."""
    title = " ".join(plain(title).split())[:MAX_TITLE] or "Credits"
    body = ",".join('{"raw":' + snbt(t) + "}" for t in texts)
    return (f"minecraft:lectern[facing={facing},has_book=true]{{Book:{{id:\"minecraft:written_book\",count:1,"
            f"components:{{\"minecraft:written_book_content\":{{title:{snbt(title)},"
            f"author:\"Craft with Claude\",pages:[{body}]}}}}}}}}")


# -- who built it -------------------------------------------------------------
def description(agent: str, root: Path = ROOT) -> str:
    """The `description:` of an agent's file, found by name (pearl_bob is pearl)."""
    files = list(root.glob(".claude/agents/*.md")) + list(root.glob("plugins/*/agents/*.md"))
    key = agent.lower().replace("_", "-")
    best = None
    for f in files:
        stem = f.stem.lower()
        if key == stem or (key.startswith(stem + "-") and (not best or len(stem) > len(best.stem))):
            best = f
            if key == stem:
                break
    if not best:
        return ""
    m = re.search(r"^description:\s*(.+)$", best.read_text(errors="replace"), re.MULTILINE)
    return m.group(1).strip().strip("'\"") if m else ""


def _name(words: str) -> str:
    """"the English watchmaker George Daniels" -> "George Daniels"."""
    words = words.strip()
    if words.startswith("the "):
        parts = words.split()
        last = max((i for i, w in enumerate(parts) if w.islower() and w.isalpha()), default=0)
        words = " ".join(parts[last + 1:]) or words
    return words


def person(desc: str) -> str:
    """Whose technique an agent practises, from its description; for an agent of a
    subject rather than a person, the description's first clause."""
    m = re.search(r"practising (the [^.']*?technique of )(.+?)[,.(]", desc)
    if m:
        return _name(m.group(2))
    m = re.search(r"practising (.+?)(?:'s|') ", desc)
    if m:
        return _name(m.group(1))
    desc = re.sub(r"\s*\([^)]*\)", "", desc)
    return re.split(r"\. |; | - ", desc, maxsplit=1)[0].rstrip(".").strip()


def crew_lines(crew: list[str], root: Path = ROOT) -> list[str]:
    if not crew:
        return ["Built by Claude Code."]
    lines = []
    for agent in crew:
        who = person(description(agent, root))
        lines.append(f"{agent}: {who}" if who else agent)
    return lines + ["Directed by Claude Code."]


def sections(entry: dict, about: dict) -> list[list[str]]:
    (x1, y1, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    day = time.localtime(about.get("done", time.time()))
    asked = [about.get("asked") or entry.get("say") or entry["name"]]
    if about.get("original"):
        asked.append(f"In {about.get('language') or 'the original'}: {about['original']}")
    if about.get("player"):
        asked.append(f"Asked by {about['player']}")
    build = [f"Size {x2 - x1 + 1} x {y2 - y1 + 1} x {z2 - z1 + 1}"]
    if about.get("blocks"):
        build.append(f"{about['blocks']} blocks placed")
    if about.get("minutes") is not None:
        build.append(f"{about['minutes']} min from request to done")
    return [
        [entry["name"], "", "Built by Claude", "", f"#{entry['id']}", time.strftime("%d %B %Y", day).lstrip("0")],
        ["What was asked", ""] + asked,
        ["Who built it", ""] + crew_lines(about.get("crew", [])),
        ["The build", ""] + build,
        ["Credits", ""] + FOOTER,
    ]


# -- where it goes ------------------------------------------------------------
def side_toward(entry: dict, player_pos=None) -> str:
    """The side of the build facing the player, else its near side (the one the
    builder faced it from), else south."""
    (x1, _, z1), (x2, _, z2) = entry["lo"], entry["hi"]
    if player_pos:
        dx, dz = player_pos[0] - (x1 + x2 + 1) / 2, player_pos[2] - (z1 + z2 + 1) / 2
        if abs(dx) > abs(dz):
            return "east" if dx > 0 else "west"
        return "south" if dz > 0 else "north"
    return OPPOSITE.get(entry.get("facing") or "", "south")


def _passes(rcon, test: str) -> bool:
    return rcon.command(test).startswith("Test passed")


def free(rcon, x, y, z) -> bool:
    """Air, or a plant or the like that may be replaced (never water or lava)."""
    return _passes(rcon, f"execute if block {x} {y} {z} #minecraft:replaceable "
                         f"unless block {x} {y} {z} minecraft:water unless block {x} {y} {z} minecraft:lava")


def solid(rcon, x, y, z) -> bool:
    """Something to stand on: not air, plants, water or lava (all replaceable)."""
    return _passes(rcon, f"execute unless block {x} {y} {z} #minecraft:replaceable")


def stand(rcon, x, z, top: int, low: int, ground=None):
    """The cell over the first solid block below `top` in column x z, with room
    for a reader's head above it, or None. Never on water."""
    def ok(y):
        return free(rcon, x, y, z) and free(rcon, x, y + 1, z) and solid(rcon, x, y - 1, z)
    if ground:
        try:
            y = ground(x, z) + 1
            if low <= y <= top + 1 and ok(y):
                return x, y, z
        except Exception:  # noqa: BLE001  (no answer: look by RCON)
            pass
    for y in range(top, low - 1, -1):
        if free(rcon, x, y, z) and not free(rcon, x, y - 1, z):
            return (x, y, z) if ok(y) else None
    return None


FLUID = ("water", "lava", "bubble_column")


def floor_at(block, x, y, z) -> bool:
    """With a reader of the saved world: a cell a reader can stand in."""
    from .region import AIR
    from .survey import is_plant

    def empty(n):
        return n in AIR or n in ("light", "snow") or (is_plant(n) and not n.endswith(("_leaves", "_log", "_wood")))
    below = block(x, y - 1, z)
    return empty(block(x, y, z)) and empty(block(x, y + 1, z)) and not empty(below) and below not in FLUID


def inside(entry: dict, order: list[str], block, reach: int = 24):
    """For a build with no ground beside it (out over water, or tall above a
    cliff): walk in from the middle of each side and take the first floor a
    reader can stand on, a few blocks off the middle line so a road or gate
    through the middle stays clear."""
    (x1, y1, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    for side in order:
        dx, dz = SIDES[side]
        for step in range(reach + 1):
            for shift in (3, -3, 4, -4, 5, -5):
                if dx:
                    x, z = (x2 + 1 - step if dx > 0 else x1 - 1 + step), (z1 + z2) // 2 + shift
                else:
                    x, z = (x1 + x2) // 2 + shift, (z2 + 1 - step if dz > 0 else z1 - 1 + step)
                for y in range(y1 - 12, y2 + 1):
                    if floor_at(block, x, y, z):
                        return x, y, z, side
    return None


def spot(rcon, entry: dict, player_pos=None, ground=None, block=None):
    """(x, y, z, facing) for the lectern: one block out from the middle of the side
    facing the player, on the ground; the other sides if that one has no room;
    with `block` (a reader of the saved world), the first floor inside the build."""
    (x1, y1, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    first = side_toward(entry, player_pos)
    order = [first] + [s for s in ("south", "east", "north", "west") if s not in (first, OPPOSITE[first])] \
        + [OPPOSITE[first]]
    top, low = min(y2, y1 + 12) + 1, y1 - 12
    for side in order:
        dx, dz = SIDES[side]
        for shift in (0, 1, -1, 2, -2):
            if dx:
                x, z = (x2 + 1 if dx > 0 else x1 - 1), (z1 + z2) // 2 + shift
            else:
                x, z = (x1 + x2) // 2 + shift, (z2 + 1 if dz > 0 else z1 - 1)
            cell = stand(rcon, x, z, top, low, ground)
            if cell:
                return (*cell, side)
    return inside(entry, order, block) if block else None


def saved_world(rcon):
    """A block reader of the saved world, saving it first on the first read
    (only needed when there is no ground beside the build)."""
    from . import worlds
    from .region import World
    world = None

    def block(x, y, z):
        nonlocal world
        if world is None:
            rcon.command("save-all flush")
            world = World(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
        return world.block(x, y, z).removeprefix("minecraft:").partition("[")[0]
    return block


# -- placing ------------------------------------------------------------------
def remove(rcon, entry: dict, index: Path | None = None) -> None:
    """Take an earlier lectern of this build away, putting back what was there."""
    old = entry.get("credits")
    if not old or not old.get("at"):
        return
    x, y, z = old["at"]
    rcon.command(f"fill {x} {y} {z} {x} {y} {z} {old.get('was', 'air')} replace minecraft:lectern")
    if old.get("undo") and entry.get("undo"):
        ledger.undo_path(old["undo"], index).unlink(missing_ok=True)
        entry["undo"] = [u for u in entry["undo"] if u != old["undo"]]
    entry["credits"] = None
    ledger.update(entry["id"], index, undo=entry.get("undo"), credits=None)


def place(rcon, entry: dict, about: dict, player_pos=None, ground=None, index: Path | None = None,
          saved: Path | None = None, was=None, at: tuple | None = None, block=None) -> tuple | None:
    """Put the lectern beside the build in `entry` and enter it in that build, so
    `bridge undo` takes it away too. `about` holds what the book says beyond the
    entry (asked, original, language, player, crew, blocks, minutes, done).
    `was` (x, y, z) -> block names what the cell held; air if not given.
    `at` (x, y, z, facing) puts it there instead of beside the build; `block`
    reads the saved world, to look inside a build with no ground beside it.
    Returns where it went, or None when there was no room."""
    crew = list(dict.fromkeys(list(about.get("crew") or []) + list(entry.get("crew") or [])))
    about = {**about, "crew": crew}  # the request's helpers, and whoever placed the build
    remove(rcon, entry, index)
    where = at or spot(rcon, entry, player_pos, ground, block)
    if not where:
        return None
    x, y, z, facing = where
    parts = sections(entry, about)
    before = (was(x, y, z) if was else None) or "air"
    reply = rcon.command(f"setblock {x} {y} {z} {book_block(entry['name'], pages(parts), facing)} replace")
    if reply.startswith(("Could not", "Unknown", "Incorrect", "Expected", "Invalid")):
        return None
    undo = entry.get("undo")
    record = {"at": [x, y, z], "facing": facing, "was": before, "about": about}
    if undo is not None:  # the build can be undone: the lectern's cell is one more step
        index = index or ledger.default_index()
        name = f"{entry['id']}-credits.json.gz"
        ledger.save_cells(ledger.undo_path(name, index), {(x, y, z): before})
        undo = list(undo) + [name]
        record["undo"] = name
    ledger.update(entry["id"], index, undo=undo, credits=record)
    folder = saved or SAVED
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{entry['id']}.txt").write_text("\n\n".join("\n".join(s) for s in parts) + "\n")
    return x, y, z, facing


def about_request(status, now: float | None = None) -> dict:
    """What a just-finished request's book says, from its status."""
    now = now or time.time()
    language = next((m.group(1) for s in status.steps
                     if (m := re.match(r"Translating (?:from )?(\w+)", s))), "")
    english = status.plan or status.request  # Claude's words for it, in English
    original = status.asked if language and status.asked and status.asked != english else ""
    return {"asked": status.asked if not language and status.asked else english,
            "original": original, "language": language, "player": status.player,
            "crew": list(status.crew), "blocks": status.blocks or None,
            "minutes": max(1, round((now - status.began) / 60)) if status.began else None, "done": now}


def biggest(entries: dict) -> dict | None:
    """The request's build: the largest of the entries it made."""
    found = [e for e in ledger.entries() if e["id"] in set(entries.values())]
    vol = lambda e: (e["hi"][0] - e["lo"][0] + 1) * (e["hi"][1] - e["lo"][1] + 1) * (e["hi"][2] - e["lo"][2] + 1)
    return max(found, key=vol) if found else None

