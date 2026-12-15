#!/usr/bin/env bash
# Ch 11 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch11/run.sh
# 很多指令是「故意失敗」的範例，所以不用 set -e；每個指令後面印出 exit code。
# 會改程式的變體一律套 patch 在 /tmp/av-scratch/ch11/ 的副本上，不動 repo 裡的檔案。
# 注意：同一份合約有多條違規時，import-linter 印出的順序每次可能不同。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PATH="$AV_ROOT/lab/node_modules/.bin:$PATH"   # 用 lab/node_modules 裡的 dependency-cruiser 18.9.1、eslint、tsc
SCRATCH=/tmp/av-scratch/ch11
rm -rf "$SCRATCH" && mkdir -p "$SCRATCH"

# 印出指令、執行、把 scratch 路徑換成 $SCRATCH、把本目錄的絕對路徑去掉，最後印 exit code
run() {
  echo "\$ $*" | sed -e "s#$SCRATCH#\$SCRATCH#g"
  "$@" 2>&1 | sed -e "s#$SCRATCH#\$SCRATCH#g" -e "s#$HERE/##g"
  echo "[exit=${PIPESTATUS[0]}]"
}
# lint <PYTHONPATH> <設定檔...>：不寫快取（預設會在目前目錄建 .import_linter_cache）、不印 logo
lint() { local pp="$1"; shift; run env PYTHONPATH="$pp" lint-imports --no-cache --no-logo "$@"; }
section() { printf '\n######## %s\n' "$1"; }
# 把 tabsplit 副本複製到 scratch，套上 py/patches/<name>.patch
variant() {
  rm -rf "$SCRATCH/$1" && cp -R "$HERE/py/tabsplit" "$SCRATCH/$1"
  patch -s -p1 -d "$SCRATCH/$1" < "$HERE/py/patches/$1.patch"
}

section "versions"
lint-imports --version; depcruise --version; node --version; ruff --version; eslint --version

cd "$HERE/py"
section "1. layers 合約抓 B10（tabsplit 副本）"
lint tabsplit/src contracts/layers.ini

section "2. Ch 7 的 layering 對照組（pyright 0 錯的那個），唯讀"
lint ../../ch07/py/layering contracts/ch07-layering.ini

section "3. acyclic_siblings：看得到循環，但建議拔掉合法的那條邊"
lint tabsplit/src contracts/acyclic.ini

section "4. forbidden：間接 import 也算"
lint tabsplit/src contracts/forbidden.ini

section "5. independence：原樣 KEPT，agent 讓 settle 去 import fx 後 BROKEN"
lint tabsplit/src contracts/independence.ini
variant settle-imports-fx
lint "$SCRATCH/settle-imports-fx/src" contracts/independence.ini

section "6. 正式版設定檔（exhaustive + guidance + forbidden）"
lint tabsplit/src contracts/tabsplit.ini
echo "--- 新增模組：非窮舉版看不到，窮舉版抓到"
variant new-report-module
lint "$SCRATCH/new-report-module/src" contracts/layers.ini
lint "$SCRATCH/new-report-module/src" contracts/layers-exhaustive.ini
echo "--- 正確修法：常數搬到下層"
variant fix-b10
lint "$SCRATCH/fix-b10/src" contracts/tabsplit.ini contracts/acyclic.ini
(cd "$SCRATCH/fix-b10" && run env PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests)

section "7. 繞路與設定陷阱"
echo "--- importlib 動態 import：合約 KEPT，測試照過；ruff banned-api 補位"
variant importlib-escape
lint "$SCRATCH/importlib-escape/src" contracts/layers.ini
(cd "$SCRATCH/importlib-escape" && run env PYTHONPATH=src python -m pytest -q -p no:cacheprovider tests)
run ruff check --no-cache --config lint/ruff.toml "$SCRATCH/importlib-escape/src"
run ruff check --no-cache --config lint/ruff.toml tabsplit/src
echo "--- TYPE_CHECKING 區塊裡的 import：預設算，exclude_type_checking_imports 後不算"
variant type-checking-import
lint "$SCRATCH/type-checking-import/src" contracts/layers.ini
lint "$SCRATCH/type-checking-import/src" contracts/escapes/layers-exclude-tc.ini
echo "--- agent 在設定檔加 ignore_imports"
lint tabsplit/src contracts/escapes/layers-ignore.ini
echo "--- 名稱打錯：外部模組默默 KEPT；內部模組與層名會報錯；外部模組沒開 include_external_packages 會報錯"
lint tabsplit/src contracts/escapes/forbidden-typo.ini
lint tabsplit/src contracts/escapes/forbidden-internal-typo.ini
lint tabsplit/src contracts/escapes/layers-typo.ini
lint tabsplit/src contracts/escapes/forbidden-no-external.ini
echo "--- 選項名打錯：2.17 起會報錯"
lint tabsplit/src contracts/escapes/misspelled-option.ini

section "8. dependency-cruiser：domain → infra"
cd "$HERE/ts"
run node src/app/main.ts
run tsc --noEmit --allowImportingTsExtensions --noUncheckedIndexedAccess --module nodenext --types node src/app/main.ts
run depcruise src
run depcruise -T err-long src
echo "--- 關掉 tsPreCompilationDeps：只剩執行期還存在的依賴"
run depcruise -c no-precomp.cjs src
echo "--- 修好的版本"
run depcruise fixed
run node fixed/app/main.ts

section "9. dependency-cruiser：三種繞路，以及 eslint 補位"
run depcruise escapes
run depcruise -c no-precomp.cjs escapes
run node -e 'import("./escapes/domain/computed.ts").then((m) => m.persist2(1, 5))'
run eslint --no-config-lookup -c lint/eslint.config.mjs escapes

section "10. baseline：先凍結舊違規，只擋新的"
rm -rf "$SCRATCH/tsb" && mkdir -p "$SCRATCH/tsb" && cp -R src .dependency-cruiser.cjs "$SCRATCH/tsb/"
cd "$SCRATCH/tsb"
run depcruise src --baseline known.json
run depcruise src --ignore-known known.json
printf 'import { readFileSync } from "node:fs";\nexport const rates = () => readFileSync("rates.json", "utf8");\n' >> src/domain/money.ts
run depcruise src --ignore-known known.json
cp known.json shrink.json
run depcruise src --baseline shrink.json --baseline-mode shrink-only
run depcruise src --baseline known.json
run depcruise src --ignore-known known.json

section "11. group matching：\\1 vs \$1"
cd "$HERE/ts/groups"
run depcruise -c backref.cjs contexts
run depcruise -c dollar.cjs contexts

section "12. --affected：在 scratch 的 git repo 裡試（repo 內不放 .git）"
rm -rf "$SCRATCH/aff" && mkdir -p "$SCRATCH/aff" && cp -R "$HERE/ts/fixed" "$HERE/ts/.dependency-cruiser.cjs" "$SCRATCH/aff/"
cd "$SCRATCH/aff"
git init -q -b main && git add -A && git -c user.name=lab -c user.email=lab@example.invalid commit -qm base
printf 'import { readFileSync } from "node:fs";\nexport const rates = () => readFileSync("rates.json", "utf8");\n' >> fixed/domain/money.ts
run depcruise fixed --affected main
run depcruise fixed
