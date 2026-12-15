# arms.sh：權限設定（被 trial.sh source，不單獨執行）。
# narrow   和 Ch 40 的 agent_trial.sh 逐項相同：agent 能跑 pytest，臨時的 python -c 檢查會被拒。
ALLOW_narrow=("Read" "Edit" "Write" "Glob" "Grep" "Bash(python -m pytest)" "Bash(python -m pytest *)"
              "Bash(cat *)" "Bash(ls *)" "Bash(grep *)" "Bash(head *)" "Bash(tail *)")
# TODO：如果你決定讓 agent 自測，在這裡定義 ALLOW_selftest=("${ALLOW_narrow[@]}" ...)，
#       加上哪幾條規則、為什麼夠用，寫進協定；正式跑之前先用 Ch 40 被拒的指令形狀試一次。
