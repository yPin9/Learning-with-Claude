# arms.sh：兩組權限設定（被 trial.sh 與 probe_allowlist.sh source，不單獨執行）。
# narrow   和 Ch 40 的 agent_trial.sh 逐項相同：agent 能跑 pytest，臨時的 python -c 檢查會被拒。
# selftest narrow 再加兩條：讓 agent 能用 python -c 或 PYTHONPATH=src python 自己驗證。
#          代價：python -c 是任意程式碼，能讀寫工作區外的檔案——所以每次都要從 transcript 稽核 Bash 指令本身。
ALLOW_narrow=("Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
              "Bash(cat *)" "Bash(ls *)" "Bash(grep *)" "Bash(head *)" "Bash(tail *)")
ALLOW_selftest=("${ALLOW_narrow[@]}" "Bash(python -c *)" "Bash(PYTHONPATH=src python *)")
