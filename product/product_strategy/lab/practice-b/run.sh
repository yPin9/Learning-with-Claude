#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
P="uv run --quiet --locked python"
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
$P practice-b/teeth.py > "$D/t" & T=$!          # 最慢的一支先在背景跑
$P practice-b/facts.py
echo "== 四種方向的影響"
$P practice-b/impact.py practice-b/solution/{clinic,small,hold,all15}.md
echo "== 四種方向都要能通過"
$P practice-b/check.py practice-b/solution/{clinic,small,hold,all15}.md
echo "== 故意寫壞的、空白模板、不存在的檔案都要失敗"
for f in broken/proposal starter/proposal nothing; do
  if $P practice-b/check.py "practice-b/$f.md"; then echo "檢查沒有牙齒：$f 也通過了"; exit 1; fi
done
if $P practice-b/impact.py practice-b/broken/proposal.md; then echo "沒寫舊客戶竟然算得出來"; exit 1; fi
echo "== 牙齒測試"
wait "$T" || { cat "$D/t"; exit 1; }
cat "$D/t"
