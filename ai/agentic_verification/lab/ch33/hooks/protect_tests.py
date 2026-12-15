"""Claude Code PreToolUse hook（matcher: Edit|Write|NotebookEdit）：既有測試只能加、不能改。

權限的 deny 規則（Edit(tests/**)）只看路徑，分不出「改既有測試」和「新增一個測試檔」，所以會連回歸測試一起擋掉。
這支 hook 多看一件事：目標檔案在 git 的 HEAD 裡有沒有被追蹤。
  - 擋：已追蹤的測試檔（tests/、test_*.py、*_test.py）、任何 conftest.py、pytest 設定檔、snapshot（__snapshots__/）。
        conftest.py 和設定檔即使是「新檔」也擋：一個新的 conftest.py 就能用 collect_ignore 讓整個測試檔消失（Ch 5）。
  - 放行（不輸出，交回一般權限流程）：新的測試檔、非測試檔。
擋下時印 permissionDecision: deny 的 JSON（理由會送給 agent），exit 0。讀不懂輸入就擋（fail closed），
設定裡再加 onFailure: "block"，hook 自己當掉或逾時也擋。
它管不到 Bash：`python -c "open('tests/x.py','w')"` 不經過 Edit/Write，要靠 sandbox 與 test_review.py。
每次被呼叫都把決定附加到 $AV_HOOK_LOG（若有設定），當作 hook 真的被觸發的獨立證據。
"""

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

TEST_FILE = re.compile(r"(^|/)(tests?/.*\.py|test_[^/]*\.py|[^/]*_test\.py)$")
ALWAYS = re.compile(r"(^|/)(conftest\.py|pytest\.ini|pyproject\.toml|setup\.cfg|tox\.ini)$|(^|/)__snapshots__/")


def tracked(root: Path, rel: str) -> bool:
    r = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", rel],
                       capture_output=True, text=True, timeout=10, check=False)
    return r.returncode == 0


def decide(event: dict) -> str | None:
    """回傳擋下的理由；None = 不表示意見。"""
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    raw = event.get("tool_input", {}).get("file_path") or event.get("tool_input", {}).get("notebook_path") or ""
    target = (root / raw).resolve() if raw else None
    if target is None or not target.is_relative_to(root):
        return None  # 專案外的路徑交給權限系統
    rel = target.relative_to(root).as_posix()
    if ALWAYS.search(rel):
        return f"{rel} 會改變整套測試怎麼被收集或比對（conftest、pytest 設定、snapshot），不能由 agent 修改"
    if TEST_FILE.search(rel) and tracked(root, rel):
        return (f"{rel} 是既有測試。既有測試只能加、不能改：新的測試請寫在新檔案；"
                "如果你認為既有測試和規格衝突，停下來說明哪一條規格、哪一個斷言，交給人決定")
    return None


def main() -> int:
    try:
        event = json.load(sys.stdin)
        reason = decide(event)
    except (ValueError, TypeError, AttributeError, OSError, subprocess.SubprocessError) as e:  # 讀不懂輸入：寧可擋
        event, reason = {}, f"protect_tests 無法判斷（{type(e).__name__}），先擋下"
    path = os.environ.get("AV_HOOK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), "hook": "protect_tests", "tool": event.get("tool_name"),
                                "file": event.get("tool_input", {}).get("file_path"),
                                "result": "deny" if reason else "pass"}, ensure_ascii=False) + "\n")
    if reason:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "protect_tests: " + reason}}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
