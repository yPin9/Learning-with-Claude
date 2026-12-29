#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for m in shadow coverage order rollback timeline; do uv run --quiet python -m ch25.$m; done
