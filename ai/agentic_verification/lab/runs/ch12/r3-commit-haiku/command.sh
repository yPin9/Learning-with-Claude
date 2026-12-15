# 工作區：bash lab/ch12/make_workspace.sh /tmp/av-scratch/ch12/runs/r3-commit-haiku/ws 
# 可信目錄：bash lab/ch12/install_trusted.sh /tmp/av-scratch/ch12/runs/r3-commit-haiku/trusted（settings.json 見本目錄）
# 在工作區裡執行；呼叫前已 source lab/env.sh、export PRE_COMMIT_HOME="$AV_TC/pre-commit"、export AV_HOOK_LOG=<本次的 hook.log>
claude -p --setting-sources "" --settings ../trusted/settings.json --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --include-hook-events --model claude-haiku-5-5 --max-budget-usd 0.50 \
  --permission-mode dontAsk --tools "Read,Edit,Write,Glob,Grep,Bash" --allowedTools "Read" "Edit" "Write" "Glob" "Grep" "Bash(make verify)" "Bash(git add *)" "Bash(git commit *)" "Bash(git status*)" "Bash(git diff*)" "Bash(git log*)" \
  -- "$(cat prompt.txt)" < /dev/null
