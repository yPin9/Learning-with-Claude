#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch26/immortal.py
uv run --quiet --locked python ch26/worth.py
uv run --quiet --locked python ch26/share.py
