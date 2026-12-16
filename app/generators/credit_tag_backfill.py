"""Write the credit tag (bridge/credit_tag.py) into the saved builds made before it existed.

Run from app/: `python3 generators/credit_tag_backfill.py [--write] [--workers N]`.

`put` saves each grid as `builds/<name>.nbt`, named after the put (its `--name`, the grid's
name or its file name), and since 2026-12-14 writes the tag itself. For the files saved before,
each is matched to its placements in the bridge's log (logs/events.jsonl, through the
`bridge whomade` index): a `blocks` event whose label is that name, newest first, or the build
list entry that saved it. Its maker is who signed that placement: the credit log, else
logs/credits_backfill.jsonl, else the build list's crew, else the agent run (or the main
session) whose `--say` words match in logs/turns.jsonl. Every signer of the same build (the
same world and entry) is named. A file whose maker cannot be found is left as it is, and
counted. Only `builds/*.nbt` is touched; files that already carry a tag are skipped.

Without --write it prints the counts only.
"""
import argparse
import gzip
import os
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
os.chdir(APP)

from bridge import credit_tag, ledger, stats, whomade  # noqa: E402

BUILDS = APP / "builds"


def saved_by_index() -> dict[str, list[tuple[str, dict]]]:
    """{file name: [(world, build list entry)]} from every world's build list."""
    out = defaultdict(list)
    for idx in sorted((BUILDS / ".worlds").glob("*/index.json")):
        for e in ledger.entries(idx):
            if e.get("saved"):
                out[e["saved"]].append((idx.parent.name, e))
    return out


def plan() -> tuple[dict[Path, dict], Counter]:
    index = whomade.build_index()
    turns = stats.read(stats.TURNS)
    by_name = defaultdict(list)
    for it in index["items"]:
        if it.get("label"):
            by_name[ledger.slug(it["label"]) + ".nbt"].append(it)
    listed = saved_by_index()
    tags, counts = {}, Counter()
    for path in sorted(BUILDS.glob("*.nbt")):
        counts["files"] += 1
        items = sorted(by_name.get(path.name, []), key=lambda i: i["ts"])
        tag = None
        if items:
            last = items[-1]
            same = [i for i in items if i.get("world") == last.get("world") and i.get("entry") == last.get("entry")
                    and last.get("entry")] or [last]
            crew, how = [], ""
            for i in same:
                got, known = whomade.signers(index, i)
                if not got and i.get("say"):
                    turn, run = whomade.turn_of(turns, whomade.epoch(i["ts"]), i.get("say"), None)
                    got = [run["type"]] if run and run.get("type") else ["claude"] if turn else []
                    known = "agent run" if run else "main session" if turn else ""
                crew += [g for g in got if g not in crew]
                how = how or known
            if crew:
                tag = credit_tag.fields(by=", ".join(crew), say=last.get("say") or last.get("label"),
                                        entry=last.get("entry"), time=last["ts"], world=last.get("world"))
                counts["from " + (how.split(" (")[0] or "?")] += 1
        if tag is None and listed.get(path.name):
            world, e = listed[path.name][-1]
            if e.get("crew"):
                from datetime import UTC, datetime
                when = datetime.fromtimestamp(e.get("updated", e["time"]), UTC).isoformat(timespec="seconds")
                tag = credit_tag.fields(by=", ".join(e["crew"]), say=e.get("say") or e["name"], entry=e["id"],
                                        time=when.replace("+00:00", "Z"), world=world)
                counts["from the build list"] += 1
        if tag is None:
            counts["maker unknown (left as is)" if items or listed.get(path.name) else "no placement logged (left as is)"] += 1
            continue
        tags[path] = tag
    return tags, counts


def write_one(job) -> str:
    path, tag = job
    try:
        if credit_tag.read(path) is not None:
            return "already tagged"
        credit_tag.append(path, tag)
        return "tagged"
    except (OSError, ValueError, EOFError, gzip.BadGzipFile) as e:
        return f"not a readable structure ({type(e).__name__})"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--write", action="store_true", help="write the tags (default: counts only)")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()
    tags, counts = plan()
    for k, v in sorted(counts.items(), key=lambda kv: -kv[1]):
        print(f"{v:6d}  {k}")
    print(f"{len(tags):6d}  to tag" + ("" if args.write else " (dry run: --write to write them)"))
    if not args.write:
        return
    done = Counter()
    with ProcessPoolExecutor(args.workers) as pool:
        for result in pool.map(write_one, tags.items(), chunksize=16):
            done[result] += 1
    for k, v in done.most_common():
        print(f"{v:6d}  {k}")


if __name__ == "__main__":
    main()
