#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch15/unit.py
uv run --quiet --locked python ch15/cac_versions.py
uv run --quiet --locked python ch15/jcurve.py
uv run --quiet --locked python ch15/bridge.py
