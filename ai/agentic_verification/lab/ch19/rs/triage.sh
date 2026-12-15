#!/usr/bin/env bash
# 把一個資料夾裡的 crash 檔逐一重播，依 panic 訊息分桶（引號裡的具體輸入換成 ...）。
# 用法：bash triage.sh <fuzz target 名稱> <crash 資料夾>   （先跑過 cargo +nightly fuzz build）
set -u
HOST="$(rustc +nightly -vV | sed -n 's/^host: //p')"
BIN="$(cd "$(dirname "$0")" && pwd)/fuzz/target/$HOST/release/$1"
for f in "$2"/crash-*; do
  "$BIN" "$f" 2>&1 | grep -A1 'panicked at' | tail -1
done | sed -E 's/"([^"\\]|\\.)*"/.../g' | sort | uniq -c | sort -rn
