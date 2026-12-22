"""Measurements derived from the research data, each file kept apart from the observed records.

    python3 -m bridge stats derive

Reads logs/research/turns.v*.jsonl (newest), logs/events.jsonl, the transcripts' cost records and
docs/reviews/, and writes to logs/research/:

  cost_basis.v1.json       how costs are estimated: Claude Code's own per-session figure, shared
                           among turns by weighted tokens (API-equivalent, not what was paid)
  requests.v1.jsonl        one game request each: OBSERVED times and links (turn, builds, outcome,
                           undo), and ESTIMATED API-equivalent cost of its turn and agents
  inferred.v1.jsonl        per turn, rule-based labels (correction, retry, accepting or rejecting
                           words): guesses, never facts
  ratings_critic.v1.jsonl  AI critic agents' scores, from docs/reviews/
  ratings_human.v1.jsonl   people's ratings, only from an export placed at
                           logs/research/ratings_human.export.jsonl (none is collected by asking)
"""

import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from . import stats

RULES = "rules/1"


def _ts(iso: str) -> float:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def _rows(path: Path):
    if path.exists():
        for line in path.open():
            try:
                yield json.loads(line)
            except ValueError:
                continue


FIELDS = ("input", "cache_write", "cache_read", "output")
WEIGHT = {"input": 1, "cache_write": 1.25, "cache_read": 0.1, "output": 5}  # usual relative token prices
LOCAL = re.compile(r"^(craft-|gpt-oss|openai/|deepseek|nvidia/|qwen|llama|phi)", re.I)  # priced by Claude Code at a placeholder rate


def weight(u: dict) -> float:
    return sum((u.get(f) or 0) * w for f, w in WEIGHT.items())


def session_costs(cost_rows: list[dict]) -> dict:
    """{session: {model: costUSD}} as Claude Code recorded it (its API-equivalent figure);
    local models left out: Claude Code prices them at a placeholder rate."""
    return {r["sessionId"]: {m: u["costUSD"] for m, u in (r.get("modelUsage") or {}).items()
                             if (u.get("costUSD") or 0) > 0 and not LOCAL.match(m)}
            for r in cost_rows if r.get("sessionId")}


def allocate(turns: list[dict], costs: dict) -> dict:
    """{(session, turn): usd}: each session's recorded cost per model shared among its turns (and
    their agents) by weighted tokens. Session totals match Claude Code's figure; the split is an estimate."""
    totals = defaultdict(float)
    parts = []
    for t in turns:
        for owner in [t] + list(t.get("agents") or []):
            for m, u in (owner.get("models") or {}).items():
                w = weight(u)
                totals[t["session"], m] += w
                parts.append(((t["session"], t["turn"]), t["session"], m, w))
    out = defaultdict(float)
    for key, session, m, w in parts:
        cost = (costs.get(session) or {}).get(m)
        if cost and totals[session, m]:
            out[key] += cost * w / totals[session, m]
    return out


CORRECTION = re.compile(r"^\s*(no\b|nope|not\b|wrong|still\b|again\b|that's not|thats not|undo|revert|fix\b|"
                        r"broken|you're|why (is|are|did)|instead\b|stop\b)", re.I)
ACCEPT = re.compile(r"^\s*(yes|yep|great|perfect|good|nice|looks good|love it|that works|ok(ay)?)\b[.!]*\s*$", re.I)
REJECT = re.compile(r"\b(still (broken|fucked|wrong)|doesn't work|does not work|nope|that's wrong|not right)\b", re.I)


def infer(turns: list[dict]) -> list[dict]:
    """Rule-based labels per human turn: guesses, kept apart from the observed rows."""
    out, by_session = [], defaultdict(list)
    for t in turns:
        if t.get("input_class") in ("human", "mixed"):
            by_session[t["session"]].append(t)
    for session, ts in by_session.items():
        ts.sort(key=lambda t: t["start"])
        seen = {}
        for i, t in enumerate(ts):
            text = (t.get("prompt") or "").strip()
            flat = " ".join(text.lower().split())
            prev = ts[i - 1] if i else None
            follow = bool(prev and t["start"] - (prev.get("end") or prev["start"]) < 1800)
            retry_of = seen.get(flat) if len(flat) > 8 else None
            out.append({"session": session, "turn": t["turn"], "rules": RULES, "inferred": True,
                        "follow_up": follow,
                        "correction": bool(follow and CORRECTION.search(text)),
                        "retry_of": retry_of,
                        "accepting_words": bool(ACCEPT.search(text)),
                        "rejecting_words": bool(REJECT.search(text))})
            seen.setdefault(flat, t["turn"])
    return out


SCORE = re.compile(r"(?i)\b(?:accuracy\s+)?score:?\s*\**\s*([0-9]+(?:\.[0-9]+)?)\s*/\s*10")


def critic_ratings(reviews: Path) -> list[dict]:
    out = []
    for f in sorted(reviews.glob("*.md")):
        build, _, critic = f.stem.partition("_")
        for n, line in enumerate(f.read_text().splitlines(), 1):
            for m in SCORE.finditer(line):
                out.append({"source": "AI critic agent", "critic": re.sub(r"_\d+$", "", critic), "build": build,
                            "file": f"docs/reviews/{f.name}", "line": n, "score_of_10": float(m.group(1)),
                            "label": "accuracy" if "accuracy" in m.group(0).lower() else "overall"})
    return out


VISIBLE = re.compile(r"^(fill|setblock|place|clone|summon)\b")


def requests(events: list[dict], turns: list[dict], alloc: dict) -> list[dict]:
    """Every game request (a `heard` event with a request id), linked to what followed it."""
    by_req = defaultdict(list)
    for e in events:
        if e.get("req"):
            by_req[e["req"]].append(e)
    human = [t for t in turns if t.get("input_class") in ("human", "mixed", "pasted") or t.get("hook_ended")]
    starts = sorted((t["start"], i) for i, t in enumerate(human))
    out = []
    for req, evs in by_req.items():
        heard = next((e for e in evs if e["kind"] in ("heard", "fast")), None)
        if not heard:
            continue
        t0 = _ts(heard["ts"])
        key = " ".join((heard.get("prompt") or "").lower().split())[:60]
        turn = None
        for s, i in starts:
            if abs(s - t0) <= 15 and " ".join((human[i].get("prompt") or "").lower().split())[:60] == key:
                turn = human[i]
                break
        first = lambda pred: next((round(_ts(e["ts"]) - t0, 2) for e in evs if pred(e)), None)
        builds = sorted({e["entry"] for e in evs if e["kind"] == "credit" and e.get("entry") is not None})
        ends = [e for e in evs if e["kind"] == "status" and e.get("step") in ("done", "fail")]
        undone = sorted({e.get("entry") for e in events if e["kind"] == "undo" and e.get("ok") and e.get("entry") in builds})
        row = {"req": req, "ts": heard["ts"], "world": heard.get("world"), "game": heard.get("game", True),
               "observed": {
                   "turn": [turn["session"], turn["turn"]] if turn else None,
                   "turn_link": "time within 15 s and same opening words" if turn else "not found",
                   "first_feedback_seconds": first(lambda e: e["kind"] == "status" and e.get("step") in ("start", "at")),
                   "first_block_seconds": first(lambda e: (e["kind"] == "blocks" and any(
                       k != "air" and v for k, v in (e.get("cells") or {}).items()))
                       or (e["kind"] == "cmd" and VISIBLE.match(e.get("command") or ""))),
                   "fast_done_seconds": first(lambda e: e["kind"] == "fast" and e.get("done")),
                   "outcome": ends[-1]["step"] if ends else None,
                   "outcome_seconds": round(_ts(ends[-1]["ts"]) - t0, 1) if ends else None,
                   "builds": builds, "builds_undone_later": undone,
                   "checks": sum(1 for e in evs if e["kind"] == "compare"),
                   "undos_asked": sum(1 for e in evs if e["kind"] == "undo")}}
        if turn:
            key = (turn["session"], turn["turn"])
            local = sorted({m for o in [turn] + list(turn.get("agents") or []) for m in (o.get("models") or {}) if LOCAL.match(m)})
            row["estimated"] = {"api_equivalent_usd": round(alloc[key], 4) if key in alloc else None,
                                "local_models_unpriced": local,
                                "basis": "Claude Code's per-session cost figure shared by weighted tokens; not actual expenditure"}
        out.append(row)
    return sorted(out, key=lambda r: r["ts"])


def cost_records(source: Path) -> list[dict]:
    """The last cost record Claude Code wrote in each session transcript."""
    out = []
    for f in sorted(source.glob("*.jsonl")):
        last = None
        with f.open() as fh:
            for line in fh:
                if '"cost-state"' in line:
                    try:
                        last = json.loads(line)
                    except ValueError:
                        pass
        if last:
            out.append(last)
    return out


def derive(source: Path | None = None, reviews: Path | None = None) -> dict:
    research = stats.RESEARCH
    research.mkdir(parents=True, exist_ok=True)
    newest = sorted(research.glob("turns.v*.jsonl"))
    turns = list(_rows(newest[-1])) if newest else []
    costs = session_costs(cost_records(source or stats.projects_dir()))
    alloc = allocate(turns, costs)
    (research / "cost_basis.v1.json").write_text(json.dumps({
        "method": "Claude Code's own per-session costUSD per model, shared among the session's turns by "
                  "tokens weighted input 1, cache write 1.25, cache read 0.1, output 5",
        "meaning": "API-equivalent estimate; not what was paid. Local models excluded (Claude Code prices "
                   "them at a placeholder rate).", "made": datetime.now().date().isoformat(),
        "sessions": sum(1 for v in costs.values() if v), "total_usd": round(sum(sum(v.values()) for v in costs.values()), 2)}, indent=1))
    reqs = requests(list(_rows(stats.EVENTS)), turns, alloc)
    inferred = infer(turns)
    critics = critic_ratings(reviews or stats.REPO / "docs" / "reviews")
    humans = list(_rows(research / "ratings_human.export.jsonl"))
    for name, rows in (("requests.v1", reqs), ("inferred.v1", inferred), ("ratings_critic.v1", critics),
                       ("ratings_human.v1", [{**r, "source": "person"} for r in humans])):
        (research / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    return {"requests": len(reqs), "linked_to_turn": sum(1 for r in reqs if r["observed"]["turn"]),
            "inferred_turns": len(inferred), "critic_scores": len(critics), "human_ratings": len(humans),
            "sessions_with_claude_cost": sum(1 for v in costs.values() if v)}
