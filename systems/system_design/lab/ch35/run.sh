#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
py() { uv run --quiet python "$@"; }

py -m ch35.fit --today 2027-02-19
py ch35/demo.py
py ch35/noise.py
py ch35/teeth.py
