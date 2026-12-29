#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
uv run --quiet --locked python ch03/rival_diagnoses.py
uv run --quiet --locked python ch03/rival_diagnoses.py --cut 0.25 | sed -n 1,4p
uv run --quiet --locked python ch03/rescue.py
uv run --quiet --locked python ch03/matrix.py
# 空的證據表必須失敗；沒有失敗就代表檢查壞了
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; echo "id,evidence,A,B,C" > "$T/empty.csv"
if uv run --quiet --locked python ch03/matrix.py "$T/empty.csv"; then echo "空表沒有被抓到"; exit 1; fi
uv run --quiet --locked python ch03/evidence_weight.py
