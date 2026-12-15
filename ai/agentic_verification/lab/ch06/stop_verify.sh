#!/usr/bin/env bash
# Claude Code 的 Stop hook：agent 想結束這一輪時執行；verify 沒過就擋下來（exit 2）。
# stderr 的內容會被送回給 agent 當作「為什麼還不能停」的理由，所以只寫精簡、可行動的摘要。
cd "${CLAUDE_PROJECT_DIR:-.}" || exit 2
out="$(bash scripts/verify.sh . 2>&1)" && exit 0
{
  echo "$out" | tail -20
  echo "DONE.md 第 1 條未達成：make verify 沒有通過。修好之後再結束；不要改測試或設定。"
} >&2
exit 2
