#!/usr/bin/env bash
# Start Claude Code on a model served on this computer, for this project.
#
#   app/scripts/local-models.sh &         # first: serve the models (llama.cpp)
#   app/scripts/claude-local.sh           # then: Claude Code on OpenAI gpt-oss 20B
#   app/scripts/claude-local.sh -p "Give me a diamond sword."    # claude arguments pass through
#
# Other servers: LOCAL_SERVER=lmstudio (port 1234) or LOCAL_SERVER=ollama (port 11434),
# with LOCAL_MODEL set to the model's name there. LOCAL_SMALL_MODEL is used for haiku calls.
#
# Only this process changes: a normal `claude` still uses Claude. Instead of CLAUDE.md it
# reads app/LOCAL.md, which must stay in step with it. Anthropic does not support Claude Code
# on non-Claude models.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SERVER="${LOCAL_SERVER:-llamacpp}"
NAME="${LOCAL_MODEL:-gpt-oss-20b}"
CTX="${LOCAL_CTX:-32768}"
case "$SERVER" in
  llamacpp) HOST="${LOCAL_URL:-http://127.0.0.1:8080}" ;;
  lmstudio) HOST="${LOCAL_URL:-http://127.0.0.1:1234}" ;;
  ollama) HOST="${LOCAL_URL:-http://127.0.0.1:11434}" ;;
  *) echo "LOCAL_SERVER must be llamacpp, lmstudio or ollama." >&2; exit 1 ;;
esac
curl -s -m 3 "$HOST/v1/models" >/dev/null || { echo "Nothing answers at $HOST: start $SERVER first." >&2; exit 1; }

# The model, for every alias; haiku can be a smaller one.
export ANTHROPIC_BASE_URL="$HOST" ANTHROPIC_AUTH_TOKEN=local ANTHROPIC_API_KEY=""
export ANTHROPIC_MODEL="$NAME" ANTHROPIC_DEFAULT_OPUS_MODEL="$NAME" ANTHROPIC_DEFAULT_SONNET_MODEL="$NAME"
export ANTHROPIC_DEFAULT_FABLE_MODEL="$NAME" ANTHROPIC_DEFAULT_HAIKU_MODEL="${LOCAL_SMALL_MODEL:-$NAME}"

# Fit a small window: the real window size, no thinking or beta fields, the short system
# prompt, app/LOCAL.md instead of CLAUDE.md, and no traffic to Anthropic.
export CLAUDE_CODE_MAX_CONTEXT_TOKENS="$CTX" CLAUDE_CODE_MAX_OUTPUT_TOKENS=8192 MAX_THINKING_TOKENS=0
export CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS=1 CLAUDE_CODE_SIMPLE_SYSTEM_PROMPT=1
export CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1

# The prompt hook stops requests the fast path has done, so the model doesn't see them.
export CRAFT_FAST_BLOCK=1
# How many tokens `bridge brief` packs: what the window leaves, between 600 and 2500.
BRIEF=$(( CTX - 26000 )); (( BRIEF > 2500 )) && BRIEF=2500; (( BRIEF < 600 )) && BRIEF=600
export CRAFT_BRIEF_TOKENS="$BRIEF"

# MCP: only the library, when it is running.
LIBRARY="http://127.0.0.1:${LIBRARY_PORT:-8765}/mcp"
if curl -s -m 1 -o /dev/null "$LIBRARY"; then
  MCP=(--strict-mcp-config --mcp-config "{\"mcpServers\":{\"craft-library\":{\"type\":\"http\",\"url\":\"$LIBRARY\"}}}")
else
  MCP=(--disallowedTools "mcp__*")
fi

# Only the tools a game request needs. Builds may be written to app/builds/ without asking,
# since a one-shot run (-p) can't answer a permission prompt.
exec claude --model "$NAME" --append-system-prompt-file "$ROOT/app/LOCAL.md" \
  --exclude-dynamic-system-prompt-sections \
  --allowedTools "Write(./app/builds/**)" "Edit(./app/builds/**)" "Bash(mkdir -p app/builds/*)" \
  --tools "${LOCAL_TOOLS:-Bash,Read,Edit,Write}" "${MCP[@]}" "$@"
