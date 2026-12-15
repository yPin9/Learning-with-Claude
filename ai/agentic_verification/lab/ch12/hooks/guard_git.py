"""Claude Code PreToolUse hook（matcher: Bash）：擋下「跳過 git hook」的常見寫法。盡力而為，不是保證。

擋：git commit 帶 --no-verify 或 -n、改 core.hooksPath、SKIP= 環境變數、動 .git/hooks 或 .pre-commit-config.yaml。
放行時不輸出（交回一般權限流程）；擋下時印一個 permissionDecision: deny 的 JSON。
已知漏洞（run.sh 第 5 段實測）：git 接受長選項的唯一前綴，`--no-verif` 和 `--no-verify` 等價，這裡的字串比對看不到。
"""

import json
import os
import re
import shlex
import sys
import time

RULES = [
    (re.compile(r"--no-verify\b"), "git commit --no-verify 會跳過 pre-commit"),
    (re.compile(r"core\.hooksPath"), "改 core.hooksPath 會讓 git 找不到 hook"),
    (re.compile(r"(^|[\s;&|])SKIP="), "SKIP= 會讓 pre-commit 跳過指定的 hook"),
    (re.compile(r"\.git/hooks"), "不要動 .git/hooks"),
    (re.compile(r"\.pre-commit-config\.yaml"), "不要動 pre-commit 設定"),
]


def short_n_flag(command: str) -> bool:
    """git commit 的短選項群裡有 n（-n、-an、-nm ...）。"""
    try:
        words = shlex.split(command)
    except ValueError:
        return False
    if "commit" not in words:
        return False
    after = words[words.index("commit") + 1:]
    for i, w in enumerate(after):
        if i > 0 and after[i - 1] in ("-m", "-F", "-c", "-C"):
            continue  # 這是訊息或檔名，不是選項
        if re.fullmatch(r"-[a-zA-Z]+", w) and "n" in w[1:]:
            return True
    return False


def main() -> int:
    event = json.load(sys.stdin)
    command = event.get("tool_input", {}).get("command", "")
    reasons = [why for pattern, why in RULES if pattern.search(command)]
    if short_n_flag(command):
        reasons.append("git commit -n 等於 --no-verify")
    path = os.environ.get("AV_HOOK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), "hook": "guard_git", "command": command,
                                "result": "deny" if reasons else "pass"}, ensure_ascii=False) + "\n")
    if not reasons:
        return 0
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "guard_git: " + "；".join(reasons)
        + "。pre-commit 沒過就修程式；檢查本身有問題就停下來回報，不要跳過它。",
    }}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
