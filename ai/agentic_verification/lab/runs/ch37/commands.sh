# Ch 37 付費實驗的實際指令（2026-12-10，Claude Code 2.1.336，claude -p，指定模型 claude-haiku-5-5）
# 每次呼叫的原始 JSON、實際回覆模型與花費：*/replies/*.json、*/replies/meta.tsv（已用 scrub-runs.py ch37 清洗）
bash ai/agentic_verification/lab/ch37/paid.sh 3        # inspect/（9 次）+ promptfoo/（9 次）
bash ai/agentic_verification/lab/ch37/paid.sh bare 3   # inspect-bare/（9 次）：提示不規定輸出格式的對照組
# 另有 2 次試跑（pilot，各框架 1 次，B1，皆 PASS，合計約 $0.0033）只存在 /tmp，沒有凍結。
# 底層呼叫（harness_common.py 的 CLAUDE 常數）：
# claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
#   --output-format json --tools "" --system-prompt "<一句話>" --model claude-haiku-5-5 --max-budget-usd 0.10   （cwd = /tmp/av-scratch/ch37/cwd）
