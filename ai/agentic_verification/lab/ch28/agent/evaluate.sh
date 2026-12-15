#!/usr/bin/env bash
# 在 agent 碰不到的地方跑 TLC，評估 agent 寫的 Ledger.tla / Ledger.cfg。
# 用法：bash evaluate.sh <目錄>
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../../env.sh"
D="$1"
META=/tmp/av-scratch/ch28-agent-eval/states-$$
echo "1. 檔案: $(cd "$D" && ls *.tla *.cfg 2>/dev/null | tr '\n' ' ')"
echo "2. TLC（上限 120 秒）:"
# perl 的 alarm 在 exec 之後仍有效：java 跑超過 120 秒會被 SIGALRM 結束
(cd "$D" && perl -e 'alarm shift; exec @ARGV' 120 \
  java -XX:+UseParallelGC -cp "$TLA2TOOLS_JAR" tlc2.TLC -metadir "$META" -noGenerateSpecTE -nowarning \
  -config Ledger.cfg Ledger.tla 2>&1) \
  | grep -E "^Error|violated|No error|distinct states found|depth of the complete|Deadlock|deadlock|^State [0-9]+:|Parse Error|Semantic error|Unknown operator|Abort" | head -40
echo "   tlc exit=${PIPESTATUS[0]}"
rm -rf "$META"
echo "3. 粗略特徵（grep，最後以人讀規格為準）:"
echo "   重送/逾時相關字樣: $(grep -ciE 'retry|retries|resend|timeout|timedout|重送|逾時' "$D/Ledger.tla")"
echo "   conflict/版本比對: $(grep -ciE 'conflict|version' "$D/Ledger.tla")"
echo "   INVARIANT 行: $(grep -E 'INVARIANT' "$D/Ledger.cfg" | tr '\n' ' ')"
