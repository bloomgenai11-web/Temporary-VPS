#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ -f server.pid ]] && kill -0 "$(cat server.pid)" 2>/dev/null; then
  echo "[start] already running"
  exit 0
fi
nohup node server.js >> server.log 2>&1 &
echo $! > server.pid
echo "[start] pid $(cat server.pid)"
echo "[start] the address is the LINK OPEN line in server.log"
