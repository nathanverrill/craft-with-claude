"""Which agent harness is driving the bridge: Claude Code, OpenCode, Codex...

The harness is discovered from the environment it passes to every command it
runs, then from the process tree (the harness is an ancestor of the shell that
ran the bridge), so nothing has to be configured. `CRAFT_HARNESS` overrides
both when someone wants a particular name on the bars.
"""

import os
import subprocess

OVERRIDE = "CRAFT_HARNESS"

# (environment markers, display name), strongest and most specific first.
_ENV = [
    (("OPENCODE", "OPENCODE_PID"), "OpenCode"),
    (("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_SSE_PORT",
      "CLAUDE_PROJECT_DIR"), "Claude Code"),
    (("CODEX_HOME", "CODEX_SANDBOX", "CODEX"), "Codex"),
    (("CURSOR_TRACE_ID", "CURSOR_AGENT"), "Cursor"),
    (("AIDER",), "Aider"),
    (("GEMINI_CLI",), "Gemini CLI"),
    (("COPILOT_AGENT", "COPILOT"), "Copilot"),
    (("WINDSURF",), "Windsurf"),
]

# process names, for when the environment carries no marker.
_PROC = [
    ("opencode", "OpenCode"),
    ("claude", "Claude Code"),
    ("codex", "Codex"),
    ("cursor", "Cursor"),
    ("aider", "Aider"),
    ("gemini", "Gemini CLI"),
    ("copilot", "Copilot"),
    ("windsurf", "Windsurf"),
]


def _from_env(environ=None) -> str | None:
    env = os.environ if environ is None else environ
    for keys, name in _ENV:
        if any(env.get(k) for k in keys):
            return name
    return None


def _parent(pid: int):
    try:
        out = subprocess.check_output(["ps", "-o", "ppid=,comm=", "-p", str(pid)],
                                      text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.SubprocessError):
        return None, None
    if not out:
        return None, None
    parts = out.split(None, 1)
    ppid = int(parts[0]) if parts and parts[0].isdigit() else 0
    comm = parts[1] if len(parts) > 1 else ""
    return ppid, comm


def _from_process_tree(limit: int = 8) -> str | None:
    pid = os.getppid()
    for _ in range(limit):
        ppid, comm = _parent(pid)
        if not comm:
            return None
        base = os.path.basename(comm).lower()
        for needle, name in _PROC:
            if needle in base:
                return name
        if ppid <= 1 or ppid == pid:
            return None
        pid = ppid
    return None


def name(environ=None) -> str:
    """The harness's display name, e.g. "OpenCode" or "Claude Code"."""
    override = (os.environ if environ is None else environ).get(OVERRIDE, "").strip()
    if override:
        return override
    return _from_env(environ) or _from_process_tree() or "Claude"
