2026-12-10，Claude Code 2.1.336。目的：確認 opus 呼叫的 modelUsage 裡多出來的 claude-haiku-5-5 不是寫判決的那個模型。
指令（工作目錄 /tmp/av-scratch/ch31/cwd，prompt = build_prompt.py binary c02）：
  claude -p --setting-sources "" --strict-mcp-config --disable-slash-commands --no-session-persistence \
    --output-format stream-json --verbose --tools "" --model claude-opus-5-5 --max-budget-usd 0.10 < prompt
結果（c02-stream.jsonl，已刪掉 rate_limit_event 那一行——它只有帳號的額度狀態）：
  兩則 assistant 訊息（thinking、text）的 message.model 都是 claude-opus-5-5；判決文字在 text 那一則。
  result 的 modelUsage：claude-opus-5-5 US$0.0130、claude-haiku-5-5 US$0.00035；haiku 那筆沒有出現在任何 assistant 訊息裡，
  是 Claude Code 自己的附帶呼叫。total_cost_usd 0.0133578（計入本章合計）。
