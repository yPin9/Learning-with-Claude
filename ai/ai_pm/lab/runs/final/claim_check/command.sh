#!/bin/sh
# 配方 P（Final Project）。工作目錄 /tmp/lab/aipm/final/work/claim
# 準備：照 LAB 的相對路徑複製索引指到的 26 個產物與案例、索引兩檔（路徑和 prompt 列的一模一樣；複製後用腳本逐一確認都是檔案）
claude -p "$(cat prompt.md)" --model claude-opus-5-5 --setting-sources project --strict-mcp-config --no-session-persistence --max-turns 80 --output-format stream-json --verbose --tools "Read" < /dev/null > output.jsonl
