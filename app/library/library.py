"""Search the agents' research, skills and instructions by words and by meaning.

The markdown (docs/, .claude/agents, .claude/skills, plugins/) is the source of truth. `index`
reads it into one SQLite file:
- full-text search (FTS5);
- vectors from two embedding models, each stored with its settings:
    nemotron  NVIDIA Nemotron 3 Embed 1B, 2048 dims (the first 1024 or 512, re-normalised, also work)
    e5        Microsoft E5 base v2, 768 dims
  fetched from an OpenAI-compatible /v1/embeddings endpoint: llama-server here, or OpenRouter.

`search` ranks by words and by meaning and merges the two (reciprocal rank fusion). With no
embeddings endpoint it searches by words only. Standard library only.

    python3 library.py index
    python3 library.py search "how does Wright handle the roof edge" [--person wright] [--k 6]
"""
from __future__ import annotations

import argparse
import array
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("LIBRARY_ROOT") or HERE.parent.parent)  # the repo
DB = Path(os.environ.get("LIBRARY_DB") or HERE / "data" / "library.sqlite")
BASE_URL = os.environ.get("EMBED_BASE_URL", "http://127.0.0.1:8080/v1").rstrip("/")
API_KEY = os.environ.get("EMBED_API_KEY", "")

# "id" is the model's name at the endpoint; "chars" keeps the input within what the model reads.
MODELS = {
    "nemotron": {"id": os.environ.get("EMBED_MODEL_NEMOTRON", "nemotron-3-embed-1b"), "dims": 2048,
                 "chars": 12000, "query": "query: ", "passage": "passage: "},
    "e5": {"id": os.environ.get("EMBED_MODEL_E5", "e5-base-v2"), "dims": 768,
           "chars": 1000, "query": "query: ", "passage": "passage: "},
}
PREFERRED = "nemotron"

# What is in the library, and what kind of thing each file is.
CORPUS = [
    ("docs/**/*.md", "research"),
    (".claude/agents/*.md", "agent"),
    (".claude/skills/*/SKILL.md", "skill"),
    ("plugins/*/agents/*.md", "agent"),
    ("plugins/*/skills/*/SKILL.md", "skill"),
    ("plugins/*/docs/**/*.md", "research"),
]
SKIP = ("docs/changes/", "docs/design/")  # project notes, not research
MAX_CHARS = 1400


# -- reading the markdown ------------------------------------------------------------

def person_of(rel: str, kind: str) -> str:
    """Who a file is about: the agent, the skill's owner, or the research file's subject."""
    p = Path(rel)
    if kind == "skill":
        return p.parent.name.split("-")[0]
    return p.stem.lower()


def chunks(text: str) -> list[tuple[str, str]]:
    """(heading path, passage) pieces of a markdown file, split at headings and then at
    paragraphs, each at most MAX_CHARS."""
    text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.S)
    out, path, buf = [], [], []

    def flush():
        body = "\n".join(buf).strip()
        buf.clear()
        if not body:
            return
        heading = " > ".join(path)
        piece = ""
        for para in re.split(r"\n\s*\n", body):
            if piece and len(piece) + len(para) > MAX_CHARS:
                out.append((heading, piece.strip()))
                piece = ""
            piece += para + "\n\n"
        if piece.strip():
            out.append((heading, piece.strip()))

    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            flush()
            level = len(m[1])
            path = path[: level - 1] + [m[2].strip()]
        else:
            buf.append(line)
    flush()
    return out


def corpus_files(root: Path = ROOT) -> dict[str, str]:
    files = {}
    for pattern, kind in CORPUS:
        for p in root.glob(pattern):
            rel = p.relative_to(root).as_posix()
            if not rel.startswith(SKIP):
                files[rel] = kind
    return files


# -- embeddings ----------------------------------------------------------------------

def embed(texts: list[str], model: str, role: str) -> list[array.array]:
    """Unit-length vectors for texts, from the OpenAI-compatible endpoint."""
    spec = MODELS[model]
    body = json.dumps({"model": spec["id"], "input": [spec[role] + t[:spec["chars"]] for t in texts]}).encode()
    req = urllib.request.Request(BASE_URL + "/embeddings", data=body, headers={
        "Content-Type": "application/json", **({"Authorization": f"Bearer {API_KEY}"} if API_KEY else {})})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)["data"]
    out = []
    for item in sorted(data, key=lambda d: d["index"]):
        v = item["embedding"]
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        out.append(array.array("f", (x / n for x in v)))
    return out


# -- the index -----------------------------------------------------------------------

def connect(db: Path = DB) -> sqlite3.Connection:
    db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db, timeout=30)
    con.execute("PRAGMA journal_mode=WAL")  # searches can read while the indexer writes
    con.executescript("""
        CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, hash TEXT, kind TEXT);
        CREATE TABLE IF NOT EXISTS passages (
            id INTEGER PRIMARY KEY, file TEXT, kind TEXT, person TEXT, heading TEXT, text TEXT, sources TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS passages_fts USING fts5(text, heading, person, tokenize='porter');
        CREATE TABLE IF NOT EXISTS vectors (passage INTEGER, model TEXT, vec BLOB, PRIMARY KEY (passage, model));
        CREATE TABLE IF NOT EXISTS models (name TEXT PRIMARY KEY, id TEXT, dims INTEGER, query_prefix TEXT,
                                           passage_prefix TEXT, normalised INTEGER);
    """)
    for name, spec in MODELS.items():  # how the vectors were made
        con.execute("INSERT OR REPLACE INTO models VALUES (?,?,?,?,?,1)",
                    (name, spec["id"], spec["dims"], spec["query"], spec["passage"]))
    con.commit()
    return con


def index(root: Path = ROOT, db: Path = DB, models=tuple(MODELS), log=print) -> dict:
    """Re-read changed files, drop removed ones, and embed any passage that has no vector yet."""
    con = connect(db)
    files = corpus_files(root)
    known = dict(con.execute("SELECT path, hash FROM files"))
    changed = 0
    for rel in set(known) - set(files):
        drop_file(con, rel)
    for rel, kind in sorted(files.items()):
        text = (root / rel).read_text(errors="replace")
        h = hashlib.sha256(text.encode()).hexdigest()
        if known.get(rel) == h:
            continue
        drop_file(con, rel)
        person = person_of(rel, kind)
        for heading, body in chunks(text):
            sources = " ".join(sorted(set(re.findall(r"https?://[^\s)>\]]+", body))))
            cur = con.execute("INSERT INTO passages (file, kind, person, heading, text, sources) "
                              "VALUES (?,?,?,?,?,?)", (rel, kind, person, heading, body, sources))
            con.execute("INSERT INTO passages_fts (rowid, text, heading, person) VALUES (?,?,?,?)",
                        (cur.lastrowid, body, heading, person))
        con.execute("INSERT OR REPLACE INTO files VALUES (?,?,?)", (rel, h, kind))
        changed += 1
    con.commit()
    embedded = {}
    for model in models:
        missing = con.execute("SELECT id, heading, text FROM passages WHERE id NOT IN "
                              "(SELECT passage FROM vectors WHERE model = ?)", (model,)).fetchall()
        done = 0
        for i in range(0, len(missing), 16):
            batch = missing[i:i + 16]
            try:
                vecs = embed([f"{h}\n{t}" for _, h, t in batch], model, "passage")
            except OSError as e:  # endpoint down: the next run fills the gap
                log(f"{model}: embeddings unavailable ({e}); {len(missing) - done} passages left for later")
                break
            con.executemany("INSERT OR REPLACE INTO vectors VALUES (?,?,?)",
                            [(pid, model, v.tobytes()) for (pid, _, _), v in zip(batch, vecs)])
            con.commit()
            done += len(batch)
        embedded[model] = done
    total = con.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
    log(f"{len(files)} files, {changed} changed, {total} passages; embedded {embedded}")
    return {"files": len(files), "changed": changed, "passages": total, "embedded": embedded}


def drop_file(con, rel: str) -> None:
    ids = [r[0] for r in con.execute("SELECT id FROM passages WHERE file = ?", (rel,))]
    for pid in ids:
        con.execute("DELETE FROM passages_fts WHERE rowid = ?", (pid,))
        con.execute("DELETE FROM vectors WHERE passage = ?", (pid,))
    con.execute("DELETE FROM passages WHERE file = ?", (rel,))
    con.execute("DELETE FROM files WHERE path = ?", (rel,))


# -- search --------------------------------------------------------------------------

def rrf(*rankings: list[int], k: int = 60) -> list[tuple[int, float]]:
    """Reciprocal rank fusion: each list adds 1/(k + rank) to every id it contains."""
    score: dict[int, float] = {}
    for ranking in rankings:
        for rank, pid in enumerate(ranking):
            score[pid] = score.get(pid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score.items(), key=lambda kv: -kv[1])


def _filter_sql(person, kind):
    where, args = [], []
    if person:
        where.append("p.person = ?")
        args.append(person.lower())
    if kind:
        where.append("p.kind = ?")
        args.append(kind)
    return (" AND " + " AND ".join(where)) if where else "", args


def search(query: str, person: str | None = None, kind: str | None = None, k: int = 6,
           model: str = PREFERRED, db: Path = DB, depth: int = 40) -> list[dict]:
    """The k passages that best answer the query, by words and meaning together."""
    con = connect(db)
    extra, args = _filter_sql(person, kind)
    words = " OR ".join(f'"{w}"' for w in re.findall(r"[A-Za-z0-9]{2,}", query))
    by_words = [r[0] for r in con.execute(
        f"SELECT p.id FROM passages_fts f JOIN passages p ON p.id = f.rowid "
        f"WHERE passages_fts MATCH ?{extra} ORDER BY bm25(passages_fts) LIMIT ?",
        (words, *args, depth))] if words else []
    by_meaning = []
    try:
        q = embed([query], model, "query")[0]
        rows = con.execute(f"SELECT v.passage, v.vec FROM vectors v JOIN passages p ON p.id = v.passage "
                           f"WHERE v.model = ?{extra}", (model, *args)).fetchall()
        scored = []
        for pid, blob in rows:
            v = array.array("f")
            v.frombytes(blob)
            scored.append((sum(a * b for a, b in zip(q, v)), pid))
        by_meaning = [pid for _, pid in sorted(scored, reverse=True)[:depth]]
    except OSError:
        pass  # no embeddings endpoint: words only
    out = []
    for pid, score in rrf(by_words, by_meaning)[:k]:
        file, kind_, who, heading, text, sources = con.execute(
            "SELECT file, kind, person, heading, text, sources FROM passages WHERE id = ?", (pid,)).fetchone()
        out.append({"file": file, "kind": kind_, "person": who, "heading": heading, "text": text,
                    "sources": sources.split() if sources else [], "score": round(score, 4),
                    "matched": ("words " if pid in by_words else "") + ("meaning" if pid in by_meaning else "")})
    return out


def people(db: Path = DB) -> list[dict]:
    """Who is in the library, with what kinds of material."""
    con = connect(db)
    rows = con.execute("SELECT person, kind, COUNT(*) FROM passages GROUP BY person, kind ORDER BY person")
    out: dict[str, dict] = {}
    for who, kind, n in rows:
        out.setdefault(who, {"person": who})[kind] = n
    return list(out.values())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--person")
    s.add_argument("--kind", choices=["research", "skill", "agent"])
    s.add_argument("--k", type=int, default=6)
    s.add_argument("--model", choices=list(MODELS), default=PREFERRED)
    sub.add_parser("people")
    a = ap.parse_args()
    if a.cmd == "index":
        began = time.time()
        index()
        print(f"in {time.time() - began:.1f} s")
    elif a.cmd == "people":
        print(json.dumps(people(), indent=1))
    else:
        began = time.time()
        for r in search(a.query, a.person, a.kind, a.k, a.model):
            print(f"[{r['score']}] {r['person']} / {r['kind']} / {r['file']} > {r['heading']} ({r['matched']})")
            print("   " + r["text"][:300].replace("\n", " "))
        print(f"in {time.time() - began:.2f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
