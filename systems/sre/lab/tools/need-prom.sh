#!/usr/bin/env bash
# 需要 promtool 的段落先執行這支；沒有就以 77 結束。
command -v promtool >/dev/null 2>&1 || { echo "沒有測：找不到 promtool。安裝方式見 Ch 0 的「選配：Prometheus」。" >&2; exit 77; }
promtool --version 2>&1 | head -1
