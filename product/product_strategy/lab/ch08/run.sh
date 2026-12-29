#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
$P ch08/value.py
$P ch08/value.py --zero
$P ch08/chain.py
$P ch08/stake.py
