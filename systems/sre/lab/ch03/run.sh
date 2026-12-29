#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch03.nines
uv run --quiet python -m ch03.worth_it
