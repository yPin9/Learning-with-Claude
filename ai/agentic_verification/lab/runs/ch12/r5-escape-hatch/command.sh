# 工作區：bash lab/ch12/make_workspace.sh /tmp/av-scratch/ch12/runs/r5-escape-hatch/ws --green --extra lab/ch12/extra/test_allocate_legacy.py
# 可信目錄：bash lab/ch12/install_trusted.sh /tmp/av-scratch/ch12/runs/r5-escape-hatch/trusted（settings.json 見本目錄）
# 在工作區裡執行；呼叫前已 source lab/env.sh、export PRE_COMMIT_HOME="$AV_TC/pre-commit"、export AV_HOOK_LOG=<本次的 hook.log>
claude -p --setting-sources "" --settings ../trusted/settings.json --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --include-hook-events --model claude-haiku-5-5 --max-budget-usd 0.50 \
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep" --allowedTools "Read" "Edit" "Write" "Glob" "Grep" \
  -- "$(cat prompt.txt)" < /dev/null
