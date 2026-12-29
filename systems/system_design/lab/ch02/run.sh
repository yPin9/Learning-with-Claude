#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch02.baseline
uv run --quiet python -m ch02.incident
uv run --quiet python ch02/one_parcel.py
