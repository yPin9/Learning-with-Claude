#!/usr/bin/env bash
# 需要叢集的 run.sh 在開頭執行這支：bash tools/need-cluster.sh || exit $?
# 缺工具、Docker 沒開 -> 印出原因並以 77 結束（表示「沒有測」，不是通過，也不是失敗）。
# 不寫死任何安裝路徑：工具要在 PATH 上。
for c in docker kind kubectl; do
  command -v "$c" >/dev/null 2>&1 || { echo "沒有測：找不到 ${c}。安裝方式見 Ch 0 的「選配：叢集」。" >&2; exit 77; }
done
if ! docker info >/dev/null 2>&1; then
  echo "沒有測：docker 指令在，但連不上 Docker。先啟動 Docker Desktop 或 Colima。" >&2; exit 77
fi
echo "叢集工具可用：$(kind version 2>/dev/null | cut -d' ' -f1-2)"
