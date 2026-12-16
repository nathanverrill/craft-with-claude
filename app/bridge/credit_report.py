"""Credit for everyone whose work went in (CLAUDE.md: "Credit everyone whose work went in").

`python3 -m bridge report --credits [--since DATE] [--circuit SLUG] [--md FILE]` reads
logs/turns.jsonl (bridge/stats.py copies Claude Code's transcripts there) and, for each F1
circuit and overall, writes:

- **Agents:** runs, wall time, tokens and tool calls per agent type, and its share of the effort.
  The main session's own turns count as `claude (main session)`.
- **Skills:** how often each was preloaded (from the agent's definition), invoked (Skill tool)
  or read (its files opened), and an effort share *apportioned*: each run's time and tokens split
  evenly across the skills it loaded. Nothing records how much of a skill a run actually used.
- **People and sources:** the person whose technique each agent and skill practises, and what
  their research doc (`docs/<role>/<name>.md`) was studied from.
- **Blocks:** each builder's visible and all-block shares from generators/f1_credits.py, beside
  their share of the effort.

A run belongs to a circuit when its description, its prompt or its `--say` words name the
circuit (the names in generators/f1_credits.py); a run naming two circuits is split evenly.
"""

import importlib.util
import re
from collections import Counter, defaultdict
from pathlib import Path

from . import stats
from .common import DIRECTOR

APP = Path(__file__).resolve().parents[1]
REPO = APP.parent
GITHUB = "https://github.com/nathanverrill/craft-with-claude/blob/main/"
HEADER = ("Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · "
          "Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.")
MAIN = "claude (main session)"
# names the logs use beyond f1_credits.py's own words
ALIASES = {"las_vegas": ("vegas",), "marina_bay": ("singapore",)}


def f1_credits():
    """generators/f1_credits.py, loaded by path (generators/ is not a package)."""
    spec = importlib.util.spec_from_file_location("f1_credits", APP / "generators" / "f1_credits.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def circuits_in(text: str, circuits: dict | None = None) -> list[str]:
    """Every circuit the text names, in f1_credits.py's order. A name must stand as a word,
    so "spawn" is not Spa and "cottage" is not COTA."""
    circuits = circuits if circuits is not None else f1_credits().CIRCUITS
    t, out = (text or "").lower(), []
    for slug, (_, words) in circuits.items():
        for w in (*words, *ALIASES.get(slug, ())):
            tail = r"(?![a-z])" if w[-1].isalpha() else ""
            if re.search(rf"(?:^|[^a-z]){re.escape(w)}{tail}", t):
                out.append(slug)
                break
    return out


# ---- runs --------------------------------------------------------------------

def _tok(models: dict) -> dict:
    t = Counter()
    for m in (models or {}).values():
        t.update(m)
    return {"input": t["input"], "cache": t["cache_write"] + t["cache_read"], "output": t["output"]}


def runs(turns: list[dict], circuits: dict | None = None) -> list[dict]:
    """One row per agent run and per main-session turn: who, effort, skills, docs and circuits."""
    out = []
    for t in turns:
        for who, text, x in [(MAIN, t.get("prompt", ""), t)] + \
                [(a.get("type") or "?", a.get("description") or "", a) for a in t.get("agents", [])]:
            says = x.get("says") or []
            named = circuits_in(" ".join(says), circuits) or circuits_in(text, circuits)
            if who == MAIN and not says and len(named) > 1:
                named = []  # a main-session prompt that lists circuits is planning, not one build's work
            skills = x.get("skills") or {}
            out.append({"agent": who, "seconds": x.get("seconds") or 0, "tokens": _tok(x.get("models")),
                        "tools": sum((x.get("tools") or {}).values()),
                        "preloaded": list(skills.get("preloaded") or []),
                        "invoked": dict(skills.get("invoked") or {}), "read": dict(skills.get("read") or {}),
                        "docs": dict(x.get("docs_read") or {}), "circuits": named,
                        "recorded": "skills" in x, "start": x.get("start") or t.get("start")})
    return out


def scope(rows: list[dict], slug: str | None) -> list[tuple[dict, float]]:
    """(run, weight) for one circuit (None: every run, weight 1)."""
    if slug is None:
        return [(r, 1.0) for r in rows]
    return [(r, 1 / len(r["circuits"])) for r in rows if slug in r["circuits"]]


def tally(scoped: list[tuple[dict, float]]) -> dict:
    agents = defaultdict(lambda: Counter())
    skills = defaultdict(lambda: Counter())
    docs = Counter()
    for r, w in scoped:
        a = agents[r["agent"]]
        a["runs"] += w
        a["seconds"] += w * r["seconds"]
        for k, v in r["tokens"].items():
            a[k] += w * v
        a["tools"] += w * r["tools"]
        loaded = set(r["preloaded"]) | set(r["invoked"]) | set(r["read"])
        for name in r["preloaded"]:
            skills[name]["preloaded"] += w
        for name, n in r["invoked"].items():
            skills[name]["invoked"] += w * n
        for name, n in r["read"].items():
            skills[name]["read"] += w * n
        for name in loaded:  # apportioned evenly: nothing says how much of each was used
            skills[name]["runs"] += w
            skills[name]["seconds"] += w * r["seconds"] / len(loaded)
            skills[name]["tokens"] += w * sum(r["tokens"].values()) / len(loaded)
        for path, n in r["docs"].items():
            if re.match(r"docs/[^/]+/[^/]+\.md$", path) and not path.startswith("docs/changes/"):
                docs[path] += w * n
    total_s = sum(a["seconds"] for a in agents.values())
    total_t = sum(a["input"] + a["cache"] + a["output"] for a in agents.values())
    return {"agents": agents, "skills": skills, "docs": docs, "seconds": total_s, "tokens": total_t}


# ---- people and sources --------------------------------------------------------

def research_doc(name: str) -> Path | None:
    """docs/<role>/<name>.md for an agent's bare name, if there is one."""
    for p in sorted(REPO.glob(f"docs/*/{name}.md")):
        if p.parent.name not in ("changes", "images"):
            return p
    return None


def sources(path: Path) -> dict:
    """Who a research doc studies and what from: the person, the YouTube channel if any,
    and how many videos or sources were read."""
    text = path.read_text()
    title = text.splitlines()[0].lstrip("# ").strip() if text else path.stem
    m = re.search(r"studied from (.+)$", title)
    person = (m.group(1) if m else title.split(" - ")[0]).strip()
    head = text[:3000]
    channel = re.search(r"\[(@[\w.-]+)\]\((https://www\.youtube\.com/[^)]+)\)", head)
    videos = re.search(r"Notes from (?:all )?(\d+) (?:\w+ )?(videos|tutorials)", head)
    m = re.search(r"^## Videos read\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    listed = len(re.findall(r"^\s*(?:[-*] |\| *\S)", m.group(1), re.M)) if m else 0
    m = re.search(r"^## Sources(?: read)?\s*$(.*?)(?=^## |\Z)", text, re.M | re.S)
    body = m.group(1) if m else ""
    items = [ln for ln in body.splitlines()
             if re.match(r"\s*[-*] ", ln) or (re.match(r"\s*\|", ln) and not re.match(r"\s*\|[\s|:-]*\|\s*$", ln))]
    if items and re.match(r"\s*\|", items[0]) and re.search(r"(?i)\|\s*(key|source)\s*\|", items[0]):
        items = items[1:]  # a table's header row
    out = {"person": person, "doc": str(path.relative_to(REPO))}
    if channel:
        out["channel"], out["channel_url"] = channel.group(1), channel.group(2)
    if videos:
        out["videos"], out["video_word"] = int(videos.group(1)), videos.group(2)
    elif listed:
        out["videos"], out["video_word"] = listed, "videos"
    if items:
        out["sources"] = len(items)
    return out


def owner(skill: str, agent_names: set[str]) -> str | None:
    """The agent whose person a skill practises: its name begins with the agent's, and it
    lives beside that agent (same plugin, or both in .claude). Shared formats have none."""
    prefix = skill.split("-")[0]
    if prefix not in agent_names:
        return None
    home = next(iter(REPO.glob(f"plugins/*/skills/{skill}/SKILL.md")), None)
    skill_plugin = home.parts[-4] if home else None
    agent = stats.agent_definition(prefix)
    agent_plugin = agent.parts[-3] if agent and "plugins" in agent.parts else None
    return prefix if skill_plugin == agent_plugin or skill in stats.defined_skills(prefix) else None


def describe_sources(s: dict) -> str:
    bits = []
    if s.get("channel"):
        bits.append(f"[{s['channel']}]({s['channel_url']})")
    if s.get("videos"):
        bits.append(f"{s['videos']} {s['video_word']} read")
    if s.get("sources"):
        bits.append(f"{s['sources']} sources listed")
    bits.append(f"[{s['doc']}]({GITHUB}{s['doc']})")
    return ", ".join(bits)


# ---- the report ------------------------------------------------------------------

def _pct(x: float, total: float) -> str:
    if not total:
        return "-"
    p = 100 * x / total
    return f"{p:.0f}%" if p >= 1 or p == 0 else f"{p:.1f}%" if p >= 0.1 else "<0.1%"


def _n(x: float) -> str:
    return f"{x:,.0f}" if abs(x - round(x)) < 0.05 else f"{x:,.1f}"


def _hours(s: float) -> str:
    return f"{s / 3600:.1f} h" if s >= 3600 else f"{s / 60:.0f} min" if s >= 60 else f"{s:.0f} s"


def section(name: str, t: dict, blocks: dict | None = None) -> list[str]:
    lines = [f"## {name}", ""]
    if not t["agents"]:
        return lines + ["No agent runs or turns found for this in the logs.", ""]
    lines += [f"{_hours(t['seconds'])} of agent and session time (runs overlap, so this is more than the clock "
              f"time), {stats._k(t['tokens'])} tokens.", "",
              "### Agents", "",
              "| Agent | Runs | Time | Tokens in | Cache | Out | Tool calls | % time | % tokens |",
              "|---|---|---|---|---|---|---|---|---|"]
    for who, a in sorted(t["agents"].items(), key=lambda kv: -kv[1]["seconds"]):
        tok = a["input"] + a["cache"] + a["output"]
        lines.append(f"| {who} | {_n(a['runs'])} | {_hours(a['seconds'])} | {stats._k(int(a['input']))} | "
                     f"{stats._k(int(a['cache']))} | {stats._k(int(a['output']))} | {_n(a['tools'])} | "
                     f"{_pct(a['seconds'], t['seconds'])} | {_pct(tok, t['tokens'])} |")
    if t["skills"]:
        lines += ["", "### Skills", "",
                  "Loads: preloaded (in the agent's definition, one per run), invoked (Skill tool) and read "
                  "(its files opened). **Apportioned** shares split each run's time and tokens evenly across "
                  "the skills it loaded: they say a skill was in the room, not how much it was used.", "",
                  "| Skill | Preloaded | Invoked | Read | Runs | % time (apportioned) | % tokens (apportioned) |",
                  "|---|---|---|---|---|---|---|"]
        for skill, s in sorted(t["skills"].items(), key=lambda kv: -kv[1]["seconds"]):
            lines.append(f"| {skill} | {_n(s['preloaded'])} | {_n(s['invoked'])} | {_n(s['read'])} | "
                         f"{_n(s['runs'])} | {_pct(s['seconds'], t['seconds'])} | {_pct(s['tokens'], t['tokens'])} |")
    lines += ["", "### People and sources", ""]
    agent_names = {p.stem for p in REPO.glob(".claude/agents/*.md")} | \
        {p.stem for p in REPO.glob("plugins/*/agents/*.md")}
    people = defaultdict(lambda: {"agents": set(), "skills": set()})
    for who in t["agents"]:
        bare = who.rpartition(":")[2]
        if research_doc(bare):
            people[bare]["agents"].add(who)
    shared = []
    for skill in t["skills"]:
        o = owner(skill, agent_names)
        if o and research_doc(o):
            people[o]["skills"].add(skill)
        else:
            shared.append(skill)
    for key in sorted(people, key=lambda k: -t["agents"].get(k, {}).get("seconds", 0)):
        s = sources(research_doc(key))
        via = sorted(people[key]["agents"]) + sorted(people[key]["skills"])
        a = t["agents"].get(key) or t["agents"].get(next(iter(people[key]["agents"]), ""), Counter())
        share = f" Agent: {_pct(a['seconds'], t['seconds'])} of time." if a else ""
        lines.append(f"- **{s['person']}**, through {', '.join(via)}.{share} Studied from {describe_sources(s)}.")
    rest = sorted(w for w in t["agents"] if w.rpartition(":")[2] not in people)
    if rest:
        lines.append(f"- **Claude**, with no one person's technique: {', '.join(rest)}.")
    if shared:
        lines.append(f"- **This project's shared skills** (formats and methods, not a person's technique): "
                     f"{', '.join(sorted(shared))}.")
    if t["docs"]:
        lines.append("- Research docs read directly: " + ", ".join(
            f"[{p}]({GITHUB}{p}) x{_n(n)}" for p, n in sorted(t["docs"].items(), key=lambda kv: -kv[1])) + ".")
    if blocks:
        lines += ["", "### Blocks beside effort", "",
                  "Block shares from generators/f1_credits.py (all time, each part to the builder who owned it). "
                  "Ground dwarfs design work, so blocks alone are not credit.", "",
                  "| Builder | Visible blocks | All blocks | % time | % tokens |", "|---|---|---|---|---|"]
        vis, allb = blocks["visible"], blocks["all"]
        tv, ta = sum(vis.values()), sum(allb.values())
        for who in sorted(set(vis) | set(allb), key=lambda w: -vis.get(w, 0)):
            a = t["agents"].get(who.lower())
            tok = (a["input"] + a["cache"] + a["output"]) if a else 0
            lines.append(f"| {who} | {_pct(vis.get(who, 0), tv)} | {_pct(allb.get(who, 0), ta)} | "
                         f"{_pct(a['seconds'], t['seconds']) if a else '-'} | {_pct(tok, t['tokens']) if a else '-'} |")
    return lines + [""]


def coordinator_models(turns: list[dict]) -> list[tuple[str, float]]:
    """(model, share of the main session's tokens), largest first: the coordinator's own turns."""
    tok = Counter()
    for t in turns:
        for m, v in (t.get("models") or {}).items():
            if not m.startswith("<"):  # "<synthetic>": no model ran
                tok[m] += sum(v.get(k, 0) for k in ("input", "cache_write", "cache_read", "output"))
    total = sum(tok.values())
    return [(m, n / total) for m, n in tok.most_common()] if total else []


def director_line(turns: list[dict]) -> str:
    """Who directed and who coordinated: the first credit, before any agent."""
    asked = sum(1 for t in turns if t.get("prompt"))
    models = coordinator_models(turns)
    claude = [(m, share) for m, share in models if m.startswith("claude")]
    others = [(m, share) for m, share in models if not m.startswith("claude")]
    coord = ", ".join(f"{m} ({_pct(share, 1)}{' of the main session' + chr(39) + 's tokens' if i == 0 else ''})"
                      for i, (m, share) in enumerate(claude)) or "model not recorded"
    if others:
        coord += (f"; other models in local sessions: {_pct(sum(s for _, s in others), 1)} across {len(others)} "
                  f"(largest {others[0][0]})")
    return (f"Directed by {DIRECTOR}, through his prompts and decisions ({asked:,} turns in logs/turns.jsonl). "
            f"Coordinated by Claude: {coord}. Then the agents with their models, their skills, the people whose "
            "techniques they practise and the sources those were studied from.")


def report(turns: list[dict], circuit: str | None = None, block_tally=None) -> str:
    f1 = f1_credits()
    rows = runs(turns, f1.CIRCUITS)
    if block_tally is None:
        try:
            block_tally = f1.tally()
        except OSError:
            block_tally = ({}, {}, {})
    allb, vis, _ = block_tally
    slugs = [circuit] if circuit else [s for s in f1.CIRCUITS if any(s in r["circuits"] for r in rows)]
    missing = sum(not r["recorded"] for r in rows)
    out = ["# Credits: who and what went into the builds", "", HEADER, "", director_line(turns), "",
           "Effort is wall time and tokens of each agent run and each main-session turn, from Claude Code's "
           "transcripts (logs/turns.jsonl). A run counts toward a circuit when its description, prompt or "
           "`--say` words name it; a run naming two circuits is split evenly between them. Preloaded skills "
           "are credited once per run, not by how much each was used. Tool calls are counted, not timed."]
    if missing:
        out.append(f"\n{missing} of {len(rows)} runs come from transcripts no longer on disk: their effort is "
                   "counted but their skills and research docs are not known.")
    out.append("")
    for slug in slugs:
        name = f1.CIRCUITS.get(slug, (slug,))[0]
        blocks = {"visible": dict(vis.get(slug, {})), "all": dict(allb.get(slug, {}))} if slug in allb else None
        out += section(name, tally(scope(rows, slug)), blocks)
    if not circuit:
        overall_blocks = {"visible": Counter(), "all": Counter()}
        for s in allb:
            overall_blocks["visible"].update(vis.get(s, {}))
            overall_blocks["all"].update(allb[s])
        out += section("Overall (every request in the period)", tally(scope(rows, None)),
                       overall_blocks if allb else None)
    return "\n".join(out).rstrip() + "\n"
