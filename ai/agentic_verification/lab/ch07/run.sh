#!/usr/bin/env bash
# Ch 7 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch07/run.sh
# 很多指令是「故意失敗」的範例，所以不用 set -e；每個指令後面印出 exit code。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PATH="$AV_ROOT/lab/node_modules/.bin:$PATH"   # 用 lab/node_modules 裡的 typescript 6.0.3

# 印出指令、執行、把絕對路徑換成相對路徑（輸出才能和章節逐字比對），最後印 exit code
run() {
  echo "\$ $*"
  "$@" 2>&1 | sed -e "s#$PWD/##g" -e "s#$HERE/##g"
  echo "[exit=${PIPESTATUS[0]}]"
}
section() { printf '\n######## %s\n' "$1"; }

section "versions"
pyright --version; tsc --version; rustc --version; node --version

section "1. tabsplit 副本：pyright 設定階梯（py/tabsplit）"
cd "$HERE/py/tabsplit"
run pyright
for c in basic standard strict basic-no-ignore strict-no-ignore full; do
  echo "--- pyright.$c.json:"; cat "pyright.$c.json"
  run pyright -p "pyright.$c.json"
done
echo "--- B4 在執行時的樣子"
run env PYTHONPATH=src python -u -c 'from decimal import Decimal
from tabsplit.fx import convert
from tabsplit.money import Money
r = convert(Money(5, "USD"), "USD", Decimal(1))
print(repr(r))
print(r + Money(1, "USD"))'

section "2. 設定檔放錯位置（py/wrongroot）"
cd "$HERE/py"
run pyright -p wrongroot/pyright.json
run pyright -p wrongroot/pyright.quiet.json

section "3. 單向依賴沒有循環（py/layering）"
cd "$HERE/py"
run pyright -p layering/pyright.json

section "4. 六種消音寫法（py/silencers）"
cd "$HERE/py/silencers"
for c in basic strict strict-no-ignore; do run pyright -p "pyright.$c.json"; done

section "4b. 方括號裡的錯誤碼（py/brackets）"
cd "$HERE/py"
run pyright -p brackets/pyright.json

section "4c. 檔案層級的 # type: ignore（py/filelevel）"
cd "$HERE/py/filelevel"
run pyright -p pyright.strict.json
run pyright -p pyright.strict-no-ignore.json

section "5. NewType（py/newtype）"
cd "$HERE/py/newtype"
run pyright -p pyright.strict.json
run python cents.py

section "6. TypeScript（ts/）"
cd "$HERE/ts"
run tsc --noEmit defaults.ts
run tsc --ignoreConfig --noEmit defaults.ts
run tsc --ignoreConfig --noEmit --strict false defaults.ts
run tsc -p tsconfig.strict-only.json
run tsc -p tsconfig.json
run tsc --ignoreConfig --noEmit --strict request_unknown.ts
run tsc --ignoreConfig --noEmit --strict expect_error.ts
run tsc --ignoreConfig --noEmit --strict add.ts
echo "--- tsc --all 裡和 ignore 有關的選項："
tsc --all | grep -i -A1 "ignore"
for f in alias branded silencers allocate request; do run node "$f.ts"; done

section "7. Rust（rs/）"
cd "$HERE/rs"
rm -rf target && mkdir -p target
run rustc --edition 2024 -o target/newtype newtype.rs
run ./target/newtype
run rustc --edition 2024 --cfg feature_mix -o target/newtype_mix newtype.rs
run rustc --edition 2024 --cfg feature_add -o target/newtype_add newtype.rs
run rustc --edition 2024 -o target/transfer transfer.rs
run ./target/transfer
run rustc --edition 2024 --cfg zero_literal -o target/transfer_zero transfer.rs
run rustc --edition 2024 --cfg twice -o target/transfer_twice transfer.rs
run rustc --edition 2024 -o target/escape escape.rs
run ./target/escape
