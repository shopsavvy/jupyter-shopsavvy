#!/bin/bash
# Runs the test suite in an isolated virtualenv against the published shopsavvy-sdk.
set -euo pipefail
cd "$(dirname "$0")"
VENV="${VENV:-.venv}"
if command -v uv >/dev/null 2>&1; then
  uv venv -q "$VENV"
  uv pip install -q -p "$VENV/bin/python" -e ".[test]"
else
  python3 -m venv "$VENV"
  "$VENV/bin/pip" install -q -e ".[test]"
fi
"$VENV/bin/python" -m pytest "$@"
