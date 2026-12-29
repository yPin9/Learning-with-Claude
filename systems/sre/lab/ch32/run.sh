#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch32.expiry
uv run --quiet python -m ch32.schedule
uv run --quiet python -m ch32.check_cert      # 沒有 openssl 時以 77 結束
