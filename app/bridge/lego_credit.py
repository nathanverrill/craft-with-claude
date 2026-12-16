"""Who made each part of a LEGO model, and what the model was made from.

A `.brick` file says where it came from in `# key: value` comment lines near its top:

    # source: box 2165 63 10847 2292 163 10974     (or: build #12 / build #12, box ... / file app/builds/x.nbt)
    # world: world-v10
    # shrink: 3x each way, to fit 1,500 parts      (a conversion with --budget; `none` at full size)
    # directed by: Nathan Verrill
    # designed by: kobe                            (a LEGO agent that designed it in parts)
    # built by: scar, rage, keralis, grian         (who made the source in the world)

and a part line may end with its credit, `# credit: scar 4 studs, rage 2 studs`.

A conversion (`bridge lego --box/--build/<grid or .nbt>`) knows which cells of the build each
part stands for (with --budget, each of its studs stands for a k x k x k group). Each cell's maker
comes from `whomade` (one bulk lookup for all the cells, not one per cell): the agent who placed
it, "claude" for the coordinator's own scripts, "game" for what the world generator made. A
part's studs are shared among the makers of the cells under them. A designed `.brick` credits
every part to its designer, and the source as a whole to the makers it names.

The credit goes three places: the brick file (header and `# credit:` on each part), the LDraw
file (`0 // credit: ...` before each part), and `app/out/<name>.credits.json`: the director first,
each maker's studs and parts with their full credit chain once, and each part's makers.
"""

import json
import re
from pathlib import Path

from .common import DIRECTOR

KEYS = ("source", "world", "shrink", "directed by", "designed by", "built by")
HEAD = re.compile(r"^\s*#\s*(" + "|".join(KEYS) + r")\s*:\s*(.*?)\s*$", re.I)
BOX = r"box -?\d+ -?\d+ -?\d+ -?\d+ -?\d+ -?\d+"
SOURCE = re.compile(rf"^(?:(?:build #\d+(?:\s*,\s*#\d+)*|{BOX}|file \S.*?)(?:\s*[,;]\s*|$))+$", re.I)
CREDIT = re.compile(r"([^,]+?)\s+(\d+(?:\.\d+)?)\s+studs?\b")


def header(text: str) -> tuple[dict, list[str]]:
    """({key: value} from a brick file's `# key: value` lines, problems). Keys are lower case."""
    out, problems = {}, []
    for n, raw in enumerate(text.splitlines(), 1):
        m = HEAD.match(raw)
        if not m:
            continue
        key, value = m.group(1).lower(), m.group(2)
        if key == "source" and not SOURCE.match(value):
            problems.append(f"line {n}: a source is `box X1 Y1 Z1 X2 Y2 Z2`, `build #N` (several: `build #3, #4`) "
                            f"or `file <path>`, not '{value}'")
            continue
        out[key] = f"{out[key]}; {value}" if key in out and key == "source" else value
    return out, problems


def boxes(source: str) -> list[list[int]]:
    """The world boxes a source names."""
    return [list(map(int, m.split()[1:])) for m in re.findall(BOX, source or "", re.I)]


def credit_text(credit: dict) -> str:
    """{maker: studs} as `scar 4 studs, rage 2 studs`, most first."""
    return ", ".join(f"{m} {round(n, 1):g} stud{'' if round(n, 1) == 1 else 's'}"
                     for m, n in sorted(credit.items(), key=lambda kv: (-kv[1], kv[0])) if round(n, 1) > 0)


def parse_credit(text: str) -> dict:
    return {m.group(1).strip(): float(m.group(2)) for m in CREDIT.finditer(text or "")}


def studs(part) -> int:
    dx, dz = part.size
    return dx * dz


# ---- a conversion: cells to makers --------------------------------------------------------

def share(covers: list[dict], members: dict | None, maker_of: dict) -> list[dict]:
    """Each part's {maker: studs}. covers: the cells each part stands for, with its studs on each;
    members: {shrunk cell: [cells of the build]} when the build was shrunk; maker_of: {cell:
    (makers...)}. A stud over a group is shared evenly among the group's cells, a cell's share
    evenly among its makers."""
    out = []
    for cover in covers:
        got: dict = {}
        for cell, n in cover.items():
            cells = (members or {}).get(cell) or [cell]
            for c in cells:
                who = maker_of.get(c) or ("unknown",)
                for w in who:
                    got[w] = got.get(w, 0) + n / len(cells) / len(who)
        out.append(got)
    return out


def file_makers(path: str | None) -> tuple[tuple[str, ...], list[str]]:
    """(makers, their chain) for a converted grid or .nbt: its credit tag, else the newest
    placement logged from that file."""
    from . import credit_tag, whomade
    by: list[str] = []
    if path and path.endswith(".nbt"):
        try:
            tag = credit_tag.read(path) or {}
        except (OSError, ValueError):
            tag = {}
        by = [b.strip() for b in str(tag.get("by") or "").split(",") if b.strip()]
    if not by and path:
        index = whomade.build_index()
        mine = [it for it in index["items"] if it.get("file") and whomade.resolve(it["file"])
                and whomade.resolve(it["file"]).resolve() == Path(path).resolve()]
        if mine:
            by = whomade.signers(index, mine[-1])[0]
    kinds = tuple(dict.fromkeys(whomade.agent_type(b) for b in by)) or ("unknown",)
    return kinds, [f"Directed by {DIRECTOR}"] + [line for b in by for line in whomade.agent_lines(b)]


def conversion(info: dict, parts: list) -> tuple[list[dict], dict]:
    """(each part's {maker: studs}, {maker: full credit chain}) for a converted build."""
    from . import stats, whomade
    covers, members = info["covers"], info.get("groups")
    needed = {c for cover in covers for cell in cover for c in ((members or {}).get(cell) or [cell])}
    if info.get("local"):
        kinds, lines = file_makers(info.get("file"))
        return share(covers, members, {c: kinds for c in needed}), {k: lines for k in kinds}
    lo, cells = info["lo"], info["cells"]
    point = {c: (c[0] + lo[0], c[1] + lo[1], c[2] + lo[2]) for c in needed}
    index = whomade.build_index()
    found = whomade.find_many(index, point.values(), info.get("world"), {point[c]: cells[c] for c in needed})
    turns = stats.read(stats.TURNS)
    cache, maker_of, biggest = {}, {}, {}
    for c, p in point.items():
        how, item = found[p]
        who = whomade.makers(index, how, item, turns, cache)
        maker_of[c] = who
        key = (item or {}).get("ts"), (item or {}).get("say")
        for w in who:
            tally = biggest.setdefault(w, {})
            n = tally.get(key, (0,))[0]
            tally[key] = (n + 1, how, item, c)
    chains = {}
    for w, tally in biggest.items():  # each maker's chain once, from its placement with the most cells here
        _, how, item, c = max(tally.values(), key=lambda v: v[0])
        chains[w] = whomade.chain(index, how, item, cells[c], point[c], turns)
    return share(covers, members, maker_of), chains


# ---- a designed model ------------------------------------------------------------------------

def designed(head: dict, parts: list) -> tuple[list[dict], dict]:
    """(each part's {maker: studs}, chains) for a `.brick` file: a part's own `# credit:`, else
    its designer for all its studs; else nothing is claimed."""
    from . import whomade
    designer = (re.match(r"[\w:.-]*", (head.get("designed by") or "").strip()) or [""])[0]  # its first name: `kobe (...)`
    per = []
    for p in parts:
        own = parse_credit(getattr(p, "credit", ""))
        per.append(own or ({designer: studs(p)} if designer else {}))
    makers = {m for d in per for m in d}
    chains = {m: [f"Directed by {head.get('directed by') or DIRECTOR}", "  -> coordinated by Claude"]
              + (whomade.agent_lines(m) if m not in ("game", "unknown") else []) for m in sorted(makers)}
    return per, chains


# ---- the record --------------------------------------------------------------------------------

def order(parts: list) -> list[int]:
    """The parts' indices in file order: by plate level, then z, then x (the .ldr and .brick order)."""
    return sorted(range(len(parts)), key=lambda i: (parts[i].y, parts[i].z, parts[i].x, i))


def record(name: str, parts: list, per: list[dict], chains: dict, head: dict, extra: dict | None = None) -> dict:
    """The credits file: director first, makers with totals and chains, then every part."""
    from .credit_report import HEADER
    totals: dict = {}
    for p, d in zip(parts, per):
        for m, n in d.items():
            t = totals.setdefault(m, {"maker": m, "studs": 0.0, "parts": 0, "parts_alone": 0})
            t["studs"] += n
            t["parts"] += 1
            t["parts_alone"] += len(d) == 1
    makers = sorted(totals.values(), key=lambda t: (-t["studs"], t["maker"]))
    for t in makers:
        t["studs"] = round(t["studs"], 1)
        t["chain"] = chains.get(t["maker"], [])
    single = sum(1 for d in per if len(d) == 1)
    return {
        "notice": HEADER,
        "directed_by": head.get("directed by") or DIRECTOR,
        "model": name,
        **{k.replace(" ", "_"): v for k, v in head.items() if k != "directed by"},
        **(extra or {}),
        "parts_total": len(parts), "parts_single_maker": single,
        "parts_mixed": sum(1 for d in per if len(d) > 1), "parts_uncredited": sum(1 for d in per if not d),
        "makers": makers,
        "parts": [{"index": n, "part": parts[i].part.number, "colour": parts[i].colour,
                   "x": parts[i].x, "y": parts[i].y, "z": parts[i].z,
                   "credit": {m: round(v, 1) for m, v in sorted(per[i].items(), key=lambda kv: -kv[1])}}
                  for n, i in enumerate(order(parts), 1)],
    }


def write(path: Path, rec: dict) -> None:
    path.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def summary(rec: dict) -> str:
    tops = ", ".join(f"{t['maker']} {t['studs']:,g} studs" for t in rec["makers"][:8])
    return (f"Credit: directed by {rec['directed_by']}; {rec['parts_single_maker']:,} parts by one maker, "
            f"{rec['parts_mixed']:,} shared" + (f", {rec['parts_uncredited']:,} uncredited" if rec["parts_uncredited"] else "")
            + (f"; {tops}" if tops else ""))
