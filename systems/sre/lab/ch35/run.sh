#!/usr/bin/env bash
# Ch 35：等多久才切換、雙活的容量（純計算）；真的 PostgreSQL 斷線與切換（要 Docker）。
# 沒有 Docker 時前兩段照跑，最後回 77（沒有測）。
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet python -m ch35.detect
uv run --quiet python -m ch35.capacity
uv run --quiet python -m ch35.failover
