#!/usr/bin/env bash
# Serve the local models on this computer behind one address, http://127.0.0.1:8080 (llama.cpp's
# llama-server in router mode, OpenAI- and Anthropic-compatible):
#
#   gpt-oss-20b          OpenAI gpt-oss 20B, for Claude Code (app/scripts/claude-local.sh)
#   nemotron-3-embed-1b  NVIDIA Nemotron 3 Embed 1B, full precision: the library's preferred embeddings
#   e5-base-v2           Microsoft E5 base v2, full precision: the library's second embeddings
#
# Together they need about 15 GB once loaded. Files are downloaded once, into ~/models/craft
# (LOCAL_MODELS_DIR to change it); gpt-oss comes through llama.cpp's own Hugging Face cache.
# Needs llama.cpp (brew install llama.cpp). Local only: it listens on 127.0.0.1.
#
#   app/scripts/local-models.sh          # start it (stays in the foreground; Ctrl-C stops it)
set -euo pipefail

DIR="${LOCAL_MODELS_DIR:-$HOME/models/craft}"
PORT="${LOCAL_MODELS_PORT:-8080}"
mkdir -p "$DIR"
command -v llama-server >/dev/null || { echo "llama.cpp is not installed: brew install llama.cpp" >&2; exit 1; }

get() {  # file name, URL, sha256: download once, full precision so the vectors match the cloud's
  [ -f "$DIR/$1" ] && return
  echo "Downloading $1..." >&2
  curl -fL --progress-bar -o "$DIR/$1.part" "$2" || exit 1
  if ! echo "$3  $DIR/$1.part" | shasum -a 256 -c --status; then
    rm -f "$DIR/$1.part"
    echo "$1 does not match its checksum: not used." >&2
    exit 1
  fi
  mv "$DIR/$1.part" "$DIR/$1"
}
get Nemotron-3-Embed-1B-BF16.gguf https://huggingface.co/michaelkrauty/Nemotron-3-Embed-1B-GGUF/resolve/main/Nemotron-3-Embed-1B-BF16.gguf \
  f1a708974d187ddf8b32461c349a2a3145074c731fea701cb57ef4d1a8c67486
get e5-base-v2-f16.gguf https://huggingface.co/mradermacher/e5-base-v2-GGUF/resolve/main/e5-base-v2.f16.gguf \
  c4ade5881dd65bcf5330a472b61339bb0d549905cc62a430d5ebec7042047167

PRESET="$DIR/local-models.ini"
cat >"$PRESET" <<EOF
[gpt-oss-20b]
hf-repo = ggml-org/gpt-oss-20b-GGUF
ctx-size = 32768
parallel = 2
kv-unified = true
jinja = true
flash-attn = on
n-gpu-layers = 99

[nemotron-3-embed-1b]
model = $DIR/Nemotron-3-Embed-1B-BF16.gguf
embedding = true
pooling = mean
ctx-size = 4096
batch-size = 4096
ubatch-size = 4096
n-gpu-layers = 99

[e5-base-v2]
model = $DIR/e5-base-v2-f16.gguf
embedding = true
pooling = mean
ctx-size = 512
batch-size = 512
ubatch-size = 512
n-gpu-layers = 99
EOF

echo "Serving gpt-oss-20b, nemotron-3-embed-1b and e5-base-v2 on http://127.0.0.1:$PORT" >&2
exec llama-server --models-preset "$PRESET" --models-max 3 --host 127.0.0.1 --port "$PORT" --no-webui
