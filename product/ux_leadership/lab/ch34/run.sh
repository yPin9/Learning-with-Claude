#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
uv run --quiet python ch34/gen_survey.py "$T/survey.csv"
cmp "$T/survey.csv" ch34/survey.csv && echo "survey.csv 重新產生，逐位元組相同"
uv run --quiet python ch34/analyze.py
uv run --quiet python ch34/observe.py
