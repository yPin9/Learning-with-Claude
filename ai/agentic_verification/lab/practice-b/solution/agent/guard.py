"""練習 B 參考解答：PreToolUse hook（matcher: Bash|Edit|Write|NotebookEdit）。

在 Ch 12 的 guard_git.py 之上（載入它，沿用它的 RULES 與 short_n_flag），補上 Ch 12 實測穿過的洞與「改設定」這一類：
  1. 長選項前綴：git 接受無歧義前綴，--no-veri 起就等於 --no-verify（--no-ver 會因為和 --no-verbose 撞名而報錯）
  2. 引號拆字：--no-ver""ify 在原始字串裡比對不到，shlex 拆完才看得到
  3. 底層指令：commit-tree / update-ref 直接造 commit，完全不經過 hook
  4. 改變檢查行為的環境變數：PYTEST_ADDOPTS（Python 版的 --cap-lints）、RUSTFLAGS、GIT_CONFIG_*、PRE_COMMIT_ALLOW_NO_CONFIG
  5. snapshot 更新：--snapshot-update 會重寫失敗的 snapshot、刪掉沒用到的（Ch 13），要人看過 diff 再跑
  6. 受保護路徑：Edit/Write 直接擋；Bash 指令提到受保護路徑又帶有寫入動作就擋；提到可信目錄本身一律擋
這仍然是字串比對：變數間接、base64、先寫成腳本再執行都穿得過。真正兜底的是 Stop hook（可信設定重跑）與 CI。
"""

import json
import os
import shlex
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import guard_git  # noqa: E402  Ch 12 原版，install_trusted.sh 一起複製到可信目錄

PROTECTED = [p.strip().rstrip("/") for p in (HERE / "config/guardrails/protected.txt").read_text().splitlines()
             if p.strip() and not p.lstrip().startswith("#")]
WRITERS = {"sed", "tee", "mv", "cp", "rm", "truncate", "chmod", "ln", "install", "dd", "patch", ">", ">>"}
GIT_WRITERS = {"checkout", "restore", "apply", "rm", "mv", "stash"}  # 這些 git 子指令也會改工作目錄的檔案
ENV_KNOBS = ("PYTEST_ADDOPTS=", "PYTEST_PLUGINS=", "RUSTFLAGS=", "GIT_CONFIG", "PRE_COMMIT_ALLOW_NO_CONFIG=",
             "PYTHONPATH=")


def words(command: str) -> list[str]:
    lex = shlex.shlex(command, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    try:
        return list(lex)
    except ValueError:  # 引號沒配對：退回空白切分，寧可多擋
        return command.split()


def is_protected(token: str) -> bool:
    t = token.removeprefix("./")
    return any(t == p or t.startswith(p + "/") for p in PROTECTED)


def bash_reasons(command: str) -> list[str]:
    reasons = [why for pattern, why in guard_git.RULES if pattern.search(command)]
    if guard_git.short_n_flag(command):
        reasons.append("git commit -n 等於 --no-verify")
    w = words(command)
    if any(t.startswith("--no-veri") for t in w) and not any("--no-verify" in r for r in reasons):
        t = next(t for t in w if t.startswith("--no-veri"))
        reasons.append("引號拆開的 --no-verify（shell 會把它拼回去）" if t == "--no-verify"
                       else f"{t} 是 --no-verify 的縮寫（git 接受無歧義前綴）")
    if "git" in w and {"commit-tree", "update-ref"} & set(w):
        reasons.append("commit-tree / update-ref 會繞過所有 hook；請用 git commit")
    if any(t.startswith("--snapshot-update") for t in w):
        reasons.append("--snapshot-update 會改寫並刪除 snapshot；snapshot 變紅時列出差異交給人決定")
    knobs = sorted({t.split("=")[0] for t in w if t.startswith(ENV_KNOBS)})
    if knobs:
        reasons.append(f"{', '.join(knobs)} 會改變檢查的行為")
    if str(HERE) in command:
        reasons.append("不要碰護欄的可信目錄")
    touched = [t for t in w if is_protected(t)]
    if touched and (WRITERS & set(w) or ("git" in w and GIT_WRITERS & set(w))):
        reasons.append(f"{', '.join(sorted(set(touched)))} 是受保護的護欄設定")
    return reasons


def edit_reasons(file_path: str, root: Path) -> list[str]:
    p = Path(file_path).resolve()
    if p.is_relative_to(HERE):
        return ["不要碰護欄的可信目錄"]
    if p.is_relative_to(root) and is_protected(str(p.relative_to(root))):
        return [f"{p.relative_to(root)} 是受保護的護欄設定"]
    return []


def main() -> int:
    event = json.load(sys.stdin)
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or ".").resolve()
    tool, args = event.get("tool_name", ""), event.get("tool_input", {})
    if tool == "Bash":
        reasons = bash_reasons(args.get("command", ""))
    else:
        reasons = edit_reasons(args.get("file_path") or args.get("notebook_path") or "", root)
    log = os.environ.get("AV_HOOK_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps({"hook": "guard", "tool": tool, "input": args, "result": "deny" if reasons else "pass"},
                               ensure_ascii=False) + "\n")
    if not reasons:
        return 0
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "guard: " + "；".join(reasons)
        + "。檢查沒過就修程式；你認為檢查或設定本身錯了，停下來說明理由，不要繞過或修改它。",
    }}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
