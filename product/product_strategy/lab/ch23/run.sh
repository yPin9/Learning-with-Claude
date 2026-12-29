#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch23/where_now.py
uv run --quiet --locked python ch23/allocate.py
uv run --quiet --locked python ch23/curse.py
uv run --quiet --locked python ch23/together.py
