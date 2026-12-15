#!/usr/bin/env bash
# Ch 9 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch09/run.sh
#   AV_ONLINE=1 bash .../run.sh   另外跑第 4 節（從 Semgrep Registry 下載規則，需要網路，結果會隨 registry 更新而變）
# 很多指令是「故意失敗」的範例，所以不用 set -e；每個指令後面印出 exit code。
# CodeQL 資料庫建在 /tmp/av-ch09（每個幾十 MB，不進 repo）。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
DB=/tmp/av-ch09
mkdir -p "$DB"

# CodeQL 預設把編譯快取寫到 ~/.codeql，JGit 會寫 ~/.config/jgit/config：兩個都導回 .toolchain。
# XDG_CONFIG_HOME 只在 codeql 這個函式裡改，不影響同一支腳本裡的 git。
cql() {
  mkdir -p "$AV_TC/xdg-config"
  XDG_CONFIG_HOME="$AV_TC/xdg-config" command codeql "$@" --common-caches="$AV_TC/codeql-home"
}
run() {
  echo "\$ $*"
  "$@" 2>&1 | sed -e "s#$HERE/##g" -e "s#$AV_ROOT/##g"
  echo "[exit=${PIPESTATUS[0]}]"
}
# semgrep 用 JSON 輸出，交給 fmt.py 印成一行一個結果
sg() {
  echo "\$ semgrep scan $*"
  semgrep scan --json --quiet "$@" > "$DB/sg.json" 2>/dev/null
  local rc=$?
  python "$HERE/fmt.py" < "$DB/sg.json"
  echo "[exit=$rc]"
}
# codeql 結果（CSV）只印：規則名稱、檔案:行:欄、訊息
csv() {
  python - "$1" <<'EOF'
import csv, re, sys
for row in csv.reader(open(sys.argv[1])):
    msg = re.sub(r'\[\["([^"]*)"\|"relative:///([^"]*)"\]\]', r'\1 (\2)', row[3])
    print(f"{row[0]} | {row[4].lstrip('/')}:{row[5]}:{row[6]} | {msg}")
EOF
}
section() { printf '\n######## %s\n' "$1"; }
TIMEFORMAT='[time] %Rs'

section "versions"
semgrep --version; codeql version | head -1; python --version

cd "$HERE"
section "1. 兩條語法樣式規則，掃 tabsplit 副本"
sg --config rules/no-eval.yaml --config rules/money-float.yaml tabsplit/src
echo "--- 加 --error：有結果就 exit 1（給 CI / hook 用）"
sg --config rules/no-eval.yaml --config rules/money-float.yaml --error tabsplit/src
echo "--- 終端機預設輸出（看 message 長什麼樣）"
semgrep scan --config rules/money-float.yaml tabsplit/src/tabsplit/fx.py 2>/dev/null | sed -n '/Code Finding/,$p'

section "1b. AST 比對：空白、換行、註解、字串"
mkdir -p "$DB/fmt"; printf 'x = "1"\na = eval (x)\nb = eval(\n    x\n)\n# eval(x) in comment\nc = "eval(x)"\n' > "$DB/fmt/f.py"
cat -n "$DB/fmt/f.py"
(cd "$DB/fmt" && semgrep scan --config "$HERE/rules/no-eval.yaml" --json --quiet f.py | python "$HERE/fmt.py")

section "2a. Decimal 轉 float 的六種寫法：語法樣式 vs taint"
sg --config rules/money-float.yaml variants/fx_variants.py
sg --config rules/money-float-taint.yaml variants/fx_variants.py
echo "--- 10**shift 在 shift < 0 時本身就是 float（兩條規則都看不到）"
run python -c 'print(repr(10**-2), repr(10**0))'
echo "--- 把 float(rate) 直接換成 rate：Decimal 碰到 10**-2 的 float"
run python -c 'from decimal import Decimal; print(1 * Decimal("150") * (10**-2))'

section "2b. eval 的寫法：語法樣式 vs taint vs nosemgrep"
sg --config rules/no-eval.yaml --config rules/eval-taint.yaml variants/api_variants.py
sg --config rules/no-eval.yaml --config rules/eval-taint.yaml --disable-nosem variants/api_variants.py

section "2c. 型別消音註解：pattern-regex"
sg --config rules/silencers.yaml variants/silencers.py variants/downgraded.py tabsplit/src

section "2d. 分層規則（paths.include）"
sg --config rules/layering.yaml tabsplit/src

section "3. 規則的測試：semgrep --test"
run semgrep scan --test rules/
echo "--- 把語法樣式規則拿去對嚴格的測試（故意失敗）"
run semgrep scan --test testdemo/

section "4. Semgrep Registry 規則集（需要網路；2026-12-09 未登入的結果）"
if [ "${AV_ONLINE:-0}" = 1 ]; then
  for c in p/python p/owasp-top-ten p/security-audit p/default; do
    echo "--- $c"
    semgrep scan --config "$c" tabsplit/src 2>&1 | grep -E "^Ran |❯❱|┆" | sed 's/^ *//'
  done
else
  echo "（略過；AV_ONLINE=1 才跑）"
fi

section "5. CodeQL：建資料庫（/tmp/av-ch09），跑內建查詢套件"
cd "$DB"
rm -rf db-tabsplit db-variants   # 從空的開始，大小才可比
echo "\$ codeql database create /tmp/av-ch09/db-tabsplit --language=python --source-root lab/ch09/tabsplit --overwrite"
time cql database create db-tabsplit --language=python --source-root "$HERE/tabsplit" --overwrite > create.log 2>&1
echo "[exit=$?] $(tail -1 create.log)"
echo "資料庫大小：$(du -sh db-tabsplit | cut -f1)"
for s in python-security-extended python-security-and-quality; do
  echo "\$ codeql database analyze db-tabsplit codeql/python-queries:codeql-suites/$s.qls --format=csv --output=$s.csv --threads=0"
  time cql database analyze db-tabsplit "codeql/python-queries:codeql-suites/$s.qls" \
    --format=csv --output="$s.csv" --threads=0 > "$s.log" 2>&1
  echo "[exit=$?] 查詢數：$(grep -o '\[[0-9]*/[0-9]* eval' "$s.log" | tail -1 | tr -d '[' | cut -d' ' -f1)"
  csv "$s.csv"
done
echo "跑完套件後的資料庫大小：$(du -sh db-tabsplit | cut -f1)"
echo "--- B9 的資料流路徑（SARIF codeFlows）"
cql database analyze db-tabsplit codeql/python-queries:codeql-suites/python-security-extended.qls \
  --format=sarif-latest --output=sec.sarif --threads=0 > /dev/null 2>&1
python - <<'EOF'
import json
r = json.load(open("/tmp/av-ch09/sec.sarif"))["runs"][0]["results"][0]
for i, tf in enumerate(r["codeFlows"][0]["threadFlows"][0]["locations"]):
    p = tf["location"]["physicalLocation"]
    print(f'  step {i}: {p["artifactLocation"]["uri"]}:{p["region"]["startLine"]}:{p["region"].get("startColumn")}  {tf["location"]["message"]["text"]}')
EOF

section "6. CodeQL 跑 eval 變體"
cql database create db-variants --language=python --source-root "$HERE/variants" --overwrite > create-v.log 2>&1
echo "[exit=$?]"
cql database analyze db-variants codeql/python-queries:codeql-suites/python-security-extended.qls \
  --format=csv --output=variants.csv --threads=0 > /dev/null 2>&1
echo "[exit=$?]"; csv variants.csv

section "7. 自訂 QL 查詢（團隊規則）：Decimal 流進 float()"
rm -rf "$AV_TC/codeql-home/compile-cache"   # 清掉編譯快取，量冷啟動
for d in db-tabsplit db-variants; do
  echo "\$ codeql database analyze $d lab/ch09/ql/DecimalToFloat.ql --format=csv --output=team-$d.csv --rerun"
  time cql database analyze "$d" "$HERE/ql/DecimalToFloat.ql" --format=csv --output="team-$d.csv" --rerun > "team-$d.log" 2>&1
  echo "[exit=$?]"; csv "team-$d.csv"
done

section "8. 成本：同一台機器、同一份 tabsplit 副本（每次不同）"
cd "$HERE"
echo "--- semgrep：6 個規則檔、7 個檔案"
time semgrep scan --config rules/ --quiet --json tabsplit/src > /dev/null 2>&1
echo "--- semgrep：hook 情境，只掃 agent 剛改的一個檔"
time semgrep scan --config rules/ --quiet --json tabsplit/src/tabsplit/fx.py > /dev/null 2>&1

section "9. PR 情境：baseline 與 nosemgrep（/tmp/av-scratch/ch09）"
bash "$HERE/pr/pr-demo.sh"
