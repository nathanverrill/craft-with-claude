"""Logging for analysis and reports. Everything stays on this computer, in logs/
(gitignored: it holds the prompts as typed).

- logs/events.jsonl: one line per thing the bridge did, appended as it happens:
  prompts heard, status steps, every batch of blocks sent (cells per block type,
  errors, seconds), undos, surveys, exports, world switches, backups, deploys.
- logs/turns.jsonl: one line per turn of every Claude Code session in this
  project, read from Claude Code's own transcripts (which it deletes after a
  while, so they are copied here): the prompt, start and end, time to first
  reply, tokens per model (input, cache writes, cache reads, output, thinking),
  tool calls, files written or edited, and every agent it started with that
  agent's own time, model, tokens and tools; and for the turn and each agent,
  the skills it used (preloaded from its definition, invoked with the Skill
  tool, or read as files), the research docs (docs/) it read, and its `--say`
  words (digits folded), for `bridge report --credits` (bridge/credit_report.py).
- logs/blocks.jsonl: every block command the bridge sends to the world, one line
  each (fill, setblock, place template), with what it was for and any error;
  CRAFT_LOG_BLOCKS=0 turns it off.
- logs/worlds.jsonl: a snapshot of each world (size on disk, builds, blocks
  placed) whenever a world is switched or saved and whenever a report is made.

`python3 -m bridge report` joins these with git history into a Markdown report
whose request lines read "achieved X, measured by Y, by doing Z".
"""

import json
import os
import re
import statistics
import subprocess
import time
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

LOGS = Path("logs")
EVENTS = LOGS / "events.jsonl"
RESEARCH = LOGS / "research"
VERSION = 4  # what parse_session records; each version writes its own file and never rewrites an older one
TURNS = RESEARCH / f"turns.v{VERSION}.jsonl"  # v3 and before: logs/turns.jsonl, kept as it was
CONDITIONS = RESEARCH / "conditions.jsonl"
WORLDS = LOGS / "worlds.jsonl"
BLOCKS = LOGS / "blocks.jsonl"
STATE = RESEARCH / f".collected.v{VERSION}.json"
SCHEMA = f"turn/{VERSION}"

# What is masked in the logs, whatever was said: email addresses, network
# addresses, and anything given as a password, token or key.
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SECRET = re.compile(r"(?i)\b(password|passwd|pwd|token|secret|api[_ -]?key)(\s*(?:is|=|:)\s*)(\S+)")
KEYLIKE = re.compile(r"\b(?:sk-[\w-]{16,}|gh[pousr]_\w{20,}|AKIA[0-9A-Z]{16})\b")


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def current_request() -> str | None:
    """The id of this run's request now open (`bridge status start` ... `done`), for tying a log
    line to the bar named after it in the server's log."""
    try:
        from .status import state_path
        return json.loads(state_path().read_text()).get("id")
    except (OSError, ValueError):
        return None


def log_blocks(cmds: list[str], label: str | None, transport: str,
               errors: dict[int, str] | None = None) -> None:
    """Append one line per block command sent to the world: the command (so where and
    what), what it was for and, when the server refused it, its reply. Never breaks
    the command that logs. CRAFT_LOG_BLOCKS=0 turns it off."""
    if os.environ.get("CRAFT_LOG_BLOCKS", "1").strip().lower() in ("0", "false", "off", "no"):
        return
    try:
        from . import worlds
        try:
            world = worlds.level()
        except SystemExit:
            world = None
        ts, errors, req = now_iso(), errors or {}, current_request()
        LOGS.mkdir(exist_ok=True)
        with BLOCKS.open("a") as fh:
            for i, cmd in enumerate(cmds):
                line = {"ts": ts, "world": world, "req": req, "label": label, "transport": transport, "command": cmd}
                if i in errors:
                    line["error"] = errors[i][:300]
                fh.write(json.dumps(line) + "\n")
    except OSError:
        pass


def private(text: str) -> str:
    """The text with email addresses, network addresses and secrets masked."""
    from .serverlog import redact
    text = EMAIL.sub("<email>", text)
    text = SECRET.sub(lambda m: m.group(1) + m.group(2) + "<secret>", text)
    return redact(KEYLIKE.sub("<secret>", text))


def mask(text: str) -> str:
    """For the research working data: `private`, and the named terms in the archive's list masked."""
    from .research import redact_terms
    return private(redact_terms(text))


PASTED = re.compile(r"<pasted_content[^>]*>.*?</pasted_content[^>]*>", re.S)


def input_class(text: str) -> str:
    """What a user row holds, by rule (derived, not observed): human, pasted, mixed (typed words
    and pasted material), continuation, command, notification or interruption."""
    t = text.lstrip()
    if t.startswith(("<command-name>", "<command-message>")):
        return "command"
    if t.startswith(("<task-notification", "[SYSTEM NOTIFICATION")) or "<agent-message" in t[:300] \
            or t.startswith("<system-reminder"):
        return "notification"
    if t.startswith("This session is being continued from a previous conversation"):
        return "continuation"
    if t.startswith("[Request interrupted by user"):
        return "interruption"
    if "<pasted_content" in t:
        return "mixed" if PASTED.sub("", t).strip() else "pasted"
    return "human"


def scrub(path: Path) -> int:
    """Mask what `private` masks in a log already written; the lines changed."""
    if not path.exists():
        return 0
    lines = path.read_text().splitlines(keepends=True)
    clean = [private(line) for line in lines]
    changed = sum(a != b for a, b in zip(lines, clean))
    if changed:
        path.write_text("".join(clean))
    return changed


def log_event(kind: str, **data) -> None:
    """Append one event. Logging never breaks the command that logs."""
    try:
        from . import worlds
        try:
            world = worlds.level()
        except SystemExit:
            world = None
        LOGS.mkdir(exist_ok=True)
        with EVENTS.open("a") as fh:
            fh.write(mask(json.dumps({"ts": now_iso(), "kind": kind, "world": world, "req": current_request(),
                                         **data}, default=str)) + "\n")
    except OSError:
        pass


def block_cells(cmds: list[str]) -> dict[str, int]:
    """Cells each block type covers in fill/setblock commands (a hollow or
    outline fill counts its whole box: an upper bound)."""
    out: Counter = Counter()
    for cmd in cmds:
        parts = cmd.split()
        if not parts:
            continue
        if parts[0] == "fill" and len(parts) >= 8:
            v = [int(p) for p in parts[1:7]]
            n = (abs(v[3] - v[0]) + 1) * (abs(v[4] - v[1]) + 1) * (abs(v[5] - v[2]) + 1)
            out[parts[7].split("[")[0].removeprefix("minecraft:")] += n
        elif parts[0] == "setblock" and len(parts) >= 5:
            out[parts[4].split("[")[0].removeprefix("minecraft:")] += 1
    return dict(out)


# ---- Claude Code transcripts -------------------------------------------------

def projects_dir() -> Path:
    """Claude Code's transcript folder for this project."""
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd().parent).resolve()
    return Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(root))


def _text(content) -> str | None:
    """The typed text of a user row, or None for tool results."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
            return None
        return " ".join(b.get("text", "") for b in content
                        if isinstance(b, dict) and b.get("type") == "text") or None
    return None


def _kind(text: str) -> str:
    t = text.lstrip()
    if t.startswith(("<command-name>", "<command-message>")):
        return "command"
    if t.startswith(("<task-notification", "[SYSTEM NOTIFICATION")) or "<agent-message" in t[:300]:
        return "notification"
    return "prompt"


def _ts(row) -> float | None:
    try:
        return datetime.fromisoformat(row["timestamp"]).timestamp()
    except (KeyError, ValueError, AttributeError):
        return None


class Usage:
    """Tokens and calls per model, counting each API message once."""

    def __init__(self):
        self.seen: set = set()
        self.models: dict = defaultdict(Counter)
        self.tools: Counter = Counter()
        self.tool_ids: set = set()
        self.peak = 0

    def add(self, row) -> list[dict]:
        msg = row.get("message") or {}
        mid = msg.get("id")
        if mid and mid not in self.seen and msg.get("usage"):
            self.seen.add(mid)
            u, m = msg["usage"], self.models[msg.get("model", "?")]
            m["calls"] += 1
            m["input"] += (u.get("input_tokens") or 0)
            m["cache_write"] += (u.get("cache_creation_input_tokens") or 0)
            m["cache_read"] += (u.get("cache_read_input_tokens") or 0)
            m["output"] += (u.get("output_tokens") or 0)
            m["thinking"] += ((u.get("output_tokens_details") or {}).get("thinking_tokens") or 0)
            self.peak = max(self.peak, (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
                            + (u.get("cache_read_input_tokens") or 0))  # context sent with one call
        uses = []
        for block in msg.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" \
                    and block.get("id") not in self.tool_ids:
                self.tool_ids.add(block.get("id"))
                self.tools[block.get("name", "?")] += 1
                uses.append(block)
        return uses

    def as_dict(self) -> dict:
        return {"models": {k: dict(v) for k, v in self.models.items()},
                "tools": dict(self.tools), "peak_context_tokens": self.peak}


def _file_change(block) -> dict | None:
    name, inp = block.get("name"), block.get("input") or {}
    if name == "Write":
        return {"path": inp.get("file_path"), "op": "write",
                "lines": len(str(inp.get("content", "")).splitlines())}
    if name == "Edit":
        old = len(str(inp.get("old_string", "")).splitlines())
        new = len(str(inp.get("new_string", "")).splitlines())
        return {"path": inp.get("file_path"), "op": "edit", "added": new, "removed": old}
    return None


# ---- skills, research docs and --say words (for credit) -------------------------

REPO = Path(__file__).resolve().parents[2]
SKILL_PATH = re.compile(r"(?:\.claude/skills|plugins/[^/]+/skills)/([^/]+)/")
SKILL_LOADED = re.compile(r"<command-name>/?([\w:.-]+)</command-name>\s*<skill-format>true")
SAY = re.compile(r"""--say\s+(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|(\S+))""")
COMMAND = re.compile(r"<command-name>/?([\w:.-]+)</command-name>")


def bare_skill(name: str) -> str:
    """A skill's own name: `formula-1:f1-rules` and `f1-rules` are the same skill."""
    return name.rsplit(":", 1)[-1]


def skill_names() -> set[str]:
    """Every skill this project and its plugins hold."""
    return {p.parent.name for p in list(REPO.glob(".claude/skills/*/SKILL.md"))
            + list(REPO.glob("plugins/*/skills/*/SKILL.md"))}


def agent_definition(agent_type: str | None) -> Path | None:
    """The file defining an agent type (`scar`, `formula-1:f1`), if this project has it."""
    if not agent_type:
        return None
    plugin, _, name = agent_type.rpartition(":")
    path = (REPO / "plugins" / plugin / "agents" / f"{name}.md" if plugin
            else REPO / ".claude" / "agents" / f"{name}.md")
    if not path.exists() and not plugin:
        path = next(iter(REPO.glob(f"plugins/*/agents/{name}.md")), path)
    return path if path.exists() else None


def defined_skills(agent_type: str | None) -> list[str]:
    """The `skills:` an agent's definition preloads."""
    path = agent_definition(agent_type)
    if not path:
        return []
    out, inside = [], False
    for line in path.read_text().splitlines()[1:]:
        if line.strip() == "---":
            break
        if re.match(r"skills:\s*$", line):
            inside = True
        elif inside and (m := re.match(r"\s+-\s*([\w:.-]+)", line)):
            out.append(bare_skill(m.group(1)))
        elif inside and line and not line[0].isspace():
            inside = False
    return out


def repo_path(path: str) -> str | None:
    """A path as the repo names it (`docs/builders/scar.md`), from the main checkout, a
    worktree or relative to app/; None for a file outside this project."""
    if path.startswith("/"):
        root = str(REPO).split("/.claude/worktrees/")[0] + "/"
        if not path.startswith(root):
            return None
        path = re.sub(r"^\.claude/worktrees/[^/]+/", "", path[len(root):])
    while path.startswith(("./", "../")):
        path = path.split("/", 1)[1]
    return path


class Credit:
    """What one turn or agent drew on: skills preloaded, invoked and read, research docs
    read, and the --say words of its puts (digits folded, so tile 3,4 and 5,6 are one)."""

    def __init__(self):
        self.preloaded: list[str] = []
        self.invoked: Counter = Counter()
        self.read: Counter = Counter()
        self.docs: Counter = Counter()
        self.says: list[str] = []
        self.started = False  # the first reply: skills loaded before it were preloaded

    def row(self, row) -> None:
        """A transcript row other than a tool call: preloaded skills arrive as meta rows."""
        if row.get("type") == "assistant":
            self.started = True
            return
        if self.started or row.get("type") != "user" or not row.get("isMeta"):
            return
        content = (row.get("message") or {}).get("content")
        texts = [content] if isinstance(content, str) else \
            [b.get("text", "") for b in content or [] if isinstance(b, dict)]
        for text in texts:
            for name in SKILL_LOADED.findall(text or ""):
                if bare_skill(name) not in self.preloaded:
                    self.preloaded.append(bare_skill(name))

    def tool(self, block) -> None:
        name, inp = block.get("name"), block.get("input") or {}
        if name == "Skill" and inp.get("skill"):
            self.invoked[bare_skill(str(inp["skill"]))] += 1
        elif name == "Read" and isinstance(inp.get("file_path"), str) and (rel := repo_path(inp["file_path"])):
            if m := SKILL_PATH.match(rel):
                self.read[m.group(1)] += 1
            elif rel.startswith("docs/"):
                self.docs[rel] += 1
        elif name == "Bash" and "--say" in str(inp.get("command", "")):
            for m in SAY.finditer(str(inp["command"])):
                say = private(" ".join(re.sub(r"\d+", "#", next(g for g in m.groups() if g is not None)).split()))[:120]
                if say and say not in self.says and len(self.says) < 40:
                    self.says.append(say)

    def as_dict(self, preloaded_fallback: list[str] | None = None) -> dict:
        pre, source = self.preloaded, "transcript"
        if not pre and preloaded_fallback:
            pre, source = preloaded_fallback, "definition"
        out = {"skills": {"preloaded": pre, "invoked": dict(self.invoked), "read": dict(self.read)},
               "docs_read": dict(self.docs), "says": self.says}
        if pre:
            out["skills"]["preloaded_from"] = source
        return out


def _agent(path: Path) -> dict:
    meta_path = path.with_suffix(".meta.json")
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    usage, times, credit = Usage(), [], Credit()
    files, prompt, meta_brief = [], None, None
    for line in path.open():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if (t := _ts(row)) is not None:
            times.append(t)
        if prompt is None and row.get("type") == "user" and not row.get("isMeta"):
            prompt = _text((row.get("message") or {}).get("content"))  # the brief as the agent got it
        elif meta_brief is None and row.get("type") == "user" and row.get("isMeta"):
            meta_brief = _text((row.get("message") or {}).get("content"))  # some agents get it as a meta row
        credit.row(row)
        if row.get("type") == "assistant":
            for block in usage.add(row):
                credit.tool(block)
                if change := _file_change(block):
                    files.append(change)
    return {"id": path.stem.removeprefix("agent-"), "type": meta.get("agentType"),
            "description": meta.get("description"), "model": meta.get("model"),
            "tool_use_id": meta.get("toolUseId"), "subagent_type": meta.get("agentType"),
            "prompt": mask(prompt or meta_brief) if (prompt or meta_brief) else None,
            "brief_from_meta_row": bool(meta_brief and not prompt),
            "brief_chars": len(prompt or meta_brief) if (prompt or meta_brief) else None,
            "start": min(times) if times else None, "end": max(times) if times else None,
            "seconds": round(max(times) - min(times), 1) if times else None,
            "files_changed": files, **usage.as_dict(),
            **credit.as_dict(defined_skills(meta.get("agentType")))}


def parse_session(path: Path) -> list[dict]:
    """The turns of one session transcript, with the agents each one started."""
    session = path.stem
    agents = {}
    sub = path.parent / session / "subagents"
    if sub.is_dir():
        for p in sub.glob("agent-*.jsonl"):
            a = _agent(p)
            agents[a.get("tool_use_id") or a["id"]] = a
    turns, cur, known_skills = [], None, skill_names()

    def close():
        if cur:
            cur.update(cur.pop("_usage").as_dict())
            cur.update(cur.pop("_credit").as_dict())
            times = cur.pop("_times")
            cur["end"] = max(times) if times else cur["start"]
            cur["seconds"] = round(cur["end"] - cur["start"], 1)
            turns.append(cur)

    def new(text: str, uuid, t: float, row: dict) -> dict:
        cls = input_class(text)
        return {"schema": SCHEMA, "session": session, "turn": uuid, "start": t,
                "kind": {"command": "command", "human": "prompt", "pasted": "prompt", "mixed": "prompt"}
                .get(cls, "notification"), "input_class": cls, "derived": ["kind", "input_class"],
                "prompt": mask(text), "prompt_chars": len(text), "prompt_words": len(text.split()),
                "claude_code_version": row.get("version"), "hook_ended": False,
                "first_reply_seconds": None, "files_changed": [], "agents": [], "denied": 0,
                "tool_errors": 0, "compactions": 0, "_usage": Usage(), "_credit": Credit(), "_times": [t]}

    queued = None  # a prompt queued before a hook may end it unseen by the model
    for line in path.open():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        t = _ts(row)
        if row.get("type") == "queue-operation" and row.get("operation") == "enqueue" \
                and isinstance(row.get("content"), str):
            queued = (row["content"], t)
            continue
        if row.get("type") == "system" and row.get("preventContinuation") and queued:
            close()  # the prompt hook did the request itself (a quick phrase): a turn with no reply
            cur = new(queued[0], row.get("uuid"), t or queued[1], row)
            cur["hook_ended"] = True
            close()
            cur, queued = None, None
            continue
        if row.get("type") == "system" and row.get("subtype") == "compact_boundary" and cur:
            cur["compactions"] += 1
        if row.get("type") == "user" and not row.get("isMeta") and not row.get("isSidechain"):
            queued = None
            text = _text((row.get("message") or {}).get("content"))
            if text is not None and t is not None:
                if text.lstrip().startswith(("<local-command-stdout", "<local-command-caveat")):
                    pass  # output of the command just run: part of that turn
                else:
                    close()
                    cur = new(text, row.get("uuid"), t, row)
                    if cur["kind"] == "command" and (m := COMMAND.search(text)) \
                            and bare_skill(m.group(1)) in known_skills:  # a skill typed as /name
                        cur["_credit"].invoked[bare_skill(m.group(1))] += 1
                    continue
            elif cur is not None:
                content = (row.get("message") or {}).get("content")
                if isinstance(content, list):
                    cur["tool_errors"] += sum(1 for b in content if isinstance(b, dict)
                                              and b.get("type") == "tool_result" and b.get("is_error"))
        if cur is None:
            continue
        if t is not None and row.get("type") in ("assistant", "user"):  # not bookkeeping written later
            cur["_times"].append(t)
        if row.get("type") == "assistant":
            if cur["first_reply_seconds"] is None and t is not None:
                cur["first_reply_seconds"] = round(t - cur["start"], 1)
            for block in cur["_usage"].add(row):
                cur["_credit"].tool(block)
                if change := _file_change(block):
                    cur["files_changed"].append(change)
                if block.get("id") in agents:
                    agent = agents.pop(block["id"])
                    inp = block.get("input") or {}
                    if isinstance(inp.get("prompt"), str) and inp["prompt"].strip():  # the full brief, as Claude wrote it
                        agent["prompt"] = mask(inp["prompt"])
                        agent["brief_chars"] = len(inp["prompt"])
                    if inp.get("subagent_type"):
                        agent["subagent_type"] = inp["subagent_type"]
                    cur["agents"].append(agent)
        result = row.get("toolUseResult")
        if isinstance(result, str) and "denied" in result.lower() or row.get("toolDenialKind"):
            cur["denied"] += 1
    close()
    if agents and turns:  # agents whose launching call was not found: keep them anyway
        turns[-1]["agents"].extend(agents.values())
    return turns


def collect(source: Path | None = None) -> int:
    """Copy new and changed sessions' turns into logs/turns.jsonl. Returns how
    many turns are stored."""
    archive = source is None  # only the real transcripts go to the private archive
    source = source or projects_dir()
    RESEARCH.mkdir(parents=True, exist_ok=True)
    if archive and source.is_dir():
        try:
            from .research import preserve
            preserve(source)
        except OSError:
            pass
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    if state.get("_version") != VERSION:  # backfill: read again whatever is still on disk
        state = {"_version": VERSION}
    stored = {}
    if TURNS.exists():
        for line in TURNS.open():
            try:
                row = json.loads(line)
                stored[row["session"], row["turn"]] = row
            except (ValueError, KeyError):
                continue
    changed = False
    for path in sorted(source.glob("*.jsonl")) if source.is_dir() else []:
        sub = path.parent / path.stem / "subagents"
        stamp = [path.stat().st_mtime, path.stat().st_size] + \
            ([max(p.stat().st_mtime for p in sub.iterdir())] if sub.is_dir() and any(sub.iterdir())
             else [])
        if state.get(path.name) == stamp:
            continue
        for turn in parse_session(path):
            stored[turn["session"], turn["turn"]] = turn
        state[path.name] = stamp
        changed = True
    if changed or not STATE.exists():
        rows = sorted(stored.values(), key=lambda r: r["start"])
        tmp = TURNS.with_suffix(".tmp")
        tmp.write_text("".join(json.dumps(r) + "\n" for r in rows))
        tmp.replace(TURNS)
        STATE.write_text(json.dumps(state))
    return len(stored)


def _last_version(transcript: str | None) -> str | None:
    """The Claude Code version on the transcript's latest rows."""
    try:
        with open(transcript, "rb") as fh:
            fh.seek(max(0, os.path.getsize(transcript) - 65536))
            tail = fh.read().decode(errors="ignore").splitlines()
    except (OSError, TypeError):
        return None
    for line in reversed(tail):
        try:
            if v := json.loads(line).get("version"):
                return v
        except (ValueError, AttributeError):
            continue
    return None


def record_conditions(event: str, hook: dict) -> dict | None:
    """One line in logs/research/conditions.jsonl: at a session's start, and at a turn's end only
    when an instruction file changed since the session's last line. Content goes to the private
    archive; the line holds fingerprints."""
    from . import research
    session = hook.get("session_id")
    found = research.conditions(REPO, projects_dir() / "memory")
    last = None
    if CONDITIONS.exists():
        for line in CONDITIONS.open():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("session") == session:
                last = r
    if event == "stop" and last and last.get("fingerprint") == found["fingerprint"]:
        return None
    row = {"ts": now_iso(), "event": "start" if event == "start" else ("change" if last else "first-seen"),
           "session": session, "source": hook.get("source"), "model": hook.get("model"),
           "claude_code_version": _last_version(hook.get("transcript_path")), **found}
    RESEARCH.mkdir(parents=True, exist_ok=True)
    with CONDITIONS.open("a") as fh:
        fh.write(json.dumps(row, default=str) + "\n")
    return row


# ---- worlds ------------------------------------------------------------------

def world_snapshot(name: str, events: list[dict] | None = None) -> dict:
    """Size on disk, builds and blocks placed for one world."""
    from . import ledger, worlds
    region = Path(worlds.region_dir(name))
    files = list(region.glob("*.mca")) if region.is_dir() else []
    events = events if events is not None else read(EVENTS)
    placed: Counter = Counter()
    for e in events:
        if e.get("kind") == "blocks" and e.get("world") == name:
            placed.update(e.get("cells") or {})
    return {"ts": now_iso(), "world": name, "region_files": len(files),
            "region_bytes": sum(p.stat().st_size for p in files),
            "builds_listed": len(ledger.entries(worlds.ledger_dir(name) / "index.json")),
            "cells_placed": sum(v for k, v in placed.items() if k != "air"),
            "cells_cleared": placed.get("air", 0),
            "top_blocks": dict(Counter({k: v for k, v in placed.items() if k != "air"})
                               .most_common(10))}


def snapshot_worlds() -> list[dict]:
    from . import worlds
    events = read(EVENTS)
    snaps = [world_snapshot(name, events) for name in worlds.worlds()]
    LOGS.mkdir(exist_ok=True)
    with WORLDS.open("a") as fh:
        for s in snaps:
            fh.write(json.dumps(s) + "\n")
    return snaps


# ---- report ------------------------------------------------------------------

def read(path: Path) -> list[dict]:
    rows = []
    if path.exists():
        for line in path.open():
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue
    return rows


def _epoch(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def _dur(seconds) -> str:
    if seconds is None:
        return "?"
    seconds = int(seconds)
    return f"{seconds // 60}m{seconds % 60:02d}s" if seconds >= 60 else f"{seconds}s"


def _tokens(models: dict) -> dict:
    total = Counter()
    for m in models.values():
        total.update(m)
    return total


def _k(n) -> str:
    return f"{n / 1e6:.2f}M" if n >= 1e6 else f"{n / 1e3:.1f}k" if n >= 1e3 else str(n)


def _when(t: float) -> str:
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")


def git_changes(since: float) -> dict:
    stamp = datetime.fromtimestamp(since).isoformat()
    try:
        out = subprocess.run(["git", "log", f"--since={stamp}", "--numstat",
                              "--format=@%h %ad %s", "--date=iso"],
                             capture_output=True, text=True, check=False, cwd="..").stdout
    except OSError:
        return {"commits": [], "added": 0, "removed": 0}
    commits, added, removed = [], 0, 0
    for line in out.splitlines():
        if line.startswith("@"):
            commits.append(line[1:])
        elif line.strip():
            a, r, *_ = line.split("\t")
            added += int(a) if a.isdigit() else 0
            removed += int(r) if r.isdigit() else 0
    return {"commits": commits, "added": added, "removed": removed}


def requests(turns: list[dict], events: list[dict]) -> list[dict]:
    """Prompts with what happened during each: the turn, the turns that
    followed it before the next prompt (agent hand-backs), and bridge events."""
    out = []
    for t in turns:
        if t["kind"] == "prompt":
            out.append({"turns": [t], "start": t["start"], "prompt": t["prompt"]})
        elif out and t["session"] == out[-1]["turns"][0]["session"]:
            out[-1]["turns"].append(t)
    for r in out:
        r["end"] = max(t["end"] for t in r["turns"])
        for t in r["turns"]:
            for a in t["agents"]:
                if a.get("end"):
                    r["end"] = max(r["end"], a["end"])
    ev = sorted(((_epoch(e["ts"]), e) for e in events), key=lambda x: x[0])
    for i, r in enumerate(out):
        nxt = out[i + 1]["start"] if i + 1 < len(out) else float("inf")
        r["events"] = [e for ts, e in ev if r["start"] - 2 <= ts < nxt]
    return out


def summarize(r: dict) -> dict:
    models: dict = defaultdict(Counter)
    agents, tools, files = [], Counter(), []
    for t in r["turns"]:
        for name, m in t.get("models", {}).items():
            models[name].update(m)
        tools.update(t.get("tools", {}))
        files += t["files_changed"]
        for a in t["agents"]:
            agents.append(a)
            for name, m in a.get("models", {}).items():
                models[name].update(m)
            tools.update(a.get("tools", {}))
            files += a.get("files_changed", [])
    ev = r["events"]
    heard = next((e for e in ev if e["kind"] == "heard" and e.get("shown")), None)
    done = next((e for e in reversed(ev) if e["kind"] == "status"
                 and e.get("step") in ("done", "fail")), None)
    blocks = [e for e in ev if e["kind"] == "blocks"]
    cells = Counter()
    for e in blocks:
        cells.update(e.get("cells") or {})
    tok = _tokens(models)
    return {
        "when": _when(r["start"]), "prompt": r["prompt"], "seconds": round(r["end"] - r["start"]),
        "first_reply": r["turns"][0].get("first_reply_seconds"),
        "feedback_seconds": round(_epoch(heard["ts"]) - r["start"], 1) if heard else None,
        "outcome": done and (("Failed: " if done["step"] == "fail" else "") + (done.get("text") or "")),
        "agents": [{"type": a.get("type"), "model": a.get("model"), "seconds": a.get("seconds"),
                    "tokens": dict(_tokens(a.get("models", {})))} for a in agents],
        "models": {k: dict(v) for k, v in models.items()}, "tokens": dict(tok),
        "tools": dict(tools), "files": files,
        "builds": sorted({e.get("label") for e in blocks if e.get("label")}),
        "cells_placed": sum(v for k, v in cells.items() if k != "air"),
        "cells_cleared": cells.get("air", 0),
        "block_errors": sum(e.get("errors", 0) for e in blocks),
        "undos": [e.get("name") for e in ev if e["kind"] == "undo"],
        "world_changes": [f"{e.get('step')} {e.get('name', '')}".strip() for e in ev
                          if e["kind"] == "world"],
        "denied": sum(t.get("denied", 0) for t in r["turns"]),
    }


def achievement(s: dict) -> str:
    """One line in the shape "achieved X, measured by Y, by doing Z"."""
    x = s["outcome"] or (f"built {', '.join(s['builds'])}" if s["builds"] else
                        f"changed {len({f['path'] for f in s['files']})} files" if s["files"]
                        else "answered: " + s["prompt"][:80])
    y = [f"{_dur(s['seconds'])} from request to finish"]
    if s["feedback_seconds"] is not None:
        y.append(f"in-game feedback after {s['feedback_seconds']}s")
    if s["cells_placed"]:
        y.append(f"{s['cells_placed']:,} blocks placed")
    if s["cells_cleared"]:
        y.append(f"{s['cells_cleared']:,} cleared")
    tok = s["tokens"]
    if tok:
        reads = tok.get("cache_read", 0)
        total_in = reads + tok.get("cache_write", 0) + tok.get("input", 0)
        y.append(f"{_k(total_in + tok.get('output', 0))} tokens "
                 f"({round(100 * reads / total_in) if total_in else 0}% read from cache)")
    if s["files"]:
        added = sum(f.get("lines", 0) + f.get("added", 0) for f in s["files"])
        y.append(f"{len({f['path'] for f in s['files']})} files, ~{added} lines written")
    z = [f"{a['type']} ({(a.get('model') or '').removeprefix('claude-')}, {_dur(a['seconds'])})"
         for a in s["agents"]] or ["Claude directly"]
    return (f"Achieved {x.rstrip('.')}, measured by {'; '.join(y)}, by doing "
            f"{', then '.join(z)}. Why it matters: ")


def by_transport(events: list[dict]) -> dict:
    """Cells and seconds of every batch of blocks, split by how it went in:
    mcpq (the live connection), rcon (commands) or region (written to the files, server stopped)."""
    out: dict = {}
    for e in events:
        if e.get("kind") != "blocks":
            continue
        t = out.setdefault(e.get("transport") or "rcon", {"puts": 0, "cells": 0, "seconds": 0.0, "commands": 0,
                                                           "errors": 0})
        t["puts"] += 1
        t["cells"] += e.get("cell_count") or sum((e.get("cells") or {}).values())
        t["seconds"] += e.get("seconds") or 0
        t["commands"] += e.get("commands") or 0
        t["errors"] += e.get("errors") or 0
    for t in out.values():
        t["seconds"] = round(t["seconds"], 1)
        t["cells_per_second"] = round(t["cells"] / t["seconds"]) if t["seconds"] else None
        t["seconds_per_put"] = round(t["seconds"] / t["puts"], 2) if t["puts"] else None
    return out


PAUSE = 600  # seconds between activity that still count as working time


def working_seconds(turns: list[dict], pause: float = PAUSE) -> tuple[float, float]:
    """(working, busy): time with a prompt or an agent running, counting pauses
    of up to `pause` seconds as working; and the time Claude itself was busy."""
    iv = []
    for t in turns:
        iv.append((t["start"], t["end"]))
        iv += [(a["start"], a["end"]) for a in t["agents"] if a.get("start") and a.get("end")]
    if not iv:
        return 0.0, 0.0
    iv.sort()

    def union(gap):
        total, (cs, ce) = 0.0, iv[0]
        for s, e in iv[1:]:
            if s <= ce + gap:
                ce = max(ce, e)
            else:
                total, cs, ce = total + ce - cs, s, e
        return total + ce - cs
    return union(pause), union(0)


def report(since: float, until: float | None = None) -> tuple[str, dict]:
    until = until or time.time()
    turns = [t for t in read(TURNS) if since <= t["start"] <= until]
    events = [e for e in read(EVENTS) if since <= _epoch(e["ts"]) <= until]
    reqs = [summarize(r) for r in requests(turns, events)]
    snaps = snapshot_worlds()
    git = git_changes(since)
    tok = Counter()
    for s in reqs:
        tok.update(s["tokens"])
    by_model: dict = defaultdict(Counter)
    for s in reqs:
        for k, v in s["models"].items():
            by_model[k].update(v)
    agent_runs = [a for s in reqs for a in s["agents"]]
    by_agent = defaultdict(list)
    for a in agent_runs:
        by_agent[a["type"]].append(a)
    med = lambda xs: statistics.median(xs) if xs else None
    total_in = tok["input"] + tok["cache_write"] + tok["cache_read"]
    working, busy = working_seconds(turns)
    data = {"since": _when(since), "until": _when(until), "requests": reqs,
            "worlds": snaps, "git": git, "transport": by_transport(events),
            "totals": {"requests": len(reqs),
                       "active_seconds": sum(s["seconds"] for s in reqs),
                       "working_hours": round(working / 3600, 1),
                       "claude_busy_hours": round(busy / 3600, 1),
                       "median_request_seconds": med([s["seconds"] for s in reqs]),
                       "median_feedback_seconds": med([s["feedback_seconds"] for s in reqs
                                                       if s["feedback_seconds"] is not None]),
                       "tokens": dict(tok),
                       "cache_read_share": round(tok["cache_read"] / total_in, 3) if total_in else 0,
                       "agents": {k: {"runs": len(v), "median_seconds": med([a["seconds"] for a in v
                                                                             if a["seconds"]])}
                                  for k, v in by_agent.items()},
                       "cells_placed": sum(s["cells_placed"] for s in reqs),
                       "cells_cleared": sum(s["cells_cleared"] for s in reqs),
                       "builds": sum(len(s["builds"]) for s in reqs),
                       "undos": sum(len(s["undos"]) for s in reqs),
                       "denied": sum(s["denied"] for s in reqs)}}
    T = data["totals"]
    lines = [f"# Craft with Claude report, {data['since']} to {data['until']}", "",
             "Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · "
             "MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.", "",
             "## Totals", "",
             (f"- {T['working_hours']} working hours (time with a prompt or an agent running, pauses "
              f"of up to {PAUSE // 60} minutes counted); Claude busy for {T['claude_busy_hours']} of them"),
             f"- Requests: {T['requests']}, median {_dur(T['median_request_seconds'])} per request",
             f"- In-game feedback: median {T['median_feedback_seconds'] if T['median_feedback_seconds'] is not None else 'n/a '}s after a prompt (logged from 2026-12-02)",
             (f"- Tokens: {_k(total_in)} in ({round(100 * T['cache_read_share'])}% read from cache), "
             f"{_k(tok['output'])} out ({_k(tok['thinking'])} of it thinking)")]
    for model, m in sorted(by_model.items()):
        lines.append(f"  - {model}: {m['calls']} calls, {_k(m['input'] + m['cache_write'] + m['cache_read'])} "
                     f"in, {_k(m['output'])} out")
    lines.append(f"- Agents: {len(agent_runs)} runs" + "".join(
        f"; {k} x{v['runs']} (median {_dur(v['median_seconds'])})"
        for k, v in sorted(T["agents"].items(), key=lambda kv: -kv[1]["runs"])))
    lines.append(f"- Builds: {T['builds']}, {T['cells_placed']:,} blocks placed, "
                 f"{T['cells_cleared']:,} cleared, {T['undos']} undone")
    lines.append(f"- Code: {len(git['commits'])} commits, +{git['added']} / -{git['removed']} lines")
    lines.append(f"- Permission denials: {T['denied']}")
    if data["transport"]:
        lines += ["", "## Blocks by transport", "",
                  "Cells are grid cells (air included); seconds are time spent putting them in.", "",
                  "| Transport | Puts | Cells | Seconds | Cells/s | Seconds a put | Commands | Errors |",
                  "|---|---|---|---|---|---|---|---|"]
        for name, t in sorted(data["transport"].items(), key=lambda kv: -kv[1]["cells"]):
            rate = f"{t['cells_per_second']:,}" if t["cells_per_second"] is not None else "n/a"
            lines.append(f"| {name} | {t['puts']:,} | {t['cells']:,} | {t['seconds']:,} | {rate} | "
                         f"{t['seconds_per_put']} | {t['commands']:,} | {t['errors']:,} |")
    lines += ["", "## Worlds", ""]
    for s in snaps:
        lines.append(f"- {s['world']}: {s['region_files']} region files "
                     f"({s['region_bytes'] / 1e6:.1f} MB), {s['builds_listed']} builds listed, "
                     f"{s['cells_placed']:,} blocks placed by Claude"
                     + (", mostly " + ", ".join(list(s["top_blocks"])[:5]) if s["top_blocks"] else ""))
    lines += ["", "## Requests (achieved X, measured by Y, by doing Z)", ""]
    for s in reqs:
        lines.append(f"- **{s['when']}** \"{s['prompt'][:120]}\"  ")
        lines.append(f"  {achievement(s)}")
    if git["commits"]:
        lines += ["", "## Commits", ""] + [f"- {c}" for c in git["commits"]]
    return "\n".join(lines) + "\n", data
