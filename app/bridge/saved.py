"""Saved builds by the name a person would say.

Every put grid is kept as app/builds/<name>.nbt, and a build made in passes leaves one file
per pass (bob_the_drag_queen_pass1 ... pass4, bottas_god_p1_0 ... p6_2). `groups` puts those
together: files whose names start with the same word and whose footprints (width and depth)
match are one build, in the order they were made. `find` picks the group a request means, so
"Put Bob the Drag Queen there" becomes one `bridge put` of every pass, deterministically,
without a model having to work out the file names. Files that only clear space (all air,
named clear, cleared or removed) are left out: putting one digs a hole.
"""
import re
from pathlib import Path

CLEARING = {"clear", "cleared", "removed"}
STOP = {"put", "the", "there", "here", "a", "an", "me", "my", "drop", "place", "another", "one",
        "over", "right", "in", "of", "front", "i", "m", "im", "looking", "where", "at", "it",
        "that", "this", "please", "and", "on", "build", "make", "add", "to", "s", "small", "little"}
SYNONYMS = {"giant": "x3", "big": "x3", "huge": "x3", "tall": "x3", "f1": "f1", "formula": "f1"}


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower().replace("'", " "))


def wanted(text: str) -> set[str]:
    return {SYNONYMS.get(w, w) for w in words(text) if w not in STOP}


def common_prefix(names: list[str]) -> str:
    parts = [n.split("_") for n in names]
    out = []
    for column in zip(*parts):
        if len(set(column)) != 1:
            break
        out.append(column[0])
    return "_".join(out) or names[0]


def groups(files: dict[str, tuple[tuple[int, int, int], float]]) -> list[dict]:
    """files: name -> (size, mtime). One group per build, passes in the order they were made."""
    by_key: dict[tuple, list[str]] = {}
    for name, (size, _) in files.items():
        if CLEARING & set(words(name)):
            continue
        by_key.setdefault((name.split("_")[0], size[0], size[2]), []).append(name)
    out = []
    for names in by_key.values():
        names.sort(key=lambda n: (files[n][1], n))
        out.append({"name": common_prefix(sorted(names)), "files": names})
    return sorted(out, key=lambda g: g["name"])


def matched(want: set[str], have: set[str]) -> set[str]:
    """The wanted words the group has, allowing a plural or possessive s ("keepers", "statues")."""
    return {w for w in want if w in have or w.removesuffix("s") in have}


def find(request: str, found: list[dict], exact: bool = False) -> dict | None:
    """The group the request names best: most words matched, then the closest name, then fewest
    files. With exact, only a group that has every word the request uses (for the fast path,
    which must never place the wrong build: anything less goes to the model)."""
    want = wanted(request)
    best, best_key = None, (0,)
    for g in found:
        have = {w for n in g["files"] for w in words(n)}
        hit = len(matched(want, have))
        if not hit or (exact and hit < len(want)):
            continue
        name_words = set(words(g["name"]))
        key = (hit, len(matched(want, name_words)) / len(name_words), -len(g["files"]))
        if key > best_key:
            best, best_key = g, key
    return best


def scan(folder: Path) -> dict[str, tuple[tuple[int, int, int], float]]:
    """name -> (size, mtime) for every .nbt in the folder. Sizes are cached in
    <folder>/.sizes.json by file and mtime, since reading a big structure takes seconds."""
    import json
    from .cube import read_nbt
    cache_file = folder / ".sizes.json"
    try:
        cache = json.loads(cache_file.read_text())
    except (OSError, ValueError):
        cache = {}
    out, changed = {}, False
    for p in folder.glob("*.nbt"):
        mtime = p.stat().st_mtime
        hit = cache.get(p.name)
        if hit and hit[1] == mtime:
            size = tuple(hit[0])
        else:
            try:
                size, _ = read_nbt(p.read_bytes())
            except (OSError, ValueError, KeyError):
                continue
            cache[p.name] = [list(size), mtime]
            changed = True
        out[p.stem] = (tuple(size), mtime)
    if changed:
        try:
            cache_file.write_text(json.dumps(cache))
        except OSError:
            pass
    return out
