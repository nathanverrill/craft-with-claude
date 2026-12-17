"""The credit tag inside a saved build (.nbt): who directed it, who placed it, what was asked.

A structure file is one root compound. Minecraft reads the keys it knows (size, palette,
blocks, entities, DataVersion) and ignores the rest, so a root-level compound

    craft_with_claude: {director, by, say, entry, time, world, skills, sources}

`skills` and `sources` (comma-separated) make every block traceable to the technique and the
research behind it: block -> build -> agent or script -> skills -> research doc -> video or data.

travels with the file wherever it is put or shared. `append` adds it (or replaces an earlier
one) by inserting it before the root compound's final TAG_End, without decoding the blocks;
`read` finds it again. Values are strings, or ints for numbers; a missing value is left out.
"""

import gzip
import re
import struct
from pathlib import Path

from .common import DIRECTOR
from .region import parse_nbt

KEY = "craft_with_claude"
END, INT, STRING, COMPOUND = 0, 3, 8, 10
MARK = bytes([COMPOUND]) + struct.pack(">H", len(KEY)) + KEY.encode()


def _string(text: str) -> bytes:
    data = str(text).encode("utf-8")[:65535]
    return struct.pack(">H", len(data)) + data


def tag_bytes(fields: dict) -> bytes:
    """The named compound `craft_with_claude` holding `fields`."""
    body = b""
    for k, v in fields.items():
        if v is None or v == "" or v == []:
            continue
        if isinstance(v, bool) or not isinstance(v, int) or not -2**31 <= v < 2**31:
            body += bytes([STRING]) + _string(k) + _string(", ".join(map(str, v)) if isinstance(v, list) else v)
        else:
            body += bytes([INT]) + _string(k) + struct.pack(">i", v)
    return MARK + body + bytes([END])


def fields(by=None, say=None, entry=None, time=None, world=None, director: str = DIRECTOR,
           skills=None, sources=None) -> dict:
    """The tag's fields, director first. `skills` and `sources` (lists) carry the provenance:
    the skills whose technique went in and the research docs and data those skills cite."""
    return {"director": director, "by": by, "say": say, "entry": entry, "time": time, "world": world,
            "skills": skills, "sources": sources}


def skill_file(skill: str) -> Path | None:
    """A skill's SKILL.md, in the project or a plugin."""
    from .stats import REPO, bare_skill
    name = bare_skill(skill)
    return next(iter([*REPO.glob(f".claude/skills/{name}/SKILL.md"), *REPO.glob(f"plugins/*/skills/{name}/SKILL.md")]),
                None)


def skill_research(skill: str) -> list[str]:
    """The research docs a skill's front matter names (`research:` as a list or `[a, b]`)."""
    path = skill_file(skill)
    if not path:
        return []
    out, inside = [], False
    for line in path.read_text(encoding="utf-8").splitlines()[1:]:
        if line.strip() == "---":
            break
        if m := re.match(r"research:\s*(.*)$", line):
            inside = not m.group(1).strip()
            out += [s.strip() for s in m.group(1).strip("[] ").split(",") if s.strip()]
        elif inside and (m := re.match(r"\s+-\s*(\S+)", line)):
            out.append(m.group(1))
        elif inside and line and not line[0].isspace():
            inside = False
    return out


def provenance(crew, skills=(), sources=()) -> tuple[list[str], list[str]]:
    """(skills, sources) of a build: the skills named plus those each agent in `crew` loads,
    and the sources named plus each agent's research doc and every skill's `research:`.
    A script names its own with --skills/--sources; nothing is lost when no agent placed it."""
    from . import stats
    from .credit_report import research_doc
    from .whomade import agent_type
    sk = [stats.bare_skill(s) for s in skills or ()]
    src = list(sources or ())
    for member in crew or ():
        kind = agent_type(member)
        sk += stats.defined_skills(kind)
        if doc := research_doc(kind.rpartition(":")[2]):
            src.append(str(doc.relative_to(stats.REPO)))
    for s in sk:
        src += skill_research(s)
    return list(dict.fromkeys(sk)), list(dict.fromkeys(src))


def _split(raw: bytes) -> tuple[bytes, dict | None]:
    """(the file without its tag, the tag) of an uncompressed structure file."""
    if not raw or raw[0] != COMPOUND or raw[-1] != END:
        raise ValueError("not a structure file (no root compound)")
    at = raw.rfind(MARK)
    if at <= 0:
        return raw, None
    try:
        tag = parse_nbt(raw[at:-1])  # the tag is the root's last entry: it runs to the final TAG_End
    except (ValueError, IndexError, struct.error):
        return raw, None
    if tag_bytes(tag) != raw[at:-1]:  # a coincidence inside block data, not our tag
        return raw, None
    return raw[:at] + raw[-1:], tag


def with_tag(data: bytes, tag: dict, level: int = 6) -> bytes:
    """A gzip'd (or plain) structure file with the credit tag set, gzip'd."""
    raw = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
    raw, _ = _split(raw)
    return gzip.compress(raw[:-1] + tag_bytes(tag) + raw[-1:], level, mtime=0)


def append(path, tag: dict, level: int = 6) -> None:
    """Write the credit tag into the structure file at `path` (replacing an earlier one)."""
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tagging")
    tmp.write_bytes(with_tag(path.read_bytes(), tag, level))
    tmp.replace(path)


def read(source) -> dict | None:
    """The credit tag of a structure file (a path or its bytes), or None."""
    data = Path(source).read_bytes() if not isinstance(source, (bytes, bytearray)) else bytes(source)
    raw = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
    return _split(raw)[1]
