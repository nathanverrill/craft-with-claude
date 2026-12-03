#!/usr/bin/env bash
# Start Claude Code on a local model served by Ollama, for this project only.
#
#   app/scripts/claude-local.sh                  # interactive, on qwen3:8b
#   LOCAL_MODEL=gemma3:12b app/scripts/claude-local.sh
#   app/scripts/claude-local.sh -p "say hi"      # any claude arguments pass through
#
# Nothing global changes: the settings live in this process's environment, so a normal
# `claude` in another window still uses Anthropic. The hooks (fast path, beacon, status,
# logs) work as usual because they don't use a model.
#
# What it does:
# - makes a copy of the model named craft-<model> with its full context window switched on
#   (Ollama otherwise serves a few thousand tokens, too few for Claude Code's prompt);
# - points Claude Code at Ollama's Anthropic-compatible endpoint, with every model alias
#   (opus, sonnet, haiku, fable) and every subagent on that model;
# - tells Claude Code the real window, turns off thinking and beta fields a local server
#   may refuse, stops update checks and telemetry, uses the short system prompt and drops
#   MCP tools and every tool but Bash, Read, Edit and Write, to leave room in a small window.
#
# Instead of CLAUDE.md it reads app/LOCAL.md, a short version: keep the two in step.
#
# Not supported by Anthropic: see docs/changes/2026-12-03-local-models.md.
set -euo pipefail

BASE="${LOCAL_MODEL:-qwen3:8b}"
HOST="${OLLAMA_HOST_URL:-http://localhost:11434}"
NAME="craft-$(printf '%s' "$BASE" | tr ':./' '---')"

if ! curl -s -m 2 "$HOST/api/version" >/dev/null; then
  echo "Starting Ollama..." >&2
  open -a Ollama 2>/dev/null || (ollama serve >/dev/null 2>&1 &)
  for _ in $(seq 30); do curl -s -m 1 "$HOST/api/version" >/dev/null && break; sleep 1; done
  curl -s -m 2 "$HOST/api/version" >/dev/null || { echo "Ollama is not answering at $HOST." >&2; exit 1; }
fi

if ! INFO="$(ollama show "$BASE" 2>/dev/null)"; then
  echo "The model $BASE is not installed. Get it with: ollama pull $BASE" >&2
  exit 1
fi
if ! grep -qw tools <<<"$INFO"; then
  echo "$BASE cannot call tools, which Claude Code needs. Pick one whose 'ollama show' lists tools." >&2
  exit 1
fi

CTX="${LOCAL_CTX:-$(awk '/context length/ {print $3; exit}' <<<"$INFO")}"
CTX="${CTX:-32768}"

if ! grep -q "num_ctx *$CTX" <<<"$(ollama show "$NAME" 2>/dev/null || true)"; then
  echo "Making $NAME ($BASE with a $CTX-token window)..." >&2
  tmp="$(mktemp)"
  printf 'FROM %s\nPARAMETER num_ctx %s\n' "$BASE" "$CTX" >"$tmp"
  ollama create "$NAME" -f "$tmp" >/dev/null
  rm -f "$tmp"
fi

export ANTHROPIC_BASE_URL="$HOST"
export ANTHROPIC_AUTH_TOKEN=ollama
export ANTHROPIC_API_KEY=""
export ANTHROPIC_MODEL="$NAME"
export ANTHROPIC_DEFAULT_OPUS_MODEL="$NAME"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$NAME"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="$NAME"
export ANTHROPIC_DEFAULT_FABLE_MODEL="$NAME"
export CLAUDE_CODE_SUBAGENT_MODEL="$NAME"
export CLAUDE_CODE_MAX_CONTEXT_TOKENS="$CTX"
export CLAUDE_CODE_MAX_OUTPUT_TOKENS="${LOCAL_MAX_OUTPUT:-8192}"
export MAX_THINKING_TOKENS=0
export CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
export CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=1
# A short instructions file instead of CLAUDE.md, which is too long for a small model to read quickly.
export CLAUDE_CODE_DISABLE_CLAUDE_MDS=1
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# Only the tools a game request needs, so the prompt fits a small window (LOCAL_TOOLS=default for all).
exec claude --model "$NAME" --append-system-prompt-file "$ROOT/app/LOCAL.md" \
  --exclude-dynamic-system-prompt-sections --tools "${LOCAL_TOOLS:-Bash,Read,Edit,Write}" --disallowedTools "mcp__*" "$@"
