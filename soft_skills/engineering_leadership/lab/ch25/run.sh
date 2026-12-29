#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONDONTWRITEBYTECODE=1
for f in table define split detect; do uv run --quiet python "ch25/$f.py"; done
