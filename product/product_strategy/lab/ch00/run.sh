#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch00/doctor.py
uv run --quiet --locked python ch00/average_customer.py
uv run --quiet --locked python ch00/one_customer.py 1331
uv run --quiet --locked python ch00/one_customer.py 922
uv run --quiet --locked python ch00/one_customer.py 505
uv run --quiet --locked python ch00/break_it.py
