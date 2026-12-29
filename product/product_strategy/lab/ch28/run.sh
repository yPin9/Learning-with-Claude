#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch28/retro.py
uv run --quiet --locked python ch28/tiers.py
uv run --quiet --locked python ch28/trial.py
if uv run --quiet --locked python ch28/readiness.py ch28/plans/draft.csv --launch 2027-02-23; then echo "第一版不該通過"; exit 1; fi
uv run --quiet --locked python ch28/readiness.py ch28/plans/final.csv --launch 2027-02-23
uv run --quiet --locked python ch28/readiness.py ch28/plans/hollow.csv --launch 2027-02-23
uv run --quiet --locked python ch28/teeth.py
