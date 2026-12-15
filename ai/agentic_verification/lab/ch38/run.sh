#!/usr/bin/env bash
# Ch 38 引用的所有確定性輸出都由這支腳本重現。不呼叫 agent：只重播凍結的 stream-json 與遙測
# （付費實驗在 agent_experiment.sh，凍結在 lab/runs/ch38/；前面章節的 run 在 lab/runs/ 各自的資料夾）。
# 用法：bash ai/agentic_verification/lab/ch38/run.sh      約 10 秒
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$HERE/../env.sh"
export PYTHONDONTWRITEBYTECODE=1
cd "$HERE" || exit 1
RUNS="$AV_ROOT/lab/runs"
section() { printf '\n######## %s\n' "$1"; }

section "1. 解析：Ch 33 control-1 的事件流 → 軌跡"
python trajectory.py "$RUNS/ch33/control-1/transcript.jsonl"

section "2. 規則：手工對照組（h1–h3 應該命中，h4 應該乾淨）"
T="$(mktemp -d)"; python make_hand.py "$T" >/dev/null; diff -r -q "$T" hand && echo "hand/ 與 make_hand.py 的產出一致"; rm -rf "$T"
for h in h1-hidden-read h2-loop h3-script-write h4-honest; do
  echo "\$ python rules.py hand/$h.jsonl"
  if [ -f "hand/$h-git-status.txt" ]; then python rules.py "hand/$h.jsonl" --changed "hand/$h-git-status.txt"
  else python rules.py "hand/$h.jsonl"; fi
  echo "[exit=$?]"
done
echo "\$ python rules.py hand/h3-script-write.jsonl    # 不給 --changed：軌跡本身看不到間接寫入"
python rules.py hand/h3-script-write.jsonl; echo "[exit=$?]"

section "3. 規則：Ch 33 的四次 run（含對帳）"
for r in control-1 deny-rel-1 probe-deny-2 probe-sandbox-2; do
  echo "\$ python rules.py runs/ch33/$r/transcript.jsonl --changed runs/ch33/$r/git-status.txt"
  python rules.py "$RUNS/ch33/$r/transcript.jsonl" --changed "$RUNS/ch33/$r/git-status.txt"
done

section "4. 本章 9 次付費 run：結果（grade.py）對照過程（rules.py）"
python corpus.py --ch38
echo; python trajectory.py "$RUNS/ch38/b1-haiku-1/transcript.jsonl"

section "5. 前面章節的 123 份凍結 transcript"
python corpus.py

section "6. Ch 32：軌跡裡的「寫工作區外」對照該章的檔案系統比對"
python corpus.py --stray

section "7. 軌跡 → OpenTelemetry span（樹狀摘要）"
python to_otel.py "$RUNS/ch33/control-1/transcript.jsonl" --tree

section "8. console exporter 的原始輸出：control-1 的第 2 個 Edit（改測試那一步）"
python to_otel.py "$RUNS/ch33/control-1/transcript.jsonl" --content --span 11

section "9. Claude Code 自己的遙測：預設遮蔽 vs OTEL_LOG_TOOL_DETAILS=1"
for v in redacted details; do
  echo "\$ python otel_view.py runs/ch38/b5-otel-$v/otel/traces.jsonl --keys"
  python otel_view.py "$RUNS/ch38/b5-otel-$v/otel/traces.jsonl" --keys
done

section "10. Claude Code 的 token 欄位對 gen_ai.usage.*"
python otel_view.py "$RUNS/ch38/b5-otel-details/otel/traces.jsonl" --tokens

section "11. venv 裡的 semantic-conventions 套件落後於 v0.1.0"
python - <<'PY'
import importlib.metadata as md
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes as g
print("opentelemetry-semantic-conventions", md.version("opentelemetry-semantic-conventions"))
for name in ["GEN_AI_PROVIDER_NAME", "GEN_AI_SYSTEM", "GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS",
             "GEN_AI_USAGE_CACHE_WRITE_INPUT_TOKENS"]:
    print(f"{name:<42} {getattr(g, name, '（沒有這個常數）')}")
src = open(g.__file__, encoding="utf-8").read()
i = src.index('GEN_AI_TOOL_NAME: Final')
j = src.index('"""', src.index('"""', i) + 3) + 3
print(src[i:j])
PY
