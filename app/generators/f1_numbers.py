"""The F1 project by the numbers: circuits, builders, agents, skills, sources, blocks, hours, tokens.

Run from app/: `python3 generators/f1_numbers.py [--out logs/f1-by-the-numbers.md]`.

Reads only the project's own records: logs/events.jsonl (every placement and the blocks it set),
logs/credits_backfill.jsonl (who signed each placement), logs/turns.jsonl (every turn and agent
run, with its time, tokens, tool calls and skills), the research docs (docs/<role>/<name>.md),
the agent and skill definitions, the circuit generators and the release's credit record.
The output goes to logs/ (gitignored): it holds per-session figures, which stay local.
"""
import collections
import datetime
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
REPO = APP.parent
sys.path.insert(0, str(APP))
sys.path.insert(0, str(APP / "generators"))
from f1_credits import CIRCUITS  # noqa: E402
from bridge.credit_report import sources, research_doc  # noqa: E402

WORLD = "world-v10"
BUILDERS = {"scar": "Scar (Goodtimeswithscar)", "synn0": "synn0", "bdubs": "BdoubleO100", "pearl": "PearlescentMoon",
            "rage": "RagePlaysGames", "zonex": "zOnex", "keralis": "Keralis", "grian": "Grian", "rizzial": "Rizzial",
            "kobe": "Rok Žgalin Kobe", "tinybrick": "Tiny Brick City", "tyler": "Wayne R. Tyler", "mead": "Syd Mead",
            "claude": "Claude (coordinator's own scripts)"}


AIR = {"air", "cave_air", "void_air"}
# Bulk rock under the surface: not written under the surface-only rule (WORLD_CONFIG.md), so left
# out of every count here. Same rule as f1_credits.py's "visible" blocks.
ROCK = {"stone", "deepslate", "bedrock", "dirt", "granite", "diorite", "andesite", "tuff"}
DEEP = re.compile(r"(?i)\bdeep|fill hollow|deepfill|to bedrock")


def surface(block: str) -> bool:
    b = block.split("[")[0]
    return b not in AIR and b not in ROCK and not b.endswith("_ore")


def ts(s: str) -> float:
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def circuit_of(text: str) -> str | None:
    t = (text or "").lower()
    for slug, (_, words) in CIRCUITS.items():
        if any(w in t for w in words):
            return slug
    return None


def fmt(n: float, d: int = 0) -> str:
    return f"{n:,.{d}f}"


def mil(n: float) -> str:
    return f"{n / 1e6:,.1f} M" if n >= 1e6 else fmt(n)


def pct(x: float, tot: float) -> str:
    return "-" if not tot else (f"{100 * x / tot:.0f}%" if 100 * x / tot >= 1 else "<1%")


def table(head: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def main() -> None:
    out_path = APP / (sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "logs/f1-by-the-numbers.md")

    # ---- placements and blocks -------------------------------------------------------
    # Who made what: the credit records (one or more per placement, each with its cells, circuit,
    # layer and signer). Block kinds and timing come from the event log, where it has them.
    blocks_by = collections.Counter()           # (circuit, builder) -> surface blocks
    layer_blocks = collections.Counter()        # (circuit, layer) -> surface blocks
    entries = collections.defaultdict(set)      # circuit -> placements
    entries_by_builder = collections.defaultdict(set)
    who_of = {}                                 # entry -> (circuit, builder, layer)
    written = 0                                 # every cell the builders' placements wrote
    for line in (APP / "logs/credits_backfill.jsonl").open():
        r = json.loads(line)
        c = r.get("circuit") or "atlas and other"
        builder = (r.get("by") or "unknown").split("-")[0]
        who_of.setdefault(r["entry"], (c, builder, r.get("layer") or "other"))
        entries[c].add(r["entry"])
        entries_by_builder[builder].add(r["entry"])
        written += r.get("cells") or 0
    signed = set(who_of)
    t0 = None
    t_last = None
    kinds = collections.Counter()
    kinds_by_circuit = collections.defaultdict(collections.Counter)
    unsigned = collections.Counter()            # coordinator passes outside the credit records
    dropped = collections.Counter()
    commands = errors = 0
    place_seconds = 0.0
    for line in (APP / "logs/events.jsonl").open():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("world") != WORLD:
            continue
        t0 = t0 or ts(e["ts"])
        if e.get("kind") != "blocks":
            continue
        t_last = ts(e["ts"])
        words = e.get("say") or e.get("label") or ""
        c = circuit_of(words) or "atlas and other"
        cells = e.get("cells") or {}
        fill_pass = bool(DEEP.search(words))
        keep = {} if fill_pass else {k: v for k, v in cells.items() if surface(k)}
        n = sum(keep.values())
        dropped["blocks"] += sum(v for k, v in cells.items() if k.split("[")[0] not in AIR) - n
        dropped["air"] += sum(v for k, v in cells.items() if k.split("[")[0] in AIR)
        if e.get("entry") in who_of:
            c, builder, layer = who_of[e.get("entry")]
            blocks_by[(c, builder)] += n
            layer_blocks[(c, layer)] += n
        elif n:
            unsigned[(c, re.sub(r" under .*| [A-Z]{3}:.*", "", words)[:40])] += n
        for k, v in keep.items():
            kinds[k] += v
            kinds_by_circuit[c][k] += v
        if fill_pass:
            dropped["fill_seconds"] += float(e.get("seconds") or 0)
            continue
        commands += int(e.get("commands") or 0)
        errors += int(e.get("errors") or 0)
        place_seconds += float(e.get("seconds") or 0)

    # ---- agent runs and turns -------------------------------------------------------
    runs = []
    coord = collections.Counter()
    coord_models = collections.Counter()
    for line in sorted((APP / "logs/research").glob("turns.v*.jsonl"))[-1].open():  # the newest dataset version
        d = json.loads(line)
        if (d.get("start") or 0) < t0:
            continue
        coord["turns"] += 1
        coord["seconds"] += d.get("seconds") or 0
        for m, u in (d.get("models") or {}).items():
            coord_models[m] += u.get("output", 0) + u.get("input", 0) + u.get("cache_write", 0)
            coord["input"] += u.get("input", 0) + u.get("cache_write", 0)
            coord["output"] += u.get("output", 0)
            coord["cache_read"] += u.get("cache_read", 0)
            coord["calls"] += u.get("calls", 0)
        coord["tools"] += sum((d.get("tools") or {}).values())
        for a in d.get("agents") or []:
            typ = a.get("subagent_type") or a.get("type") or "unknown"
            mods = a.get("models") or {}
            sk = a.get("skills") or {}
            skills = set(sk.get("preloaded") or []) | set(sk.get("invoked") or {}) | set(sk.get("read") or {})
            runs.append({
                "type": typ, "desc": a.get("description") or "", "seconds": a.get("seconds") or 0,
                "in": sum(u.get("input", 0) + u.get("cache_write", 0) for u in mods.values()),
                "out": sum(u.get("output", 0) for u in mods.values()),
                "cache": sum(u.get("cache_read", 0) for u in mods.values()),
                "calls": sum(u.get("calls", 0) for u in mods.values()),
                "tools": sum((a.get("tools") or {}).values()), "toolset": a.get("tools") or {},
                "models": sorted(m for m in mods if not m.startswith("<")), "skills": skills,
                "circuit": circuit_of(a.get("description")),
                "files": len(a.get("files_changed") or []),
            })

    def kind_of(r):
        if r["type"] in BUILDERS and r["type"] not in ("kobe", "tinybrick", "tyler", "mead"):
            return "Circuit builders"
        dl = r["desc"].lower()
        if "setup" in dl or "map data" in dl:
            return "Circuit setup (map data, plans, generators)"
        if any(w in dl for w in ("lego", "kobe", "tyler", "tiny brick", "brick")):
            return "LEGO agents and models"
        if r["type"] == "web-fetch":
            return "Web research"
        return "Tools, credit and provenance"
    fill_runs = [r for r in runs if DEEP.search(r["desc"]) or "bedrock" in r["desc"].lower()]
    runs = [r for r in runs if r not in fill_runs]
    for r in runs:
        r["kind"] = kind_of(r)

    # ---- research ------------------------------------------------------------------
    research = {}
    for b in BUILDERS:
        p = research_doc(b) if b != "claude" else None
        if p:
            research[b] = sources(p)

    # ---- definitions on disk ---------------------------------------------------------
    agent_files = list(REPO.glob(".claude/agents/*.md")) + list(REPO.glob("plugins/*/agents/*.md"))
    skill_files = list(REPO.glob(".claude/skills/*/SKILL.md")) + list(REPO.glob("plugins/*/skills/*/SKILL.md"))
    docs = [p for p in REPO.glob("docs/*/*.md") if p.parent.name not in ("changes", "images")]
    all_research = [sources(p) for p in docs]
    gen_dir = APP / "generators/circuits"
    gens = {c.name: list(c.glob("*")) for c in gen_dir.iterdir() if c.is_dir()} if gen_dir.exists() else {}
    release = json.loads((APP / "releases/f1-v1.credits.json").read_text())

    # ---- write ---------------------------------------------------------------------
    L = []
    w = L.append
    total_blocks = sum(blocks_by.values())
    builder_runs = [r for r in runs if r["kind"] == "Circuit builders"]
    hrs = lambda rs: sum(r["seconds"] for r in rs) / 3600  # noqa: E731
    tok = lambda rs: sum(r["in"] + r["out"] for r in rs)  # noqa: E731
    w("# F1 circuits: by the numbers")
    w("")
    w("> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.")
    w("")
    w("**Surface only.** Every block count here leaves out the bulk rock under the circuits (stone, deepslate, bedrock, dirt, "
      "granite, diorite, andesite, tuff, ores) and the deep-fill passes, which the world's rules no longer allow: only the surface "
      "and what holds it up are written. The rule is by block kind, so some shallow filler made of those blocks is left out too.")
    w("")
    w(f"Generated {datetime.date.today().isoformat()} by `app/generators/f1_numbers.py` from the project's own logs, for world `{WORLD}` "
      "(the F1 world) from its first event on. Agent hours add up runs that went on side by side, so they exceed the calendar time. "
      "Tokens are input plus output (cache reads listed apart: they are re-reads of context, billed far lower).")
    w("")
    w("## Headline")
    w("")
    w(table(["Measure", "Value"], [
        ["Circuits built at real size", f"{len([c for c in CIRCUITS if entries.get(c)])} (the 2027 calendar plus Rwanda's proposed Bugesera circuit)"],
        ["Surface blocks placed by the builders (what people see and what holds it up)", fmt(total_blocks)],
        ["Surface blocks from the coordinator's own scripts (atlas, markers, fixes)", fmt(sum(unsigned.values()))],
        ["Discarded: bulk rock and deep fills (not counted anywhere below)", fmt(dropped["blocks"])],
        ["Discarded: air written to clear space", fmt(dropped["air"])],
        ["Placements (signed batches of blocks)", fmt(len(signed))],
        ["Placements in the F1 v1 credit fingerprint", fmt(release["leaves"])],
        ["Block commands sent to the server", fmt(commands)],
        ["Different kinds of block used", fmt(len(kinds))],
        ["Builder agents (people whose technique was practised) on the circuits", len({r['type'] for r in builder_runs})],
        ["Agent runs since the F1 world began (deep-fill tooling left out)", fmt(len(runs))],
        ["Discarded: agent runs that built deep-fill tooling", f"{len(fill_runs)} runs, {fmt(sum(r['seconds'] for r in fill_runs) / 3600, 1)} hours, {mil(sum(r['in'] + r['out'] for r in fill_runs))} tokens"],
        ["Agent hours (all runs, side by side added up)", fmt(hrs(runs), 1)],
        ["Builder agent hours", fmt(hrs(builder_runs), 1)],
        ["Agent tokens, input + output", mil(tok(runs))],
        ["Agent cache-read tokens", mil(sum(r['cache'] for r in runs))],
        ["Agent tool calls", fmt(sum(r['tools'] for r in runs))],
        ["Coordinator (main session) turns", fmt(coord['turns'])],
        ["Coordinator working hours (turn time)", fmt(coord['seconds'] / 3600, 1)],
        ["Coordinator tokens, input + output", mil(coord['input'] + coord['output'])],
        ["Coordinator tool calls", fmt(coord['tools'])],
        ["Calendar time, first F1 event to last placement", f"{(t_last - t0) / 3600:,.0f} hours"],
        ["Seconds spent writing blocks (fill passes left out)", fmt(place_seconds)],
        ["Seconds the deep-fill passes took (discarded)", fmt(dropped["fill_seconds"])],
        ["Circuit generator and plan files committed", fmt(sum(len(v) for v in gens.values()))],
    ]))
    w("")

    # by circuit
    w("## By circuit")
    w("")
    rows = []
    for c, (name, _) in sorted(CIRCUITS.items(), key=lambda kv: -sum(v for (cc, _), v in blocks_by.items() if cc == kv[0])):
        b = sum(v for (cc, _), v in blocks_by.items() if cc == c)
        lay = {k: v for (cc, k), v in layer_blocks.items() if cc == c}
        who = sorted(((v, bb) for (cc, bb), v in blocks_by.items() if cc == c), reverse=True)
        crs = [r for r in runs if r["circuit"] == c]
        rows.append([name, mil(b), fmt(len(entries.get(c, ()))),
                     ", ".join(f"{bb} {pct(v, b)}" for v, bb in who[:4]),
                     " · ".join(f"{k} {pct(v, b)}" for k, v in sorted(lay.items(), key=lambda x: -x[1])),
                     len(crs), fmt(hrs(crs), 1), mil(tok(crs)), len(gens.get(c, []))])
    w(table(["Circuit", "Blocks", "Placements", "Builders by blocks", "Layers", "Agent runs", "Agent hours", "Tokens", "Generator files"], rows))
    w("")
    w("Agent runs, hours and tokens count the runs whose task names the circuit; runs that covered a whole region (\"Setup Asia-Pacific circuits\") are in the setup totals below, not here.")
    w("")

    # by builder
    w("## By builder (the person whose technique the agent practised)")
    w("")
    rows = []
    for bb in sorted({k for (_, k) in blocks_by} | {r["type"] for r in builder_runs}, key=lambda x: -sum(v for (_, k), v in blocks_by.items() if k == x)):
        b = sum(v for (_, k), v in blocks_by.items() if k == bb)
        rs = [r for r in builder_runs if r["type"] == bb]
        circ = sorted({c for (c, k) in blocks_by if k == bb and c in CIRCUITS})
        s = research.get(bb, {})
        rows.append([BUILDERS.get(bb, bb), mil(b), pct(b, total_blocks), fmt(len(entries_by_builder.get(bb, ()))), len(circ),
                     len(rs), fmt(hrs(rs), 1), mil(tok(rs)), fmt(sum(r['tools'] for r in rs)),
                     s.get("videos", "-"), s.get("channel", "-")])
    w(table(["Builder", "Blocks", "Share", "Placements", "Circuits", "Runs", "Agent hours", "Tokens", "Tool calls", "Videos studied", "Channel"], rows))
    w("")
    w("Which circuits each builder worked on:")
    w("")
    for bb in sorted({k for (_, k) in blocks_by}):
        circ = sorted((CIRCUITS[c][0] for (c, k) in blocks_by if k == bb and c in CIRCUITS))
        if circ:
            w(f"- **{BUILDERS.get(bb, bb)}:** {', '.join(circ)}")
    w("")

    # builder x circuit matrix
    w("## Builder by circuit (blocks)")
    w("")
    bl = sorted({k for (_, k) in blocks_by if k != "unknown"})
    rows = []
    for c, (name, _) in CIRCUITS.items():
        rows.append([name] + [mil(blocks_by.get((c, bb), 0)) if blocks_by.get((c, bb)) else "" for bb in bl])
    w(table(["Circuit"] + bl, rows))
    w("")

    # agent work by kind
    w("## Agent work by kind")
    w("")
    rows = []
    for k in sorted({r["kind"] for r in runs}):
        rs = [r for r in runs if r["kind"] == k]
        rows.append([k, len(rs), fmt(hrs(rs), 1), mil(sum(r['in'] for r in rs)), mil(sum(r['out'] for r in rs)),
                     mil(sum(r['cache'] for r in rs)), fmt(sum(r['tools'] for r in rs)), fmt(sum(r['files'] for r in rs))])
    rows.append(["**All**", len(runs), fmt(hrs(runs), 1), mil(sum(r['in'] for r in runs)), mil(sum(r['out'] for r in runs)),
                 mil(sum(r['cache'] for r in runs)), fmt(sum(r['tools'] for r in runs)), fmt(sum(r['files'] for r in runs))])
    w(table(["Kind", "Runs", "Hours", "Input tokens", "Output tokens", "Cache reads", "Tool calls", "Files changed"], rows))
    w("")
    w("Every agent run, longest first:")
    w("")
    rows = [[r["type"], r["desc"], fmt(r["seconds"] / 3600, 2), mil(r["in"] + r["out"]), fmt(r["tools"]), ", ".join(r["models"]) or "-"]
            for r in sorted(runs, key=lambda r: -r["seconds"])]
    w(table(["Agent", "Task", "Hours", "Tokens", "Tool calls", "Model"], rows))
    w("")

    # tools
    w("## Tools the agents used")
    w("")
    tc = collections.Counter()
    for r in runs:
        tc.update(r["toolset"])
    w(table(["Tool", "Calls"], [[k, fmt(v)] for k, v in tc.most_common()]))
    w("")

    # models
    w("## Models")
    w("")
    mc = collections.Counter()
    for r in runs:
        for m in r["models"]:
            if not m.startswith("<"):
                mc[m] += 1
    w(table(["Model", "Agent runs"], [[k, v] for k, v in mc.most_common()]))
    w("")
    w("Coordinator tokens by model: " + "; ".join(f"{m} {mil(v)}" for m, v in coord_models.most_common() if not m.startswith("<")))
    w("")
    w("From the F1 v1 credit record (placements): coordinator model " + "; ".join(f"{k} {fmt(v)}" for k, v in release["models"]["coordinator"].items())
      + ". Agent model " + "; ".join(f"{k} {fmt(v)}" for k, v in release["models"]["agents"].items()) + ".")
    w("")

    # skills
    w("## Skills used by the agents on this work")
    w("")
    sc = collections.Counter()
    for r in runs:
        sc.update(r["skills"])
    w(table(["Skill", "Agent runs that used it"], [[k, v] for k, v in sc.most_common()]))
    w("")

    # research
    w("## Research behind the builders")
    w("")
    rows = [[BUILDERS.get(b, b), s.get("channel", "-"), s.get("videos", "-"), s.get("sources", "-"), s["doc"]] for b, s in research.items()]
    w(table(["Person", "YouTube channel", "Videos studied", "Sources listed", "Research notes"], rows))
    w("")
    w(f"Across the whole project: {len(agent_files)} agents and {len(skill_files)} skills defined, "
      f"{len(docs)} research documents, {fmt(sum(s.get('videos', 0) for s in all_research))} videos or tutorials studied, "
      f"{fmt(sum(s.get('sources', 0) for s in all_research))} other sources listed, "
      f"{len([s for s in all_research if s.get('channel')])} YouTube channels.")
    w("")

    # blocks
    w("## Blocks by kind")
    w("")
    w("The 40 most-used surface blocks:")
    w("")
    w(table(["Block", "Count", "Share"], [[k, mil(v), pct(v, sum(kinds.values()))] for k, v in kinds.most_common(40)]))
    w("")
    w("The most-used block on each circuit:")
    w("")
    w(table(["Circuit", "Top blocks"], [[CIRCUITS.get(c, (c,))[0], ", ".join(f"{k} {pct(v, sum(cnt.values()))}" for k, v in cnt.most_common(4))]
                                        for c, cnt in sorted(kinds_by_circuit.items())]))
    w("")

    w("## The coordinator's own scripts (surface blocks)")
    w("")
    w("Surface blocks placed by scripts the coordinator wrote, outside the builders' credit records (fill passes discarded):")
    w("")
    w(table(["Circuit", "Pass", "Blocks"], [[CIRCUITS.get(c, (c,))[0], what, mil(v)] for (c, what), v in unsigned.most_common()]))
    w("")

    # release + lego
    w("## Release and provenance")
    w("")
    w(table(["Measure", "Value"], [
        ["Release", release["release"]], ["World", release["world"]], ["Credit fingerprint (Merkle root)", f"`{release['root']}`"],
        ["Leaves (placements)", fmt(release["leaves"])],
        ["Agent instances credited", len(release["makers"])],
        ["Errors reported by the server while placing", fmt(errors)],
    ]))
    w("")
    w("## LEGO")
    w("")
    lego = []
    for f in sorted((APP / "out").glob("*.credits.json")):
        try:
            d = json.loads(f.read_text())
        except ValueError:
            continue
        if d.get("parts_total"):
            lego.append([d.get("model"), fmt(d["parts_total"]), d.get("built_by") or d.get("designed_by") or "-", d.get("source") or "-"])
    w(table(["Model", "Parts", "Made by", "Source"], lego))
    w("")
    out_path.write_text("\n".join(L) + "\n")
    print(f"Wrote {out_path.relative_to(APP)}: {len(L)} lines")


if __name__ == "__main__":
    main()
