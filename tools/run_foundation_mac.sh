#!/bin/bash
# Native Foundation developer launcher. Existing BlenderMind life mode is untouched.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export BM_FOUNDATION_ROOT="$ROOT"
export BM_FOUNDATION_BLENDER="${BM_FOUNDATION_BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
export BM_FOUNDATION_WORLD="${BM_FOUNDATION_WORLD:-$ROOT/world}"
export BM_FOUNDATION_SERVER="${BM_FOUNDATION_SERVER:-http://127.0.0.1:8080}"
MODE=external
FIXTURE=0
for arg in "$@"; do
  case "$arg" in
    --fixture) FIXTURE=1 ;;
    --mock) MODE=mock ;;
    --llama) MODE=llama ;;
    *) echo "Usage: $0 [--fixture] [--mock | --llama]" >&2; exit 2 ;;
  esac
done
[[ "$(uname -s)" == Darwin ]] || { echo "Native SwiftUI launcher requires macOS." >&2; exit 2; }
[[ -x "$BM_FOUNDATION_BLENDER" ]] || { echo "Set BM_FOUNDATION_BLENDER to Blender's executable." >&2; exit 2; }
command -v swift >/dev/null || { echo "Install Xcode or Swift command line tools." >&2; exit 2; }
if [[ "$FIXTURE" == 1 ]]; then
  BASE="$(mktemp -d "${TMPDIR:-/tmp}/bm-foundation.XXXXXX")"
  export BM_FOUNDATION_WORLD="$BASE/world"
  "$BM_FOUNDATION_BLENDER" -b --python-exit-code 1 -P "$ROOT/world/build_foundation_fixture.py" -- "$BM_FOUNDATION_WORLD"
  echo "Generated test world: $BM_FOUNDATION_WORLD"
fi
[[ -f "$BM_FOUNDATION_WORLD/world.blend" && -f "$BM_FOUNDATION_WORLD/city.json" ]] || {
  echo "Set BM_FOUNDATION_WORLD to a valid map folder, or add --fixture." >&2; exit 2; }

SERVER_PID=""
cleanup() {
  if [[ -n "$SERVER_PID" ]]; then
    kill "$SERVER_PID" 2>/dev/null || true
    for ((j=0;j<20;j++)); do
      kill -0 "$SERVER_PID" 2>/dev/null || break
      sleep .1
    done
    kill -KILL "$SERVER_PID" 2>/dev/null || true
    wait "$SERVER_PID" 2>/dev/null || true
  fi
}
trap cleanup EXIT
trap 'exit 130' INT TERM

if [[ "$MODE" != external ]]; then
  PORT="$(python3 - <<'PY'
import socket
with socket.socket() as s:
    s.bind(("127.0.0.1",0))
    print(s.getsockname()[1])
PY
)"
  export BM_FOUNDATION_SERVER="http://127.0.0.1:$PORT"
  if [[ "$MODE" == mock ]]; then
    export BM_FOUNDATION_TEST_MODEL=1
    echo "TEST ONLY — scripted HTTP responses, no actual LLM."
    python3 "$ROOT/tools/foundation_mock_model.py" --port "$PORT" &
  else
    : "${BM_FOUNDATION_MODEL:?Set BM_FOUNDATION_MODEL to a visual GGUF model}"
    : "${BM_FOUNDATION_MMPROJ:?Set BM_FOUNDATION_MMPROJ to its matching mmproj GGUF}"
    [[ -f "$BM_FOUNDATION_MODEL" && -f "$BM_FOUNDATION_MMPROJ" ]] || { echo "Missing model files" >&2; exit 2; }
    LLAMA="${BM_FOUNDATION_LLAMA:-/opt/homebrew/bin/llama-server}"
    [[ -x "$LLAMA" ]] || { echo "Set BM_FOUNDATION_LLAMA to llama-server" >&2; exit 2; }
    "$LLAMA" -m "$BM_FOUNDATION_MODEL" --mmproj "$BM_FOUNDATION_MMPROJ" \
      --host 127.0.0.1 --port "$PORT" -ngl 99 -c 8192 &
  fi
  SERVER_PID=$!
  for ((i=0;i<120;i++)); do
    kill -0 "$SERVER_PID" 2>/dev/null || { echo "Model server exited." >&2; exit 1; }
    if curl --noproxy '*' -fsS --max-time 1 "$BM_FOUNDATION_SERVER/health" >/dev/null 2>&1; then break; fi
    if [[ "$i" == 119 ]]; then echo "Model server not ready." >&2; exit 1; fi
    sleep 1
  done
fi

swift run --package-path "$ROOT/app/Foundation" BlenderMindFoundation
