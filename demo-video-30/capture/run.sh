#!/usr/bin/env bash
# Capture fresh browser sessions for each narrative sequence.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p out
export DISPLAY=:${DISPLAY_ID:-177}
export PORT=${PORT:-8866}
export NODE_PATH="${NODE_PATH:-$HOME/.local/lib/node_modules/@playwright/cli/node_modules}"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
Xvfb "$DISPLAY" -screen 0 2450x1650x24 -nolisten tcp -nocursor >"out/xvfb-$PORT.log" 2>&1 &
x=$!
(cd ../..; exec .venv/bin/streamlit run streamlit_app.py --server.headless=true --server.port="$PORT" --server.address=127.0.0.1 >"demo-video/capture/out/server-$PORT.log" 2>&1) &
s=$!
trap 'kill "$x" "$s" 2>/dev/null || :' EXIT
sleep 1
# Never record an unrelated display or app if the chosen slot is in use.
kill -0 "$x" "$s"
if (( $# )); then
  node "${ENTRY:-capture.cjs}" "$@"
else
  node capture.cjs 1 4
  node capture.cjs 5 7
  node capture.cjs 8 9
  node capture.cjs 10 10
  node capture.cjs 11 11
  node ending.cjs 12 13
  node ending.cjs 14 15
  node ending.cjs 16 16
fi
