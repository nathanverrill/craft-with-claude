"""Who placed each F1 block, for placements made before the credit log (no agents).

Run from app/: `python3 generators/credit_backfill.py [--write]`.

Until 2026-12-14 the agent who signed a placement (`--by`) was kept only in the build list,
which keeps its newest entries; the event log kept every placement's words (`--say`) but not
its signer. This rebuilds the signer for each F1 placement from what is on disk:

- the circuit, from the placement's words ("Spa: ground tile 3,4" is Spa);
- the layer (ground, track or buildings), from the same words;
- the agent, from that circuit's generator scripts for that layer (`app/builds/<slug>/<layer>/`),
  which name the agent they sign with (`BY = "scar-spa"`, `--by rage-spa`);
- or, for the coordinator's scripted passes (edge restore, lowering, dams, deep fill), "claude".

With --write it adds one record per placement to `app/logs/credits_backfill.jsonl`
({ts, entry, say, by, circuit, layer, how}); without it, it prints the counts. Records made
here say `how: "generator"`, so they are never mistaken for a signature made at the time.
"""
import collections
import json
import re
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
NAMES = {
    "spa": "spa", "suzuka": "suzuka", "monaco": "monaco", "marina bay": "marina_bay",
    "las vegas strip circuit": "las_vegas", "las vegas": "las_vegas", "rwanda": "rwanda",
    "silverstone": "silverstone", "monza": "monza", "red bull ring": "red_bull_ring",
    "hungaroring": "hungaroring", "algarve international circuit": "portimao", "portimão": "portimao",
    "istanbul park": "istanbul_park", "baku city circuit": "baku", "baku": "baku", "madring": "madring",
    "bahrain": "bahrain", "jeddah": "jeddah", "lusail": "lusail", "yas marina": "yas_marina",
    "shanghai": "shanghai", "albert park": "albert_park", "circuit gilles villeneuve": "montreal",
    "montréal": "montreal", "circuit of the americas": "cota", "cota": "cota",
    "autódromo hermanos rodríguez": "mexico_city", "mexico city": "mexico_city",
    "interlagos": "interlagos", "miami international autodrome": "miami", "miami": "miami",
}
SCRIPTED = re.compile(r"edge restore|clearance lower|open dams|deep ?fill|fill hollow|\(sketch\)", re.I)
LAYERS = [
    ("track", re.compile(r"\btrack|kerb|gantry|grid|pit lane|tunnel|footbridge|lap\b|barrier|run-?off|marshal", re.I)),
    ("buildings", re.compile(r"building|landmark|stand|house|tower|pavilion|hotel|paddock|garage|stadium|"
                             r"bridge|canopy|podium|city|marina|yacht", re.I)),
    ("ground", re.compile(r"ground|deep|planting|trunk|crown|tree|dam|terrain|water|lake|edge|lip|seal|plant|cover", re.I)),
]
ROLE = re.compile(r"^\| *([a-z0-9]+) *\|([^|]+)\|", re.M)
SIGN = re.compile(r"""(?:\bBY\s*=\s*|--by["',\s]+|by\s*=\s*)["']?([a-z0-9]+-[a-z_]+)""")


def signers() -> dict:
    """{(slug, layer): agent name} from the generator scripts on disk."""
    out = {}
    for slug in set(NAMES.values()):
        for layer in ("ground", "track", "buildings"):
            seen = collections.Counter()
            for path in (APP / "builds" / slug / layer).glob("*.py"):
                if "fix" in path.name or "clearance" in path.name:
                    continue  # finishing-pass scripts sign the fixer, not the layer's builder
                seen.update(m for m in SIGN.findall(path.read_text(errors="ignore")) if m.endswith("-" + slug))
            if seen:
                out[(slug, layer)] = seen.most_common(1)[0][0]
        # The circuit's README names its builders in a table: | scar | Ground everywhere ... |
        readme = APP / "builds" / slug / "README.md"
        if readme.exists():
            for agent, role in ROLE.findall(readme.read_text(errors="ignore")):
                layer = ("ground" if re.match(r"\s*(the )?ground", role, re.I) else
                         "track" if re.match(r"\s*the track", role, re.I) else
                         "buildings" if re.match(r"\s*every building", role, re.I) else None)
                if layer:
                    out.setdefault((slug, layer), f"{agent}-{slug}")
        # The finishing pass: clearance fixes signed in the circuit's own fix scripts
        fix = collections.Counter()
        for path in [*(APP / "builds" / slug).glob("*.py"), *(APP / "builds" / slug).glob("*/*clearance*.py"),
                     *(APP / "builds" / slug).glob("*/*fix*.py")]:
            fix.update(m for m in SIGN.findall(path.read_text(errors="ignore")) if m.endswith("-" + slug))
        if fix:
            out[(slug, "fix")] = fix.most_common(1)[0][0]
    return out


def classify(say: str):
    head, _, rest = say.partition(":")
    slug = NAMES.get(head.strip().lower())
    if not slug:
        return None, None
    if SCRIPTED.search(rest):
        return slug, "scripted"
    if re.search(r"clearance|riding|ride under|edge tile|air over", rest, re.I):
        return slug, "fix"
    if re.search(r"\blights?\b", rest, re.I):
        return slug, "buildings"
    for layer, pat in LAYERS:
        if pat.search(rest):
            return slug, layer
    return slug, None


def main(write: bool) -> None:
    sign = signers()
    rows, counts, misses = [], collections.Counter(), collections.Counter()
    for line in open(APP / "logs" / "events.jsonl"):
        e = json.loads(line)
        if e.get("kind") != "blocks" or e.get("ts", "") < "2026-12-10":
            continue
        say = e.get("say") or e.get("label") or ""
        slug, layer = classify(say)
        if not slug:
            continue
        by = "claude" if layer == "scripted" else sign.get((slug, layer)) or (
            sign.get((slug, "track")) if layer == "fix" else None)
        if not by:
            misses[(slug, layer, re.sub(r"\d+", "#", say)[:60])] += 1
            continue
        n = sum(e.get("cells", {}).values())
        counts["placements"] += 1
        counts["cells"] += n
        rows.append({"ts": e["ts"], "entry": e.get("entry"), "say": say, "by": by, "circuit": slug,
                     "layer": layer, "cells": n, "how": "script" if by == "claude" else "generator"})
    print(f"credited {counts['placements']} placements")
    print("signers found:", len(sign), "of", len(set(NAMES.values())) * 3)
    for k, v in misses.most_common(15):
        print("  not credited:", v, k)
    if write:
        with open(APP / "logs" / "credits_backfill.jsonl", "w") as out:
            for r in rows:
                out.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("wrote logs/credits_backfill.jsonl")


if __name__ == "__main__":
    main("--write" in sys.argv)
