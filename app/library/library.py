"""Find who can help, which techniques exist and what they know: the agents, skills and research
of every person in Craft with Claude, by words and by meaning.

The markdown (docs/<group>/, .claude/agents, .claude/skills, plugins/) is the source of truth.
`index` reads it into one SQLite file:
- a catalog of agents and skills from their own front matter (name, description, skills, model...),
  with the relationships between them, rebuilt on every pass, nothing kept by hand;
- passages of every file, with the sources they cite, for full-text search (FTS5);
- vectors from one embedding model, from an OpenAI-compatible /v1/embeddings endpoint
  (EMBED_BASE_URL, EMBED_MODEL, EMBED_DIMS, EMBED_API_KEY); vectors longer than EMBED_DIMS are cut
  to it and re-normalised.

Searches rank by words and by meaning and merge the two (reciprocal rank fusion); with no embeddings
endpoint they use words only. `query` runs one bounded, read-only SELECT over the views in VIEWS.
Every search, query, index pass and embedding call is logged as a JSON line to LIBRARY_LOG.
Standard library only.

    python3 library.py index
    python3 library.py agents "Japanese houses with gardens"
    python3 library.py skills "angular sculptural forms for hair"
    python3 library.py search "how does Wright handle the roof edge" [--person wright] [--k 6]
    python3 library.py query "SELECT invoke_as, description FROM agents WHERE namespace = 'project'"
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
LOG = Path(os.environ.get("LIBRARY_LOG") or DB.parent / "activity.jsonl")
# Claude Code's record of installed plugins, to tell what the harness can use now from what is
# only in the library. Unreadable (not mounted): installed is unknown (null) for plugin content.
PLUGINS_FILE = Path(os.environ.get("LIBRARY_PLUGINS_FILE")
                    or Path.home() / ".claude" / "plugins" / "installed_plugins.json")
BASE_URL = os.environ.get("EMBED_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
API_KEY = os.environ.get("EMBED_API_KEY", "")

MODEL = os.environ.get("EMBED_MODEL", "nvidia/nemotron-3-embed-1b:free")
DIMS = int(os.environ.get("EMBED_DIMS", "2048"))
CHARS = 12000  # the most of a passage the model is sent
KEY = f"{MODEL}:{DIMS}"  # vectors are stored under this, so changing either re-embeds
QUERY_ROWS = int(os.environ.get("LIBRARY_QUERY_ROWS", "200"))  # the most rows a query returns
QUERY_SECONDS = float(os.environ.get("LIBRARY_QUERY_SECONDS", "2"))  # and the longest it runs
CELL_CHARS = 4000  # the most of one text cell a query returns

# What is in the library, and what kind of thing each file is. Research is the people's own
# folders under docs/; the documents at the top of docs/ are about running the project.
CORPUS = [
    ("docs/*/*.md", "research"),
    (".claude/agents/*.md", "agent"),
    (".claude/skills/*/SKILL.md", "skill"),
    ("plugins/*/agents/*.md", "agent"),
    ("plugins/*/skills/*/SKILL.md", "skill"),
    ("plugins/*/docs/**/*.md", "research"),
]
SKIP = ("docs/changes/", "docs/design/")  # project notes, not research
MAX_CHARS = 1400


def log_event(event: str, **fields) -> None:
    """One JSON line of library activity. Logging never stops the library."""
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a") as f:
            f.write(json.dumps({"t": round(time.time(), 3), "event": event, **fields}) + "\n")
    except OSError:
        pass


# -- reading the markdown ------------------------------------------------------------

def front_matter(text: str) -> tuple[dict, str]:
    """The YAML front matter of a markdown file (the flat `key: value` and `- item` lists agents
    and skills use) and the text after it."""
    m = re.match(r"^---\n(.*?)\n---\n?", text, re.S)
    if not m:
        return {}, text
    meta, key = {}, None
    for line in m[1].splitlines():
        item = re.match(r"^\s+-\s+(.*)", line)
        if item and key:
            if not isinstance(meta.get(key), list):
                meta[key] = []
            meta[key].append(item[1].strip().strip("'\""))
            continue
        kv = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if kv:
            key, value = kv[1], kv[2].strip()
            if value.startswith("[") and value.endswith("]"):
                meta[key] = [v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()]
            else:
                meta[key] = value.strip("'\"")
    return meta, text[m.end():]


def person_of(rel: str, kind: str) -> str:
    """Who a file is about, from its name: the agent, the research file's subject, or for a skill
    the first word of its name (the catalog replaces this with the research the skill cites)."""
    p = Path(rel)
    if kind == "skill":
        return p.parent.name.split("-")[0]
    return p.stem.lower()


# Front matter that is catalog structure or provenance, not metadata to return.
PROVENANCE_KEYS = ("name", "description", "research")
CITED = re.compile(r"(?:plugins/[\w-]+/)?docs/[\w-]+/[\w-]+\.md")


def namespace_of(rel: str, root: Path | None = None) -> str:
    """'project' for the repo's own agents and skills, else the name of the plugin that holds the
    file, as its .claude-plugin/plugin.json gives it (Claude Code invokes `<plugin>:<skill>`)."""
    if not rel.startswith("plugins/"):
        return "project"
    folder = rel.split("/")[1]
    try:
        return json.loads((root / "plugins" / folder / ".claude-plugin/plugin.json").read_text())["name"]
    except (TypeError, OSError, ValueError, KeyError):
        return folder


def chunks(text: str) -> list[tuple[str, str]]:
    """(heading path, passage) pieces of a markdown file, split at headings and then at
    paragraphs, each at most MAX_CHARS. The front matter is in the catalog, not here."""
    _, text = front_matter(text)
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


def installed_plugins(path: Path | None = None) -> set[str] | None:
    """Names of the plugins Claude Code has installed, or None when that cannot be known."""
    path = path or PLUGINS_FILE
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        return set() if path.parent.is_dir() else None
    except (OSError, ValueError):
        return None
    plugins = data.get("plugins", data) if isinstance(data, dict) else {}
    return {key.split("@")[0] for key in plugins}


def catalog(root: Path, files: dict[str, str], plugins: set[str] | None) -> tuple[list[dict], list[tuple]]:
    """Every agent and skill as a record from its own front matter, and how they relate:
    (records, relationships as (source, target, type)). A skill belongs to no agent: any agent may
    use any skill, and an agent's `skills:` list only says which it references. A skill's
    attribution is the people whose research it cites."""
    research = {rel for rel, kind in files.items() if kind == "research"}
    records, relations = [], []
    for rel, kind in sorted(files.items()):
        if kind not in ("agent", "skill"):
            continue
        meta, body = front_matter((root / rel).read_text(errors="replace"))
        ns = namespace_of(rel, root)
        name = meta.get("name") or (Path(rel).stem if kind == "agent" else Path(rel).parent.name)
        installed = 1 if ns == "project" else (None if plugins is None else int(ns in plugins))
        invoke_as = name if ns == "project" else f"{ns}:{name}"
        listed = meta.get("research") or []  # a skill's provenance, in front matter so it is not loaded
        listed = [listed] if isinstance(listed, str) else listed
        cited = sorted({c for c in [*listed, *CITED.findall(body)] if c in research}) if kind == "skill" else []
        relations += [(invoke_as, c, "cites") for c in cited]
        attribution = sorted({person_of(c, "research") for c in cited})
        if kind == "skill" and not attribution and any(person_of(r, "research") == person_of(rel, kind)
                                                       for r in research):
            attribution = [person_of(rel, kind)]  # no citation, but named after someone researched
        records.append({"path": rel, "kind": kind, "name": name, "namespace": ns, "invoke_as": invoke_as,
                        "description": meta.get("description", ""), "installed": installed,
                        "attribution": [name] if kind == "agent" else attribution,
                        "metadata": {k: v for k, v in meta.items() if k not in PROVENANCE_KEYS}})
    skills = {(r["namespace"], r["name"]): r for r in records if r["kind"] == "skill"}
    for agent in (r for r in records if r["kind"] == "agent"):
        listed = agent["metadata"].get("skills") or []
        for name in [listed] if isinstance(listed, str) else listed:
            skill = skills.get((agent["namespace"], name)) or skills.get(("project", name))
            relations.append((agent["invoke_as"], skill["invoke_as"] if skill else name, "references"))
    agents = {r["name"]: r["invoke_as"] for r in records if r["kind"] == "agent"}
    for rel, kind in files.items():
        if kind == "research" and person_of(rel, kind) in agents:
            relations.append((agents[person_of(rel, kind)], rel, "research"))
    return records, sorted(relations)


# -- embeddings ----------------------------------------------------------------------

def embed(texts: list[str], role: str) -> list[array.array]:
    """Unit-length vectors of DIMS numbers for texts, from the OpenAI-compatible endpoint.
    `role` is "query" or "passage" (the prefix the model expects). Every call is logged, with the
    usage the provider reports."""
    began = time.time()
    body = json.dumps({"model": MODEL, "input": [f"{role}: " + t[:CHARS] for t in texts]}).encode()
    req = urllib.request.Request(BASE_URL + "/embeddings", data=body, headers={
        "Content-Type": "application/json", **({"Authorization": f"Bearer {API_KEY}"} if API_KEY else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            reply = json.load(r)
    except OSError as e:
        log_event("embed", model=MODEL, role=role, texts=len(texts), ok=False, error=str(e)[:200],
                  ms=round(1000 * (time.time() - began)))
        raise
    log_event("embed", model=MODEL, role=role, texts=len(texts), ok=True, usage=reply.get("usage"),
              ms=round(1000 * (time.time() - began)))
    out = []
    for item in sorted(reply["data"], key=lambda d: d["index"]):
        v = item["embedding"][:DIMS]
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
        CREATE TABLE IF NOT EXISTS passage_sources (passage INTEGER, url TEXT);
        CREATE TABLE IF NOT EXISTS capabilities (
            id INTEGER PRIMARY KEY, path TEXT UNIQUE, kind TEXT, name TEXT, invoke_as TEXT, namespace TEXT,
            attribution TEXT, description TEXT, installed INTEGER, metadata TEXT, hash TEXT);
        CREATE VIRTUAL TABLE IF NOT EXISTS capabilities_fts USING fts5(name, description, tokenize='porter');
        CREATE TABLE IF NOT EXISTS capability_vectors (hash TEXT, model TEXT, vec BLOB, PRIMARY KEY (hash, model));
        CREATE TABLE IF NOT EXISTS relationships (source TEXT, target TEXT, type TEXT);
        DROP VIEW IF EXISTS agents; DROP VIEW IF EXISTS skills; DROP VIEW IF EXISTS sources;
        CREATE VIEW agents AS SELECT name, invoke_as, namespace, description, path, installed, metadata
            FROM capabilities WHERE kind = 'agent';
        CREATE VIEW skills AS SELECT name, invoke_as, namespace, attribution, description, path, installed, metadata
            FROM capabilities WHERE kind = 'skill';
        CREATE VIEW sources AS SELECT s.url, p.file, p.person, p.heading, p.id AS passage
            FROM passage_sources s JOIN passages p ON p.id = s.passage;
    """)
    con.commit()
    return con


def index(root: Path = ROOT, db: Path = DB, log=print) -> dict:
    """Rebuild the catalog, re-read changed files, drop removed ones, and embed anything that has
    no vector yet."""
    began = time.time()
    con = connect(db)
    files = corpus_files(root)
    records, relations = catalog(root, files, installed_plugins())
    credited = {r["path"]: (r["attribution"] or [None])[0] for r in records}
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
        person = credited[rel] if rel in credited else person_of(rel, kind)
        for heading, body in chunks(text):
            urls = sorted(set(re.findall(r"https?://[^\s)>\]]+", body)))
            cur = con.execute("INSERT INTO passages (file, kind, person, heading, text, sources) "
                              "VALUES (?,?,?,?,?,?)", (rel, kind, person, heading, body, " ".join(urls)))
            con.execute("INSERT INTO passages_fts (rowid, text, heading, person) VALUES (?,?,?,?)",
                        (cur.lastrowid, body, heading, person))
            con.executemany("INSERT INTO passage_sources VALUES (?,?)", [(cur.lastrowid, u) for u in urls])
        con.execute("INSERT OR REPLACE INTO files VALUES (?,?,?)", (rel, h, kind))
        changed += 1
    for rel, person in credited.items():  # attribution can change with another file
        con.execute("UPDATE passages SET person = ? WHERE file = ? AND person IS NOT ?", (person, rel, person))
    con.execute("DELETE FROM capabilities")
    con.execute("DELETE FROM capabilities_fts")
    con.execute("DELETE FROM relationships")
    for r in records:
        h = hashlib.sha256(f"{r['name']}\n{r['description']}".encode()).hexdigest()
        cur = con.execute("INSERT INTO capabilities (path, kind, name, invoke_as, namespace, attribution, "
                          "description, installed, metadata, hash) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (r["path"], r["kind"], r["name"], r["invoke_as"], r["namespace"],
                           ",".join(r["attribution"]),
                           r["description"], r["installed"], json.dumps(r["metadata"]), h))
        con.execute("INSERT INTO capabilities_fts (rowid, name, description) VALUES (?,?,?)",
                    (cur.lastrowid, r["name"].replace("-", " "), r["description"]))
    con.executemany("INSERT INTO relationships VALUES (?,?,?)", relations)
    con.commit()
    embedded = _embed_missing(con, log)
    total = con.execute("SELECT COUNT(*) FROM passages").fetchone()[0]
    log(f"{len(files)} files, {changed} changed, {total} passages, {len(records)} agents and skills; "
        f"embedded {embedded}")
    stats = {"files": len(files), "changed": changed, "passages": total, "capabilities": len(records),
             "embedded": embedded}
    if changed or embedded:
        log_event("index", **stats, ms=round(1000 * (time.time() - began)))
    return stats


def _embed_missing(con, log) -> int:
    """Embed passages and catalog records with no vector under KEY; stop quietly when the endpoint is down."""
    passages = con.execute("SELECT id, heading || char(10) || text FROM passages WHERE id NOT IN "
                           "(SELECT passage FROM vectors WHERE model = ?)", (KEY,)).fetchall()
    records = con.execute("SELECT DISTINCT hash, name || char(10) || description FROM capabilities WHERE hash NOT IN "
                          "(SELECT hash FROM capability_vectors WHERE model = ?)", (KEY,)).fetchall()
    todo = [("vectors", pid, t) for pid, t in passages] + [("capability_vectors", h, t) for h, t in records]
    embedded = 0
    for i in range(0, len(todo), 16):
        batch = todo[i:i + 16]
        try:
            vecs = embed([t for _, _, t in batch], "passage")
        except OSError as e:  # endpoint down: the next run fills the gap
            log(f"embeddings unavailable ({e}); {len(todo) - embedded} left for later")
            break
        for (table, key, _), v in zip(batch, vecs):
            con.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?,?)", (key, KEY, v.tobytes()))
        con.commit()
        embedded += len(batch)
    return embedded


def drop_file(con, rel: str) -> None:
    ids = [r[0] for r in con.execute("SELECT id FROM passages WHERE file = ?", (rel,))]
    for pid in ids:
        con.execute("DELETE FROM passages_fts WHERE rowid = ?", (pid,))
        con.execute("DELETE FROM vectors WHERE passage = ?", (pid,))
        con.execute("DELETE FROM passage_sources WHERE passage = ?", (pid,))
    con.execute("DELETE FROM passages WHERE file = ?", (rel,))
    con.execute("DELETE FROM files WHERE path = ?", (rel,))


# -- search --------------------------------------------------------------------------

def rrf(*rankings: list, k: int = 60) -> list[tuple]:
    """Reciprocal rank fusion: each list adds 1/(k + rank) to every id it contains."""
    score: dict = {}
    for ranking in rankings:
        for rank, pid in enumerate(ranking):
            score[pid] = score.get(pid, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score.items(), key=lambda kv: -kv[1])


def _many(value) -> list[str]:
    """A filter given as one value, a comma-separated string or a list."""
    if not value:
        return []
    items = value if isinstance(value, (list, tuple)) else str(value).split(",")
    return [str(v).strip() for v in items if str(v).strip()]


def _filter_sql(person=None, kind=None):
    where, args = [], []
    for column, value in (("p.person", person), ("p.kind", kind)):
        values = [v.lower() for v in _many(value)]
        if values:
            where.append(f"{column} IN ({','.join('?' * len(values))})")
            args += values
    return (" AND " + " AND ".join(where)) if where else "", args


def _words(query: str) -> str:
    return " OR ".join(f'"{w}"' for w in re.findall(r"[A-Za-z0-9]{2,}", query))


def _query_vector(query: str, state: dict):
    """The query's vector, embedded once per search; None when the endpoint is down."""
    if "vector" not in state:
        try:
            state["vector"] = embed([query], "query")[0]
        except OSError:
            state["vector"] = None
    return state["vector"]


def _nearest(q, rows, depth: int) -> list:
    scored = []
    for key, blob in rows:
        v = array.array("f")
        v.frombytes(blob)
        scored.append((sum(a * b for a, b in zip(q, v)), key))
    return [key for _, key in sorted(scored, key=lambda s: -s[0])[:depth]]


def _rank_passages(con, query: str, extra: str, args: list, depth: int, state: dict) -> tuple[list, list]:
    words = _words(query)
    by_words = [r[0] for r in con.execute(
        f"SELECT p.id FROM passages_fts f JOIN passages p ON p.id = f.rowid "
        f"WHERE passages_fts MATCH ?{extra} ORDER BY bm25(passages_fts) LIMIT ?",
        (words, *args, depth))] if words else []
    q = _query_vector(query, state)
    by_meaning = []
    if q is not None:
        rows = con.execute(f"SELECT v.passage, v.vec FROM vectors v JOIN passages p ON p.id = v.passage "
                           f"WHERE v.model = ?{extra}", (KEY, *args)).fetchall()
        by_meaning = _nearest(q, rows, depth)
    return by_words, by_meaning


def search(query: str, person=None, kind=None, k: int = 6, db: Path = DB, depth: int = 40,
           provenance: bool = False) -> list[dict]:
    """The k passages that best answer the query, by words and meaning together. `person` and
    `kind` each take one value, a comma-separated string or a list. The sources a passage cites
    are returned only with `provenance`."""
    began, state = time.time(), {}
    con = connect(db)
    extra, args = _filter_sql(person, kind)
    by_words, by_meaning = _rank_passages(con, query, extra, args, depth, state)
    out = []
    for pid, score in rrf(by_words, by_meaning)[:k]:
        file, kind_, who, heading, text, sources = con.execute(
            "SELECT file, kind, person, heading, text, sources FROM passages WHERE id = ?", (pid,)).fetchone()
        hit = {"id": pid, "file": file, "kind": kind_, "person": who, "heading": heading, "text": text,
               "score": round(score, 4),
               "matched": ("words " if pid in by_words else "") + ("meaning" if pid in by_meaning else "")}
        if provenance:
            hit["sources"] = sources.split() if sources else []
        out.append(hit)
    log_event("search", query=query[:500], person=person, kind=kind, k=k, provenance=provenance,
              results=[r["id"] for r in out],
              meaning=state.get("vector") is not None, ms=round(1000 * (time.time() - began)))
    return out


def find(kind: str, query: str, limit: int = 5, namespace=None, installed_only: bool = False,
         db: Path = DB, depth: int = 40, provenance: bool = False) -> list[dict]:
    """Agents or skills (`kind`) ranked for a need: by their own name and description, and by the
    passages of their files (for an agent, also of the skills it references), by words and meaning.
    Attribution and research files are returned only with `provenance`."""
    began, state = time.time(), {}
    con = connect(db)
    where, args = ["c.kind = ?"], [kind]
    spaces = _many(namespace)
    if spaces:
        where.append(f"c.namespace IN ({','.join('?' * len(spaces))})")
        args += spaces
    if installed_only:
        where.append("c.installed = 1")
    cond = " AND ".join(where)
    allowed = {r[0] for r in con.execute(f"SELECT c.id FROM capabilities c WHERE {cond}", args)}
    words = _words(query)
    by_words = [r[0] for r in con.execute(
        "SELECT rowid FROM capabilities_fts WHERE capabilities_fts MATCH ? ORDER BY bm25(capabilities_fts) LIMIT ?",
        (words, depth * 4))] if words else []
    by_words = [i for i in by_words if i in allowed][:depth]
    q = _query_vector(query, state)
    by_meaning = []
    if q is not None:
        rows = con.execute(f"SELECT c.id, v.vec FROM capabilities c JOIN capability_vectors v "
                           f"ON v.hash = c.hash AND v.model = ? WHERE {cond}", (KEY, *args)).fetchall()
        by_meaning = _nearest(q, rows, depth)
    # Passages vote for the agent or skill whose file they come from (and an agent's skills for it).
    by_file = {path: cid for cid, path in con.execute(
        f"SELECT c.id, c.path FROM capabilities c WHERE {cond}", args)}
    if kind == "agent":  # a skill only one agent references also speaks for that agent
        for cid, skill_path in con.execute(
                f"SELECT c.id, s.path FROM capabilities c JOIN relationships r ON r.source = c.invoke_as "
                f"JOIN capabilities s ON s.invoke_as = r.target AND s.kind = 'skill' "
                f"WHERE {cond} AND r.type = 'references' AND (SELECT COUNT(*) FROM relationships x "
                f"WHERE x.target = r.target AND x.type = 'references') = 1", args):
            by_file.setdefault(skill_path, cid)
    pw, pm = _rank_passages(con, query, " AND p.kind IN ('agent','skill')", [], depth * 3, state)
    why: dict[int, str] = {}

    def vote(ranking):
        out = []
        for pid in ranking:
            file, heading = con.execute("SELECT file, heading FROM passages WHERE id = ?", (pid,)).fetchone()
            cid = by_file.get(file)
            if cid is not None and cid not in out:
                out.append(cid)
                why.setdefault(cid, f"{file} > {heading}")
        return out[:depth]

    ranked = rrf(by_words, by_meaning, vote(pw), vote(pm))[:max(1, limit)]
    out = []
    for cid, score in ranked:
        name, invoke_as, ns, attribution, desc, path, installed, meta = con.execute(
            "SELECT name, invoke_as, namespace, attribution, description, path, installed, metadata "
            "FROM capabilities WHERE id = ?", (cid,)).fetchone()
        rec = {"name": name, "invoke_as": invoke_as, "namespace": ns, "description": desc, "path": path,
               "installed": None if installed is None else bool(installed), "score": round(score, 4),
               "matched_passage": why.get(cid)}
        if kind == "agent":
            rec["references_skills"] = [r[0] for r in con.execute(
                "SELECT target FROM relationships WHERE source = ? AND type = 'references'", (invoke_as,))]
            if provenance:
                rec["research"] = [r[0] for r in con.execute(
                    "SELECT target FROM relationships WHERE source = ? AND type = 'research'", (invoke_as,))]
        else:
            if provenance:
                rec["attribution"] = attribution.split(",") if attribution else []
                rec["research"] = [r[0] for r in con.execute(
                    "SELECT target FROM relationships WHERE source = ? AND type = 'cites'", (invoke_as,))]
            rec["referenced_by"] = [r[0] for r in con.execute(
                "SELECT source FROM relationships WHERE target = ? AND type = 'references'", (invoke_as,))]
        rec["metadata"] = {k: v for k, v in json.loads(meta).items() if k != "skills"}
        out.append(rec)
    log_event(f"search_{kind}s", query=query[:500], namespace=namespace, installed_only=installed_only,
              provenance=provenance,
              limit=limit, results=[r["invoke_as"] for r in out], meaning=state.get("vector") is not None,
              ms=round(1000 * (time.time() - began)))
    return out


# -- schema and read-only queries ----------------------------------------------------

VIEWS = {
    "agents": "Every agent: name, invoke_as (the name the harness uses; plugin agents are "
              "'<plugin>:<name>'), namespace ('project' or the plugin), description, path, installed "
              "(1 the harness has it now, 0 not installed, null unknown), metadata (other front matter, JSON).",
    "skills": "Every skill, usable by any agent: name, invoke_as, namespace, attribution (comma-separated "
              "people whose research it cites), description, path, installed, metadata (JSON).",
    "relationships": "source, target, type: 'references' (an agent lists a skill it commonly uses; "
                     "descriptive, not a restriction), 'cites' (a skill's research file, provenance), "
                     "'research' (an agent's research file, provenance).",
    "passages": "Every passage: id, file, kind ('agent', 'skill' or 'research'), person, heading, text, "
                "sources (space-separated URLs).",
    "sources": "Every cited URL: url, file, person, heading, passage (a passages id).",
    "files": "Every indexed file: path, hash, kind.",
    "passages_fts": "Full-text index of passages (rowid = passages.id; columns text, heading, person). "
                    "Use `passages_fts MATCH 'words'` and ORDER BY bm25(passages_fts).",
}


def schema() -> dict:
    """What can be queried: the views, their columns, the relationships and the limits."""
    con = connect(DB)
    columns = {v: [r[1] for r in con.execute(f"PRAGMA table_info({v})")] for v in VIEWS}
    return {"views": {v: {"about": about, "columns": columns[v]} for v, about in VIEWS.items()},
            "query": f"query_library runs one read-only SELECT (or WITH ... SELECT) over these views, "
                     f"with ? parameters; at most {QUERY_ROWS} rows, {QUERY_SECONDS:g} s, and "
                     f"{CELL_CHARS} characters a cell.",
            "embeddings": {"model": MODEL, "dims": DIMS}}


_PRAGMA, _READ, _SELECT, _FUNCTION, _RECURSIVE = 19, 20, 21, 31, 33
_HIDDEN = {"vectors", "capability_vectors"}  # tables nothing in VIEWS exposes


def query(sql: str, params: list | None = None, db: Path = DB) -> dict:
    """Run one read-only SELECT over VIEWS, bounded in rows, time and cell size."""
    began = time.time()
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    con.execute("PRAGMA query_only = ON")

    def allow(action, arg1, arg2, dbname, source):
        if action in (_SELECT, _FUNCTION, _RECURSIVE):
            return sqlite3.SQLITE_OK
        if action == _READ and dbname is None:
            return sqlite3.SQLITE_OK  # a WITH table of the query's own
        if action == _READ and dbname == "main" and arg1 not in _HIDDEN and (
                arg1 in VIEWS or source in VIEWS or arg1.startswith("passages_fts_")):
            return sqlite3.SQLITE_OK  # a view, what a view reads, or the full-text index's own tables
        if action == _PRAGMA and arg1 == "data_version" and arg2 is None:
            return sqlite3.SQLITE_OK  # FTS5 asks this itself
        return sqlite3.SQLITE_DENY

    con.set_authorizer(allow)
    deadline = began + QUERY_SECONDS
    con.set_progress_handler(lambda: int(time.time() > deadline), 10000)
    try:
        cur = con.execute(sql, params or [])
        names = [d[0] for d in cur.description or []]
        rows = cur.fetchmany(QUERY_ROWS + 1)
        result = {"columns": names,
                  "rows": [[v[:CELL_CHARS] if isinstance(v, str) else v for v in r] for r in rows[:QUERY_ROWS]],
                  "truncated": len(rows) > QUERY_ROWS}
        log_event("query", sql=sql[:2000], rows=len(result["rows"]), truncated=result["truncated"],
                  ms=round(1000 * (time.time() - began)))
        return result
    except sqlite3.Error as e:
        error = (f"stopped after {QUERY_SECONDS:g} s" if "interrupted" in str(e)
                 else f"{e}: only one SELECT over the views in library_schema is allowed")
        log_event("query", sql=sql[:2000], error=error, ms=round(1000 * (time.time() - began)))
        return {"error": error}
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("index")
    for name in ("agents", "skills"):
        s = sub.add_parser(name)
        s.add_argument("query")
        s.add_argument("--limit", type=int, default=5)
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("--person")
    s.add_argument("--kind")
    s.add_argument("--k", type=int, default=6)
    s = sub.add_parser("query")
    s.add_argument("sql")
    sub.add_parser("schema")
    a = ap.parse_args()
    began = time.time()
    if a.cmd == "index":
        index()
    elif a.cmd in ("agents", "skills"):
        for r in find(a.cmd[:-1], a.query, a.limit):
            print(f"[{r['score']}] {r['invoke_as']} ({r['namespace']}, installed {r['installed']}): "
                  f"{r['description'][:160]}")
    elif a.cmd == "query":
        print(json.dumps(query(a.sql), indent=1))
    elif a.cmd == "schema":
        print(json.dumps(schema(), indent=1))
    else:
        for r in search(a.query, a.person, a.kind, a.k):
            print(f"[{r['score']}] {r['person']} / {r['kind']} / {r['file']} > {r['heading']} ({r['matched']})")
            print("   " + r["text"][:300].replace("\n", " "))
    print(f"in {time.time() - began:.2f} s", file=sys.stderr)


if __name__ == "__main__":
    main()
