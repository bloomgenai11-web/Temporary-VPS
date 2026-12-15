#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
sudo apt-get update -qq
sudo apt-get install -y --no-install-recommends python3 ca-certificates >/dev/null || true
if [[ ! -f .env && -f .env.example ]]; then cp .env.example .env; fi
npm install --no-audit --no-fund
