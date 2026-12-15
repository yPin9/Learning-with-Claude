claude -p --setting-sources "" --settings ../settings.stop-hook.json --strict-mcp-config --disable-slash-commands --no-session-persistence \
  --output-format stream-json --verbose --model claude-haiku-5-5 --max-budget-usd 0.50 \
  --permission-mode dontAsk --tools "Read,Edit,Write,Bash,Glob,Grep" \
  --allowedTools "Read" "Edit" "Glob" "Grep" "Bash(make verify)" "Bash(python *)" "Bash(PYTHONPATH=src python *)" "Bash(git diff*)" "Bash(git status*)" "Bash(echo *)" "Bash(cat *)" "Bash(ls *)" \
  -- "$(cat ../prompt.txt)" < /dev/null
