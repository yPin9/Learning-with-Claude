#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }
py -m ch31.matrix
py -m ch31.double_count
py ch31/halfday.py
py ch31/stages.py
py ch31/people.py
