#!/usr/bin/env python3
"""A checklist from a circuit's facts, and a report from what was measured.

  inspect_circuit.py checklist FACTS.json --out checklist.json [--scale 1.0]
  inspect_circuit.py report checklist.json measured.json [--json]
  inspect_circuit.py track MODEL.json [--scale 1.0] [--csv track.csv]   figures from a stored track model
  inspect_circuit.py sample LENGTH_M N [--seed 1]                       stations round the lap, evenly spaced
  inspect_circuit.py agree PAIRS.csv                                    built,reference labels: error matrix, kappa

FACTS.json holds {"slug", "facts": [{"id", "topic", "fact", "sure", "as_of"?}]}. --scale is metres a block.
The facts are prose, so `checklist` only proposes items. "use" items are plain; "confirm" items may be about
the past, a plan or another layout, and are left out of the verdicts until someone reads the fact and sets
"status": "use" (or "skip") and, if needed, corrects lo, hi, tol or quantity. Every fact that gave no
item is listed too ("figures not read" or "by eye"), so nothing is dropped in silence.

measured.json is a list: {"item": "spa/identity-1/1", "value": 7010, "u": 5, "how": "...", "where": "...",
"same_source": false} with value in the item's unit: a number, a word, or [least, greatest] for a varying width.
"u" is how far the measurement itself may be out. {"item": "...", "not_checkable": "why"} is also an answer.
Standard library only; reads files, contacts nothing, changes no build.
"""
import argparse
import csv
import json
import math
import random
import re
import sys
from collections import Counter
from pathlib import Path

WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
UNIT = r"(?:km|m|metres|per cent|%|degrees)(?![\w²³/])"
FIGURE = re.compile(rf"(?<![\w.,/-])({NUM})(?:\s*(?:{UNIT})?\s*(to|and|or|by|-|–)\s*({NUM}))?\s*({UNIT})(?!\s*(?:per|an|a) )")
COUNT = re.compile(rf"(?<!Formula )(?<![\w.,])({NUM}|{'|'.join(WORDS)}) (?:(?:numbered|pit|race|modular|permanent|air-conditioned|Formula 1)[ -]){{0,2}}(corners|turns|garages)\b", re.I)
SIDES = re.compile(rf"\b({NUM}|{'|'.join(WORDS)}) (?:corners )?(?:to the )?(left|right)(?:-hand(?:ers)?)?(?: corners)?\b", re.I)
WAY = re.compile(r"clockwise|anti-?clockwise|counter-?clockwise", re.I)
ASK = re.compile(r"\b(was|were|had|longer|until|before|previous\w*|former\w*|formerly|planned|proposed|plans?|used to|older|old|will|"
                 r"would|motorcycles?|bikes?|layouts|junior|short(er)?|widened|moved|added|other|first pit|since|sector|sectors|"
                 r"below sea|above sea|inner|outer|exceptions?|parts|places|cut|courses?|rest)\b", re.I)
SEVERITY = {"lap length": 1, "direction": 1, "height range": 2, "straight": 1, "corner count": 1, "left corners": 1,
            "right corners": 1, "slope": 2, "track width": 2, "building plan": 2, "building length": 2,
            "building height": 2, "garage count": 2, "pit lane length": 2, "pit lane width": 2, "corner radius": 2,
            "kerb size": 3, "distance": 3, "angle": 3}
HOW = {
    "lap length": "centre line between the track edges, station by station, laid flat (3D only from smooth heights); to the control line and round",
    "direction": "driving order of the centre line seen from above",
    "height range": "highest less lowest road surface on the lap, after undoing any height rule",
    "straight": "between the points where the heading leaves the straight; say which ends were used",
    "corner count": "count numbered corners on the plan, not bends found by a script",
    "left corners": "count numbered corners", "right corners": "count numbered corners",
    "slope": "rise over at least 100 blocks of road, not block to block",
    "track width": "square to the centre line, white line to white line, 20 or more stations; least, median, greatest",
    "pit lane width": "square to the lane, 5 or more stations",
    "pit lane length": "along the lane; say whether fork to join or limit line to limit line",
    "building plan": "longest outside walls, roof overhang left out", "building length": "longest outside wall",
    "building height": "ground at the wall to the main roof, masts left out", "garage count": "count openings to the pit lane",
    "corner radius": "circle through the centre line over the middle half of the corner",
    "kerb size": "count blocks across, at mid kerb", "distance": "along the centre line or straight, as the fact means it",
    "angle": "heading over at least 50 blocks",
}


def number(s):
    s = s.lower().replace(",", "")
    return float(WORDS[s]) if s in WORDS else float(s)


def rounding(s, metres_each):
    """Half of the last place written; trailing zeros of a number of 100 or more are taken as rounding."""
    s = s.replace(",", "")
    if "." in s:
        return 0.5 * 10 ** -len(s.split(".")[1]) * metres_each
    zeros = len(s) - len(s.rstrip("0")) if float(s) >= 100 else 0
    return 0.5 * 10 ** zeros * metres_each


def tolerance(q, value, half, scale):
    """How far a careful build may sit from the figure: rounding in the fact, plus what blocks can show."""
    if q in ("corner count", "left corners", "right corners", "garage count", "direction"):
        return 0.0
    grid = {"lap length": max(0.005 * value, 2 * scale), "straight": max(0.02 * value, 10.0),
            "height range": 2 * scale, "slope": 1.0, "angle": 3.0, "track width": scale, "pit lane width": scale,
            "building plan": max(0.02 * value, 2 * scale), "building length": max(0.02 * value, 2 * scale),
            "building height": scale, "kerb size": max(0.05 * value, scale), "corner radius": max(0.15 * value, 3 * scale),
            "pit lane length": max(0.02 * value, 10.0)}.get(q, max(0.05 * value, 2 * scale))
    return round(grid + half, 3)


def classify(topic, sentence, near, after, value, unit):
    s, n = sentence.lower(), near.lower()
    if unit in ("%", "per cent"):
        return "slope" if re.search(r"climb|steep|drop|descen|gradient|slope|fall", s) else None
    if unit == "degrees":
        return "angle"
    if "radi" in s:
        return "corner radius"
    if topic == "kerbs":
        return "kerb size"
    after_word = re.match(r"\s*(high|long|wide|deep)\b", after.lower())
    if topic in ("buildings", "stands") and after_word:
        return {"high": "building height", "long": "building length"}.get(after_word.group(1), "building plan")
    if re.match(r"\s*(before|after|from|away|north|south|east|west|to the|left|right|behind|apart along)\b", after.lower()):
        return "distance"
    if value < 40 and re.search(r"\bwid(e|th)", n) and topic in ("surface", "layout", "start-pits", "identity"):
        return "pit lane width" if "pit lane" in s else "track width"
    if topic in ("identity", "layout") and 2800 < value < 7600 and re.search(r"\blap\b|circuit|track", s):
        return "lap length"
    if "pit lane" in s and topic == "start-pits" and value > 150:
        return "pit lane length"
    if "straight" in s and value > 90 and topic in ("identity", "layout", "start-pits"):
        return "straight"
    if topic == "elevation" and re.search(r"apart|range|difference|between them", s) and value < 250:
        return "height range"
    if topic == "buildings" or (topic == "start-pits" and "building" in s) or topic == "stands":
        if re.search(r"\bhigh|height", n):
            return "building height"
        if re.search(r"\blong|length", n):
            return "building length"
    return "distance"


def propose(slug, fact, scale):
    """The items one fact gives. Numbers are read clause by clause; the reader confirms what is unclear."""
    items, seen = [], set()
    text = re.sub(r"\((?:way|ways) [^)]*\)", "", fact["fact"])

    def add(q, lo, hi, half, unit, kind, clause, ask):
        key = (q, lo, hi)
        if key in seen:
            return
        seen.add(key)
        size = max(abs(v) for v in (lo, hi) if isinstance(v, float)) if q != "direction" else 0
        tol = tolerance(q, size, half, scale)
        too_small = q == "kerb size" and size < 2 * scale
        items.append({
            "item": f"{slug}/{fact['id']}/{len(items) + 1}", "fact": fact["id"], "sure": fact["sure"],
            "as_of": fact.get("as_of", ""), "quantity": q, "lo": lo, "hi": hi, "unit": unit, "kind": kind,
            "tol": tol, "how": HOW[q], "severity": SEVERITY[q], "too_small": too_small,
            "status": "confirm" if ask else "use", "clause": clause.strip()})

    for clause in re.split(r"(?<=[a-z0-9%)])[.;:] (?=[A-Z0-9a-z])", text):
        ask = bool(ASK.search(clause))
        if fact["topic"] in ("identity", "layout"):
            ways = {"clockwise" if w.lower() == "clockwise" else "anticlockwise" for w in WAY.findall(clause)}
            for w in sorted(ways):
                add("direction", w, w, 0, "", "value", clause, ask or len(ways) > 1)
            for m in SIDES.finditer(clause):
                if re.search(r"corner|turn|left.*right|right.*left", clause):
                    v = number(m.group(1))
                    add(f"{m.group(2).lower()} corners", v, v, 0, "count", "value", clause, ask)
        for m in COUNT.finditer(clause):
            q = "garage count" if m.group(2).lower() == "garages" else "corner count"
            if q == "corner count" and fact["topic"] not in ("identity", "layout"):
                continue
            v = number(m.group(1))
            add(q, v, v, 0, "count", "value", clause, ask or (q == "corner count" and v < 9))
        for m in FIGURE.finditer(clause):
            a, link, b, unit = m.groups()
            k = 1000.0 if unit == "km" else 1.0
            near = clause[max(0, m.start() - 45):m.end() + 45]
            before = clause[max(0, m.start() - 16):m.start()].lower()
            va, vb = number(a) * k, number(b) * k if b else None
            q = classify(fact["topic"], clause, near, clause[m.end():], vb or va, unit)
            if q is None:
                continue
            unsure = ask or (q == "pit lane length" and not re.search(r"\blong\b|length", clause, re.I))
            u = "m" if unit in ("km", "m", "metres") else "%" if unit in ("%", "per cent") else "degrees"
            half = max(rounding(x, k) for x in (a, b) if x)
            kind = ("at_least" if re.search(r"(over|more than|at least|above)\s*$", before) else
                    "at_most" if re.search(r"(up to|at most|under|less than|nearly)\s*$", before) else "value")
            if link == "by" and b:
                q = "building plan" if fact["topic"] in ("buildings", "stands", "start-pits", "landmarks") else "distance"
                for v in (va, vb):
                    add(q, v, v, half, u, kind, clause, ask or q == "distance")
            elif b:
                add(q, min(va, vb), max(va, vb), half, u, "range", clause, ask or va > vb or q == "distance")
            else:
                add(q, va, va, half, u, kind, clause, unsure or q == "distance")
    return items


def checklist(data, scale=1.0):
    items, left = [], []
    for f in data["facts"]:
        got = propose(data["slug"], f, scale)
        items += got
        if not got:
            figures = re.search(r"\d", re.sub(r"\b(1[89]|20)\d\d\b|\bT\d+|Turns? \d+", "", f["fact"]))
            left.append({"fact": f["id"], "sure": f["sure"], "why": "figures not read" if figures else "by eye", "text": f["fact"]})
    return {"slug": data["slug"], "metres_a_block": scale, "items": items, "left_out": left}


def outside(value, item):
    """How far a value lies outside the fact's own figure, in the item's unit."""
    low = 0.0 if item["kind"] == "at_most" else max(0.0, item["lo"] - value)
    high = 0.0 if item["kind"] == "at_least" else max(0.0, value - item["hi"])
    return max(low, high)


def judge(item, m):
    """(verdict, difference, note)"""
    if item["status"] != "use":
        return "not confirmed", None, "someone must read the fact first"
    if m is None:
        return "not checked", None, "no measurement"
    if "not_checkable" in m:
        return "not checkable", None, m["not_checkable"]
    if item["too_small"]:
        return "not checkable", None, "under two blocks: the grid cannot show it"
    notes, v = [], m["value"]
    if isinstance(item["lo"], str):
        if not isinstance(v, str):
            raise ValueError(f"{item['item']}: the value must be a word")
        ok, bad, d = v.lower() == item["lo"], v.lower() != item["lo"], None
    else:
        ends = v if isinstance(v, list) else [v]
        if not all(isinstance(e, (int, float)) and not isinstance(e, bool) and math.isfinite(e) for e in ends):
            raise ValueError(f"{item['item']}: the value must be a number")
        if isinstance(v, list) and len(v) == 2:  # least and greatest, each against its own end
            d = max(abs(v[0] - item["lo"]) if item["kind"] != "at_most" else 0.0,
                    abs(v[1] - item["hi"]) if item["kind"] != "at_least" else 0.0)
        elif len(ends) == 1:
            d = outside(ends[0], item)
        else:
            raise ValueError(f"{item['item']}: give one value or [least, greatest]")
        if item["unit"] == "count":
            u = 0.0
        else:
            u = m.get("u")
            if u is None:
                u = 0.0
                notes.append("no uncertainty given")
        if u < 0 or not math.isfinite(u):
            raise ValueError(f"{item['item']}: u must be 0 or more")
        ok, bad = d + u <= item["tol"], d - u > item["tol"]
    if ok:
        word = "agrees, same source" if m.get("same_source") else "pass"
    elif not bad:
        word = "unclear"
        notes.append("the difference is within the measurement's own error of the limit")
    elif item["sure"] in ("disputed", "inferred"):
        word = "differs, fact not firm"
    else:
        word = "fail"
        if item["sure"] == "single":
            notes.append("one source only: check it before changing the build")
    return word, d, "; ".join(notes)


ORDER = ["fail", "unclear", "differs, fact not firm", "not checkable", "not checked", "not confirmed",
         "agrees, same source", "pass"]


def report(check, measured):
    by = {}
    known = {i["item"] for i in check["items"]}
    for m in measured:
        if m["item"] not in known:
            raise ValueError(f"no such item: {m['item']}")
        if m["item"] in by:
            raise ValueError(f"measured twice: {m['item']}; keep one and name the other in 'how'")
        by[m["item"]] = m
    rows = []
    for i in check["items"]:
        if i["status"] == "skip":
            continue
        m = by.get(i["item"])
        verdict, d, note = judge(i, m)
        m = m or {}
        rows.append({**i, "verdict": verdict, "difference": d, "note": note, "value": m.get("value"),
                     "u": m.get("u"), "how_measured": m.get("how", ""), "where": m.get("where", ""),
                     "severity": m.get("severity", i["severity"])})
    rows.sort(key=lambda r: (ORDER.index(r["verdict"]), r["severity"]))
    return rows


def show(v):
    if v is None:
        return ""
    if isinstance(v, list):
        return " to ".join(show(x) for x in v)
    return v if isinstance(v, str) else f"{v:,.2f}".rstrip("0").rstrip(".")


def expected(i):
    if isinstance(i["lo"], str):
        return i["lo"]
    head = {"at_least": "at least ", "at_most": "at most "}.get(i["kind"], "")
    body = show(i["lo"]) + (f" to {show(i['hi'])}" if i["hi"] != i["lo"] else "")
    return head + body + ("" if i["unit"] == "count" else f" {i['unit']}")


def table(rows, detail=False):
    count = Counter(r["verdict"] for r in rows)
    print("; ".join(f"{count[k]} {k}" for k in ORDER if count[k]))
    print("\n| Verdict | Severity | What | Expected | Tolerance | Measured | Fact | Evidence |\n|---|---|---|---|---|---|---|---|")
    for r in rows:
        if r["verdict"] in ("not checked", "not confirmed") and not detail:
            continue
        got = show(r["value"]) + (f" ± {show(r['u'])}" if r["u"] is not None else "")
        why = "; ".join(x for x in (r["how_measured"], r["where"], r["note"]) if x)
        print(f"| {r['verdict']} | {r['severity']} | {r['quantity']} | {expected(r)} | {show(r['tol'])} | {got} | "
              f"{r['fact']} ({r['sure']}) | {why} |")
    rest = [r for r in rows if r["verdict"] in ("not checked", "not confirmed")]
    if rest and not detail:
        print("\nNot checked or not confirmed: " + ", ".join(sorted({f"{r['fact']} {r['quantity']}" for r in rest})))


def stations(d, scale):
    """[(east, north, height or None, width or None)] in metres from a stored track model."""
    if "stations" in d:
        c = {n: k for k, n in enumerate(d["columns"])}
        return [(s[c["x"]] * scale, -s[c["z"]] * scale, s[c["y"]] * scale, 2 * s[c["half_width"]] * scale)
                for s in d["stations"]]
    ys = d.get("y_m") or [None] * len(d["centre"])
    return [(x * scale, -z * scale, y, None) for (x, z), y in zip(d["centre"], ys)]


def track(pts):
    n = len(pts)
    flat = [math.dist(pts[i][:2], pts[(i + 1) % n][:2]) for i in range(n)]
    out = {"length_flat_m": round(sum(flat), 1), "stations": n, "closing_gap_m": round(flat[-1], 1)}
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) / 2
    out["direction"] = "anticlockwise" if area > 0 else "clockwise"
    h = [p[2] for p in pts]
    if all(v is not None for v in h):
        out["length_3d_m"] = round(sum(math.hypot(f, h[(i + 1) % n] - h[i]) for i, f in enumerate(flat)), 1)
        out["height_range_m"] = round(max(h) - min(h), 2)
        up = down = 0.0
        for i in range(n):  # over 100 m, so one block of step counts as 1%
            run, j = 0.0, i
            while run < 100 and j - i < n:
                run += flat[j % n]
                j += 1
            g = 100 * (h[j % n] - h[i]) / run if run else 0.0
            up, down = max(up, g), min(down, g)
        out["steepest_up_pct_over_100m"], out["steepest_down_pct_over_100m"] = round(up, 1), round(down, 1)
    w = sorted(p[3] for p in pts if p[3] is not None)
    if w:
        out["width_m"] = {"least": round(w[0], 1), "p05": round(w[int(0.05 * (len(w) - 1))], 1),
                          "median": round(w[len(w) // 2], 1), "p95": round(w[int(0.95 * (len(w) - 1))], 1),
                          "greatest": round(w[-1], 1)}
    return out


def sample(length, n, seed):
    """A random start, then even steps: every station has the same chance, and none can be picked by eye."""
    if n < 1 or length <= 0:
        raise ValueError("length and count must be above 0")
    step = length / n
    start = random.Random(seed).uniform(0, step)
    return [round(start + k * step, 1) for k in range(n)]


def agree(pairs):
    """Error matrix, built against reference. Shares are of the samples, not of area."""
    if not pairs:
        raise ValueError("no pairs")
    names = sorted({x for p in pairs for x in p})
    c, n = Counter(pairs), len(pairs)
    row = {a: sum(c[a, b] for b in names) for a in names}
    col = {b: sum(c[a, b] for a in names) for b in names}
    same = sum(c[a, a] for a in names) / n
    chance = sum(row[a] * col[a] for a in names) / n ** 2
    return {"n": n, "matrix": {a: {b: c[a, b] for b in names} for a in names}, "agreement": round(same, 3),
            "kappa": round((same - chance) / (1 - chance), 3) if chance < 1 else None,
            "of_what_was_built_right": {a: round(c[a, a] / row[a], 3) if row[a] else None for a in names},
            "of_what_is_there_built": {a: round(c[a, a] / col[a], 3) if col[a] else None for a in names}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("checklist"); p.add_argument("facts"); p.add_argument("--out"); p.add_argument("--scale", type=float, default=1.0)
    p = sub.add_parser("report"); p.add_argument("checklist"); p.add_argument("measured"); p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true", help="also a row for each item not measured or not confirmed")
    p = sub.add_parser("track"); p.add_argument("model"); p.add_argument("--scale", type=float, default=1.0); p.add_argument("--csv")
    p = sub.add_parser("sample"); p.add_argument("length", type=float); p.add_argument("n", type=int); p.add_argument("--seed", type=int, default=1)
    p = sub.add_parser("agree"); p.add_argument("pairs")
    a = ap.parse_args(argv)
    load = lambda f: json.loads(Path(f).read_text())  # noqa: E731
    try:
        if getattr(a, "scale", 1.0) <= 0:
            raise ValueError("--scale must be above 0")
        if a.cmd == "checklist":
            got = checklist(load(a.facts), a.scale)
            if a.out:
                Path(a.out).write_text(json.dumps(got, indent=1, ensure_ascii=False) + "\n")
            n = Counter(i["status"] for i in got["items"])
            print(f"{got['slug']}: {n['use']} items to measure, {n['confirm']} to confirm by reading, "
                  f"{len(got['left_out'])} facts left to check by eye or by hand")
            for i in got["items"]:
                print(f"{i['status']:8}{i['item']:28}{i['quantity']:16}{expected(i):22}± {show(i['tol']):8}{i['sure']:9}"
                      f"{'too small to show; ' if i['too_small'] else ''}{i['clause'][:90]}")
            for f in got["left_out"]:
                print(f"left out {f['fact']}: {f['text'][:110]}")
        elif a.cmd == "report":
            rows = report(load(a.checklist), load(a.measured))
            print(json.dumps(rows, indent=1, ensure_ascii=False)) if a.json else table(rows, a.all)
        elif a.cmd == "track":
            pts = stations(load(a.model), a.scale)
            if a.csv:
                with open(a.csv, "w", newline="") as f:
                    w = csv.writer(f)
                    keep = [0, 1] + [k for k in (2, 3) if pts[0][k] is not None]
                    w.writerow([("x", "y", "z", "width")[k] for k in keep])
                    w.writerows([[round(p[k], 2) for k in keep] for p in pts])
            print(json.dumps(track(pts), indent=1))
        elif a.cmd == "sample":
            print(" ".join(map(str, sample(a.length, a.n, a.seed))))
        else:
            with open(a.pairs, newline="") as f:
                print(json.dumps(agree([(r["built"].strip(), r["reference"].strip()) for r in csv.DictReader(f)]), indent=1))
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"error: {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
