#!/bin/bash
# Einzelne Episode starten: tools/run_episode.sh <task-id> <run-dir> [server-url] [model-label] [extra args...]
# Beispiel: tools/run_episode.sh ball_auf_tisch runs/test1 http://127.0.0.1:8099 8b --godview
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TASK="${1:?task-id fehlt}"
RUN_DIR="${2:?run-dir fehlt}"
SERVER="${3:-http://127.0.0.1:8099}"
LABEL="${4:-8b}"
shift 4 2>/dev/null || true
BLENDER="${BM_BLENDER:-$(command -v blender || echo /Applications/Blender.app/Contents/MacOS/Blender)}"
rm -rf "$ROOT/$RUN_DIR"
exec "$BLENDER" -b --python-exit-code 1 "$ROOT/world/world.blend" -P "$ROOT/agent/loop.py" -- \
  --task-id "$TASK" --server "$SERVER" --model-label "$LABEL" --run-dir "$ROOT/$RUN_DIR" "$@"
