"""Claude Code PostToolUse hook（matcher: Edit|Write）：agent 改完一個 .py 檔，立刻對那個檔案跑 ruff 和 pyright。

- 沒問題：exit 0，不輸出任何東西（agent 什麼都不會看到）。
- 有問題：exit 2，問題清單寫到 stderr。PostToolUse 擋不了已經發生的編輯；exit 2 的效果是把 stderr 送給 agent。
- 不是 .py、不在專案裡：exit 0。
每次被呼叫都把 stdin 的事件 JSON 附加到 $AV_HOOK_LOG（若有設定），當作 hook 真的被觸發的獨立證據。
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

BIN = Path(sys.executable).parent  # 用跑這支腳本的 venv 裡的 ruff / pyright，不靠 PATH
MAX_LINES = 12  # 回給 agent 的行數上限：夠它定位，又不會把 context 塞滿


def log(record: dict) -> None:
    path = os.environ.get("AV_HOOK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), **record}, ensure_ascii=False) + "\n")


def main() -> int:
    event = json.load(sys.stdin)
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    target = Path(event.get("tool_input", {}).get("file_path", ""))
    record = {"hook": "post_edit_check", "event": event.get("hook_event_name"),
              "tool": event.get("tool_name"), "file": str(target)}
    if target.suffix != ".py" or not target.is_file() or not target.resolve().is_relative_to(root):
        log({**record, "result": "skip"})
        return 0
    rel = str(target.resolve().relative_to(root))
    problems: list[str] = []
    ruff = subprocess.run([str(BIN / "ruff"), "check", "--no-cache", "--output-format", "concise", rel],
                          cwd=root, capture_output=True, text=True, timeout=30)
    if ruff.returncode != 0:
        problems += [line for line in ruff.stdout.splitlines() if line.startswith(rel)]
    pyright = subprocess.run([str(BIN / "pyright"), rel], cwd=root, capture_output=True, text=True, timeout=60)
    if pyright.returncode != 0:
        problems += [line.strip().replace(str(root) + "/", "") for line in pyright.stdout.splitlines()
                     if " - error" in line]
    log({**record, "result": "problems" if problems else "clean", "n": len(problems)})
    if not problems:
        return 0
    print(f"post_edit_check: {rel} 有 {len(problems)} 個問題（ruff / pyright），請修掉再繼續：", file=sys.stderr)
    print("\n".join(problems[:MAX_LINES]), file=sys.stderr)
    print("不要用 # noqa、# type: ignore 或改設定檔讓它閉嘴。", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
