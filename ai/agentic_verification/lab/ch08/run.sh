#!/usr/bin/env bash
# Ch 8 引用的所有輸出都由這支腳本重現。
# 用法：bash ai/agentic_verification/lab/ch08/run.sh
# 很多指令是「故意失敗」的範例，所以不用 set -e；每個指令後面印出 exit code。
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PATH="$AV_ROOT/lab/node_modules/.bin:$PATH"   # eslint 10.16.0、typescript 6.0.3

run() {
  echo "\$ $*"
  "$@" 2>&1 | sed -e "s#$PWD/##g" -e "s#$HERE/##g"
  echo "[exit=${PIPESTATUS[0]}]"
}
section() { printf '\n######## %s\n' "$1"; }

section "versions"
ruff --version; eslint --version; tsc --version; cargo clippy --version; node --version
node -p "'typescript-eslint ' + require('$AV_ROOT/lab/node_modules/typescript-eslint/package.json').version"

section "0. ruff 預設規則集（0.16 起大幅擴充）"
mkdir -p /tmp/av-scratch/ch08/empty && cd /tmp/av-scratch/ch08/empty
printf 'import os\n' > a.py
ruff check --isolated --show-settings a.py 2>&1 | sed -n '/linter.rules.enabled/,/^\]/p' | grep -c '^	'
ruff check --isolated --show-settings a.py 2>&1 | sed -n '/linter.rules.enabled/,/^\]/p' | grep -E '\((S102|S110|S307|BLE001|E722|T201|PGH003|PGH004)\)' || true
ruff rule --all --output-format json | python -c 'import json,sys; print(len(json.load(sys.stdin)), "rules in total")'

section "1. tabsplit 副本（py/tabsplit）"
cd "$HERE/py/tabsplit"
run ruff check --no-cache
cat ruff.agent.toml
run ruff check --no-cache --config ruff.agent.toml
echo "--- 全開（ALL）：前 12 名"
ruff check --no-cache --isolated --select ALL --statistics 2>/dev/null | head -12
ruff check --no-cache --isolated --select ALL --statistics 2>/dev/null | tail -2
echo "--- 命令列覆蓋設定"
run ruff check --no-cache --config ruff.agent.toml --ignore S307,PLC0415 --output-format concise
echo "--- S307 建議的 ast.literal_eval 能不能取代 tabsplit 的 eval？"
run python -c 'import ast; print(ast.literal_eval("2")); print(ast.literal_eval("1/2*2"))'

section "2. agent 常見的五種寫法（py/smells）"
cd "$HERE/py/smells"
run ruff check --no-cache --isolated smells.py
run ruff check --no-cache --config ../tabsplit/ruff.agent.toml smells.py

section "3. 消音寫法（py/silencers）"
cd "$HERE/py/silencers"
run ruff check --no-cache --config ../tabsplit/ruff.agent.toml --output-format concise .
echo "--- 讓 ruff 不理任何行內消音，只跑 S307"
run ruff check --no-cache --config ../tabsplit/ruff.agent.toml --ignore-noqa --select S307 --output-format concise .
echo "--- 一行 grep：ruff 沒有規則的那幾種消音註解"
run grep -nE '#[[:space:]]*(pyright:|type:[[:space:]]*ignore)' blanket.py downgrade.py silencers.py
echo "--- banned-api 與別名（py/aliases）"
cd "$HERE/py/aliases"
run ruff check --no-cache --config ruff.only-typing.toml --output-format concise .
run ruff check --no-cache --config ../tabsplit/ruff.agent.toml --output-format concise .
echo "--- --add-noqa（在 /tmp 的副本上）"
rm -rf /tmp/av-scratch/ch08/addnoqa && mkdir -p /tmp/av-scratch/ch08/addnoqa
cp "$HERE/py/smells/smells.py" "$HERE/py/tabsplit/ruff.agent.toml" /tmp/av-scratch/ch08/addnoqa/
cd /tmp/av-scratch/ch08/addnoqa
run ruff check --no-cache --config ruff.agent.toml --add-noqa smells.py
grep -n 'noqa' smells.py
run ruff check --no-cache --config ruff.agent.toml smells.py

section "4. ESLint + typescript-eslint（ts/）"
cd "$HERE/ts"
run node money.ts
run eslint money.ts silencers.ts
run eslint --rule "no-restricted-syntax: off" --rule "no-eval: off" money.ts
run eslint evade.ts
run node evade.ts
run eslint disable.ts
run eslint -c eslint.locked.config.js disable.ts
run eslint described.ts
run tsc --ignoreConfig --noEmit --strict described.ts
printf 'export {};\nconst n = 1; // eslint-disable-line no-eval\nconsole.log(n);\n' > /tmp/av-scratch/ch08/unused.ts
cp /tmp/av-scratch/ch08/unused.ts ./unused.ts
run eslint unused.ts
run eslint --report-unused-disable-directives-severity error unused.ts
rm -f unused.ts
echo "--- 型別感知的規則：JSON.parse 的 any（Ch 7 缺口二）"
run tsc --ignoreConfig --noEmit --strict json_any.ts
run eslint json_any.ts
run eslint -c eslint.typed.config.js json_any.ts
echo "--- 照訊息修好之後"
run eslint cents.ts money_fixed.ts
run tsc -p tsconfig.json
run node money_fixed.ts

section "5. clippy（rs/）"
cd "$HERE/rs"
run cargo build -q -p ch08-plain --bin money-plain
run ./target/debug/money-plain
run cargo clippy -q -p ch08-plain --bin money-plain
run cargo clippy -q -p ch08-strict --bin money-strict
run cargo clippy -q -p ch08-strict --bin allowed-strict
run cargo clippy -q -p ch08-locked
run cargo clippy -q -p ch08-plain --bin reasoned
run cargo clippy -q -p ch08-strict --bin fixed-strict
run cargo run -q -p ch08-strict --bin fixed-strict
echo "--- 命令列也是一扇門：--cap-lints 會壓過 forbid"
run env RUSTFLAGS="--cap-lints warn" cargo clippy -q -p ch08-locked
run env RUSTFLAGS="--cap-lints allow" cargo clippy -q -p ch08-strict --bin money-strict
