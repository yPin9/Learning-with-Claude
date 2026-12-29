#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch21/nrr.py
uv run --quiet --locked python ch21/two_companies.py
