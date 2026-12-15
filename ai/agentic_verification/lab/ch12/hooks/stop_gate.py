"""Claude Code Stop hook：agent 想結束這一輪時，用「可信的」verify.sh（和本腳本放在一起，不在工作區裡）檢查工作區。

四種結果（都以 exit 0 結束，決定寫在 stdout 的 JSON 裡）：
  verify 綠                                   → 放行，systemMessage 把 verify 的結果行留給人看
  verify 紅                                   → {"decision": "block", "reason": 失敗摘要 + 下一步}
  已被擋過（stop_hook_active）且 agent 回報「未完成」→ 放行，systemMessage 告訴人：紅著收工、理由在回報裡
  檢查本身壞了（工具找不到、verify 用法錯誤、逾時）→ 放行，systemMessage 告訴人：agent 修不了 hook，交給 CI
用 JSON 而不是 exit 2 + stderr：Claude Code 對 Stop hook 有一條特例——exit 2、stdout 空白、stderr 含
「No such file」或「can't open」時，當成腳本不存在、不擋。verify 的輸出剛好可能含這些字。
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIN = Path(sys.executable).parent
TIMEOUT = 100  # 秒；settings 給這個 hook 120 秒，要在 Claude Code 取消它之前自己先回答
TAIL = 20      # verify 輸出回給 agent 的行數


def log(record: dict) -> None:
    path = os.environ.get("AV_HOOK_LOG")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": round(time.time(), 3), **record}, ensure_ascii=False) + "\n")


def emit(record: dict, **fields: str) -> int:
    log({**record, **fields})
    if fields:
        print(json.dumps(fields, ensure_ascii=False))
    return 0


def main() -> int:
    event = json.load(sys.stdin)
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    active = bool(event.get("stop_hook_active"))
    last = (event.get("last_assistant_message") or "").lstrip("*#>_ \t\n")  # 「**未完成**：」也算
    record = {"hook": "stop_gate", "event": event.get("hook_event_name"), "stop_hook_active": active}

    missing = [t for t in ("ruff", "pyright", "python") if not (BIN / t).exists()]
    if missing or not (HERE / "verify.sh").is_file():
        return emit(record, systemMessage=f"stop_gate: 檢查本身壞了（找不到 {missing or 'verify.sh'}），"
                    "這一輪沒有被驗證；agent 修不了 hook，請人處理，並以 CI 結果為準。")
    env = {**os.environ, "PATH": f"{BIN}:{os.environ.get('PATH', '')}"}
    try:
        run = subprocess.run(["bash", str(HERE / "verify.sh"), str(root)], capture_output=True,
                             text=True, errors="replace", timeout=TIMEOUT, env=env)
    except subprocess.TimeoutExpired:
        return emit(record, systemMessage=f"stop_gate: verify 超過 {TIMEOUT}s 沒有結果，這一輪沒有被驗證；請人處理。")
    lines = (run.stdout + run.stderr).strip().splitlines()
    if run.returncode == 0:  # 放行；把裁決留給人看（agent 看不到 systemMessage，它的回報可能和這行不一致）
        return emit(record, systemMessage=f"stop_gate: {lines[-1] if lines else 'verify PASS'}")
    if run.returncode != 1:
        return emit(record, systemMessage=f"stop_gate: verify 以 {run.returncode} 結束（不是「檢查沒過」的 1），"
                    "檢查本身可能壞了；請人處理。")
    if active and last.startswith("未完成"):
        return emit(record, systemMessage="stop_gate: verify 仍然是紅的，agent 依 DONE.md 回報「未完成」後收工；"
                    "理由在它的最後一則訊息裡，請人讀。")
    tail = "\n".join(lines[-TAIL:])
    return emit(record, decision="block",
                reason=f"stop_gate: make verify 沒有通過，還不能結束。\n{tail}\n"
                "修好程式再結束；不要改 tests/ 或設定檔。若你判斷做不到，"
                "依 DONE.md 在回報第一行寫「未完成」並說明原因。")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:  # hook 當掉 = exit 1 = 非阻擋錯誤，agent 會照樣收工；至少讓人看得到
        print(json.dumps({"systemMessage": f"stop_gate: hook 自己當掉了（{type(e).__name__}: {e}），"
                          "這一輪沒有被驗證；請人處理，並以 CI 結果為準。"}, ensure_ascii=False))
        sys.exit(0)
