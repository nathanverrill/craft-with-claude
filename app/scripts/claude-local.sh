#!/usr/bin/env bash
# Start Claude Code on a local model (Ollama, llama.cpp's llama-server or LM Studio), for this project only.
#
#   app/scripts/claude-local.sh                  # interactive, on gpt-oss:20b in Ollama
#   LOCAL_SERVER=llamacpp LOCAL_MODEL=gpt-oss-20b app/scripts/claude-local.sh   # on llama-server
#   LOCAL_SERVER=lmstudio LOCAL_MODEL=openai/gpt-oss-20b app/scripts/claude-local.sh  # on LM Studio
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

SERVER="${LOCAL_SERVER:-ollama}"   # ollama, llamacpp (llama-server) or lmstudio (lms server)
BASE="${LOCAL_MODEL:-gpt-oss:20b}"

if [ "$SERVER" != ollama ]; then
  # llama-server and LM Studio serve Anthropic's /v1/messages themselves; the model is
  # whatever the server has loaded (its alias), with the window it was started with.
  case "$SERVER" in
    llamacpp) HOST="${LOCAL_URL:-http://127.0.0.1:8080}" ;;
    lmstudio) HOST="${LOCAL_URL:-http://127.0.0.1:1234}" ;;
    *) echo "LOCAL_SERVER must be ollama, llamacpp or lmstudio." >&2; exit 1 ;;
  esac
  curl -s -m 3 "$HOST/v1/models" >/dev/null || { echo "Nothing answers at $HOST: start the $SERVER server first." >&2; exit 1; }
  NAME="$BASE"
  CTX="${LOCAL_CTX:-32768}"
else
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
fi

export ANTHROPIC_BASE_URL="$HOST"
export ANTHROPIC_AUTH_TOKEN=local
export ANTHROPIC_API_KEY=""
export ANTHROPIC_MODEL="$NAME"
export ANTHROPIC_DEFAULT_OPUS_MODEL="$NAME"
export ANTHROPIC_DEFAULT_SONNET_MODEL="$NAME"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="${LOCAL_SMALL_MODEL:-$NAME}"  # Claude Code's small background calls
export ANTHROPIC_DEFAULT_FABLE_MODEL="$NAME"
# Subagents use the model their own file names (model: haiku -> the small model), else this one.
export CLAUDE_CODE_MAX_CONTEXT_TOKENS="$CTX"
export CLAUDE_CODE_MAX_OUTPUT_TOKENS="${LOCAL_MAX_OUTPUT:-8192}"
export MAX_THINKING_TOKENS=0
export CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1
export CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1
export CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=1
# A short instructions file instead of CLAUDE.md, which is too long for a small model to read quickly.
export CLAUDE_CODE_DISABLE_CLAUDE_MDS=1
# A request the fast path has done (a slash command, a known phrase, a saved build by name) is
# stopped by the prompt hook, so the model never spends time on it.
export CRAFT_FAST_BLOCK=1
# How much of a designer's skills `bridge brief` packs in: what the window leaves after Claude
# Code's own prompt (about 15k tokens) and room for the grid the model writes, from 600 to 2500.
BRIEF=$(( CTX - 26000 )); (( BRIEF > 2500 )) && BRIEF=2500; (( BRIEF < 600 )) && BRIEF=600
export CRAFT_BRIEF_TOKENS="$BRIEF"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

# Builds are written to app/builds/ without asking (a one-shot run cannot ask).
# Only the tools a game request needs, so the prompt fits a small window (LOCAL_TOOLS=default for all).
exec claude --model "$NAME" --append-system-prompt-file "$ROOT/app/LOCAL.md" \
  --exclude-dynamic-system-prompt-sections \
  --allowedTools "Write(./app/builds/**)" "Edit(./app/builds/**)" "Bash(mkdir -p app/builds/*)" --tools "${LOCAL_TOOLS:-Bash,Read,Edit,Write}" --disallowedTools "mcp__*" "$@"
