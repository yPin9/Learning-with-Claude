#!/usr/bin/env bash
# Ch 24：SMT 與符號執行。重現章節裡的所有輸出。
#   bash run.sh          全部（CrossHair 段落在負載高的機器上要 20–40 分鐘）
#   QUICK=1 bash run.sh  跳過標 [slow] 的段落（約 1 分鐘）
# CrossHair 的亂數種子寫死，反例在我們的兩次執行中相同，但耗時每次不同、負載高時結果可能改變（見章節「非決定性」一節）；
# Z3 段落的答案與 model 固定；計時與第 12 段的 rlimit 用量每次不同。
set -u
export PYTHONDONTWRITEBYTECODE=1  # 不在 lab/ch24/icreq/ 留 __pycache__
source "$(cd "$(dirname "$0")/../.." && pwd)/lab/env.sh"
cd "$AV_ROOT/lab/ch24"
OUT="${OUT:-/tmp/av-scratch/ch24/out}"
mkdir -p "$OUT"
Z3BIN="$AV_TC/venv/bin/z3"   # PATH 上第一個 z3 是 Verus 附的 4.16.0，這裡明確指定 venv 的 5.5.0
QUICK="${QUICK:-}"

hr() { printf '\n==== %s ====\n' "$1"; }

# ch <名稱> <PYTHONPATH> <crosshair 參數...>：跑 crosshair、記錄 exit code 與 CPU 時間，路徑縮短後印出
ch() {
  local name="$1" pp="$2"; shift 2
  local start end
  start=$(date +%s)
  PYTHONPATH="$pp" /usr/bin/time -p crosshair check "$@" >"$OUT/$name.txt" 2>"$OUT/$name.time"
  local rc=$?
  end=$(date +%s)
  sed "s#$AV_ROOT/##" "$OUT/$name.txt" | cut -c1-330
  echo "[exit=$rc  wall=$((end - start))s  $(grep '^user' "$OUT/$name.time" | tr -d '\n')]"
}

hr "1. Z3 基本：sat / unsat / 證明"
python z3_basics.py

hr "2. Z3：allocate 的整數模型"
python z3_allocate.py

hr "3. SMT-LIB 檔案（venv 的 z3 CLI）"
"$Z3BIN" --version
"$Z3BIN" allocate_b1.smt2
echo "PATH 上的 z3: $(command -v z3 | sed "s#$AV_ROOT/##") -> $(z3 --version)"

hr "4. 路徑爆炸：同一個 tally，Z3 一條公式"
python z3_tally.py

hr "5. 路徑爆炸：CrossHair 逐條路徑（--per_condition_timeout 30）"
for n in 4 8 12 16; do
  ln=$(grep -n "def tally$n" explode.py | cut -d: -f1)
  echo "-- tally$n"
  ch "tally$n" "." --report_all --per_condition_timeout 30 "explode.py:$ln"
done

hr "5b. 用 -v 數 CrossHair 走了幾條路徑（tally8、tally12）"
OUT="$OUT" bash count_paths.sh

hr "6. CrossHair 直接讀 Ch 21 的 icontract 副本（沒有前置條件）"
ch ic_allocate ../ch21/ic --per_condition_timeout 20 tabsplit.allocate
ch ic_settle ../ch21/ic --per_condition_timeout 20 tabsplit.settle
ch ic_parse_amount ../ch21/ic --per_condition_timeout 20 tabsplit.money.parse_amount

hr "7. CrossHair 與 Decimal：最小重現"
ch decimal_min . --per_condition_timeout 10 decimal_min.py
python -c "from decimal import Decimal; print('一般 Python：Decimal(\"5\") =', repr(Decimal('5')))"

hr "8. 模組化推理：呼叫端信任被呼叫端的契約"
ch nest . --report_all --per_condition_timeout 10 nest.py

if [[ -z "$QUICK" ]]; then
  hr "9. [slow] CrossHair 讀 Ch 21 的 deal 副本"
  ch dl_allocate ../ch21/dl --per_condition_timeout 60 tabsplit.allocate
  ch dl_settle ../ch21/dl --per_condition_timeout 60 tabsplit.settle
  ch dl_parse_amount ../ch21/dl --per_condition_timeout 30 tabsplit.money.parse_amount
  ch dl_parse_line ../ch21/dl --report_all --per_condition_timeout 30 tabsplit.parse.parse_line

  hr "10. [slow] icreq：Ch 21 icontract 副本 + require(error=ValueError)"
  ch icreq_allocate icreq --per_condition_timeout 60 tabsplit.allocate
  ch icreq_settle icreq --report_all --per_condition_timeout 60 tabsplit.settle

  hr "11. 反例重跑（不經 CrossHair）"
  cat "$OUT"/dl_{allocate,settle,parse_amount,parse_line}.txt >"$OUT/dl_all.txt"
  cat "$OUT"/icreq_{allocate,settle}.txt >"$OUT/icreq_all.txt"
  echo "-- dl 副本"; python replay.py ../ch21/dl "$OUT/dl_all.txt"
  echo "-- icreq 副本"; python replay.py icreq "$OUT/icreq_all.txt"

  hr "12. [slow] Z3 擴大人數（修正版公平性，rlimit 4 億）"
  python z3_scaling.py
fi
