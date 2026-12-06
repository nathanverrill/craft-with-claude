#!/usr/bin/env bash
# Optional, and never started for you: serve the library's embedding model on this computer, for
# EMBED_BASE_URL=http://host.docker.internal:8080/v1 in app/library/library.env. Skip it if the
# library points at a hosted provider (OpenRouter, say).
#
#   nemotron-3-embed-1b  NVIDIA Nemotron 3 Embed 1B, full precision, 2048 dims (EMBED_DIMS)
#
# The file is downloaded once, into ~/models/craft (LOCAL_MODELS_DIR to change it), and checked
# against a pinned SHA-256. Needs llama.cpp (brew install llama.cpp). It listens on 127.0.0.1 only.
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

exec llama-server --host 127.0.0.1 --port "$PORT" --no-webui --embedding --pooling mean \
  --model "$DIR/Nemotron-3-Embed-1B-BF16.gguf" --alias nemotron-3-embed-1b \
  --ctx-size 4096 --batch-size 4096 --ubatch-size 4096 --n-gpu-layers 99
