"""The private research archive: raw transcripts kept past Claude Code's 30-day cleanup, the
instructions each session ran under, and the redaction terms. Local only, never in git or a
release, readable by this account only.

    ~/craft-research-archive/                   (CRAFT_RESEARCH_ARCHIVE overrides)
      snapshots/<date>-initial/                 a one-off verified copy (manifest-*.jsonl beside it)
      live/transcripts/<as in ~/.claude/projects/<project>/>   kept current by preserve()
      live/manifest.jsonl                       one line per copy, append or new version
      instructions/<sha256>                     each instruction file's content, once per version
      private/redact.sha256                     SHA-256 of each term to mask (the terms are not stored)

Working data (masked) stays in app/logs/research/; nothing here is copied there.
"""

import hashlib
import json
import os
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path

INSTRUMENTATION = "research/1"


def archive() -> Path:
    return Path(os.environ.get("CRAFT_RESEARCH_ARCHIVE") or Path.home() / "craft-research-archive")


def _private_dir(p: Path) -> Path:
    p.mkdir(parents=True, exist_ok=True)
    os.chmod(p, 0o700)
    return p


def sha256(path: Path, limit: int | None = None) -> str:
    h, left = hashlib.sha256(), limit
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(1 << 20 if left is None else min(1 << 20, left))
            if not chunk:
                break
            h.update(chunk)
            if left is not None:
                left -= len(chunk)
                if left <= 0:
                    break
    return h.hexdigest()


# ---- raw transcripts --------------------------------------------------------

def preserve(source: Path) -> dict:
    """Bring the archive's copy of every file under `source` (a Claude Code project folder, its
    memory left out) up to date. A file that only grew gets its new tail appended; one that
    changed otherwise is kept as a new version beside the old. Running it again with nothing new
    does nothing. Returns the count of each action."""
    live = _private_dir(archive() / "live")
    dest = _private_dir(live / "transcripts")
    state_path = live / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    done = {"new": 0, "append": 0, "version": 0, "same": 0}
    log = []
    for src in sorted(source.rglob("*")):
        rel = src.relative_to(source)
        if not src.is_file() or rel.parts[0] == "memory":
            continue
        st = src.stat()
        key = str(rel)
        if state.get(key) == [st.st_mtime, st.st_size]:
            done["same"] += 1
            continue
        dst = dest / rel
        _private_dir(dst.parent)
        old = dst.stat().st_size if dst.exists() else None
        if old is None:
            action = "new"
            dst.write_bytes(src.read_bytes())
        elif st.st_size >= old and sha256(src, old) == sha256(dst):
            if st.st_size == old:
                action = "same"
            else:
                action = "append"
                with open(src, "rb") as fh, open(dst, "ab") as out:
                    fh.seek(old)
                    out.write(fh.read())
        else:
            n = 1
            while (dst.parent / f"{dst.name}.v{n}").exists():
                n += 1
            dst.rename(dst.parent / f"{dst.name}.v{n}")
            action = "version"
            dst.write_bytes(src.read_bytes())
        os.chmod(dst, 0o600)
        done[action] += 1
        state[key] = [st.st_mtime, st.st_size]
        if action != "same":
            log.append({"ts": datetime.now(UTC).isoformat(timespec="seconds"), "path": key, "action": action,
                        "bytes": dst.stat().st_size, "sha256": sha256(dst)})
    if log:
        with open(live / "manifest.jsonl", "a") as fh:
            fh.write("".join(json.dumps(r) + "\n" for r in log))
    state_path.write_text(json.dumps(state))
    return done


# ---- redaction of named terms (stored only as hashes) -----------------------

WORD = re.compile(r"[A-Za-z][A-Za-z0-9-]*")


_cache: dict = {}


def _terms() -> set[str]:
    p = archive() / "private" / "redact.sha256"
    try:
        key = (str(p), p.stat().st_mtime)
    except OSError:
        return set()
    if key not in _cache:
        _cache.clear()
        _cache[key] = set(p.read_text().split())
    return _cache[key]


def redact_terms(text: str, label: str = "[employer]") -> str:
    """The text with every word whose lower-case SHA-256 is listed replaced by `label`."""
    terms = _terms()
    if not terms or not text:
        return text
    return WORD.sub(lambda m: label if hashlib.sha256(m.group(0).lower().encode()).hexdigest() in terms
                    else m.group(0), text)


# ---- the conditions a session runs under ------------------------------------

AUTO_LOADED = ["CLAUDE.md"]                       # project instructions Claude Code loads at start
AVAILABLE = ["WORLD_CONFIG.md", "docs/circuit-build-process.md", "docs/circuit-data.md",
             "docs/reference.md", ".claude/settings.json"]
GROUPS = {"agents": [".claude/agents/*.md", "plugins/*/agents/*.md"],
          "skills": [".claude/skills/*/SKILL.md", "plugins/*/skills/*/SKILL.md"]}


def _keep(path: Path) -> str:
    """Store a file's content in the archive once per version; its SHA-256."""
    digest = sha256(path)
    store = _private_dir(archive() / "instructions")
    if not (store / digest).exists():
        (store / digest).write_bytes(path.read_bytes())
        os.chmod(store / digest, 0o600)
    return digest


def conditions(repo: Path, memory: Path) -> dict:
    """Fingerprints of the instructions available to a session. `auto_loaded` is what Claude
    Code loads by itself (CLAUDE.md, the memory index); everything else is only available."""
    def files(rels):
        return {r: _keep(repo / r) for r in rels if (repo / r).is_file()}
    auto = files(AUTO_LOADED)
    if (memory / "MEMORY.md").is_file():
        auto["memory/MEMORY.md"] = _keep(memory / "MEMORY.md")
    avail = files(AVAILABLE)
    avail.update({f"memory/{p.name}": _keep(p) for p in sorted(memory.glob("*.md")) if p.name != "MEMORY.md"})
    groups = {}
    for name, patterns in GROUPS.items():
        shas = {str(p.relative_to(repo)): _keep(p) for pat in patterns for p in sorted(repo.glob(pat))}
        groups[name] = {"files": len(shas), "sha256": hashlib.sha256(json.dumps(shas, sort_keys=True).encode()).hexdigest()}
        index = _private_dir(archive() / "instructions" / "index")
        (index / f"{groups[name]['sha256']}.json").write_text(json.dumps(shas, sort_keys=True))
    def git(*args):
        try:
            return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None
    tracked = list(auto) + list(avail) + ["plugins", ".claude/agents", ".claude/skills"]
    dirty = git("status", "--porcelain", "--", *[t for t in tracked if not t.startswith("memory/")])
    out = {"instrumentation": INSTRUMENTATION, "auto_loaded": auto, "available": avail, "groups": groups,
           "git": {"revision": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                   "differs": sorted(line[3:] for line in (dirty or "").splitlines())}}
    out["fingerprint"] = hashlib.sha256(json.dumps({k: out[k] for k in ("auto_loaded", "available", "groups")},
                                                   sort_keys=True).encode()).hexdigest()
    return out
