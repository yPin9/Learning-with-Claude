#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch25/inventory.py
uv run --quiet --locked python ch25/commitments.py
uv run --quiet --locked python ch25/options.py
