#!/usr/bin/env bash
# Skill Hub launcher (macOS / Linux) — portable, no hardcoded paths.
set -e

# cd to the directory of this script
cd "$(dirname "$0")"

# Port: default 3000, override with PORT env var
export PORT="${PORT:-3000}"
# Python: default to python3 on PATH, override with PYTHON env var
export PYTHON="${PYTHON:-python3}"

echo "========================================"
echo " Skill Hub Server"
echo " Dir:  $(pwd)"
echo " Port: $PORT  URL: http://localhost:$PORT"
echo " Stop: Ctrl+C"
echo "========================================"
echo

if ! command -v node >/dev/null 2>&1; then
  echo "[ERROR] node not found. Please install Node.js 18+ and add it to PATH."
  echo "Download: https://nodejs.org/"
  exit 1
fi

exec node server.mjs
