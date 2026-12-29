#!/usr/bin/env bash
# Ch 33：備份盤點、還原演練與驗證（SQLite）；真的 PostgreSQL 時間點還原（要 Docker）。
# 沒有 Docker 時前兩段照跑，最後回 77（沒有測）。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch33.audit
uv run --quiet python -m ch33.drill
uv run --quiet python -m ch33.pitr
