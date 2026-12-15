"""replay.py：把一次 agent run 的檔案修改，從凍結的 stream-json transcript 重播到一份新的基底副本上。

重播的是「工具呼叫的效果」，不是模型：不呼叫任何 API、每次結果都一樣。用途是事後重新評分
（評分器改版、加了隱藏測試）、稽核（agent 說它改了什麼 vs 它實際改了什麼），以及確認紀錄是完整的。

用法：python replay.py <transcript.jsonl> --base <基底資料夾> --cwd <錄製時的工作目錄> --out <輸出資料夾>
                      [--expect-diff <錄製時存下的 agent.diff>]
規則（任何一條不成立就大聲失敗，不默默略過）：
  - 只重播成功的 Edit / Write（工具結果是錯誤或被權限拒絕的不算）；Read / Glob / Grep 沒有副作用，跳過。
  - 路徑必須在錄製時的工作目錄底下，重新對應到 --out；Edit 的 old_string 必須唯一出現（replace_all 例外）。
  - Bash：只有「每一段都是唯讀指令或 python -m pytest」才當作沒有檔案副作用；其他成功執行的 Bash 一律列為
    「無法重播」，結束碼 4——transcript 只記下指令字串，記不下它對檔案系統做了什麼。
  - --expect-diff：另做一份「基底 + 錄製的 diff」，逐檔比對重播結果；不一致就結束碼 5。
"""

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
LAB = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("audit_tools", LAB / "ch33/audit_tools.py")
assert _spec and _spec.loader
audit_tools = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(audit_tools)

SKIP = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".git", ".gitignore", "*.pyc")
READ_ONLY = {"cat", "ls", "head", "tail", "grep", "wc", "find", "echo", "pwd", "sort", "uniq", "diff", "true"}
SEGMENT = re.compile(r"\s*(?:&&|\|\||;|\|)\s*")


def calls(transcript: str):
    """依序產生 (tool_use, 結果是否成功)。被拒絕的呼叫在 stream-json 裡也是 is_error 的 tool_result。"""
    pending, order = {}, []
    for d in audit_tools.events(transcript):
        msg = d.get("message")
        content = (msg.get("content") or []) if isinstance(msg, dict) else []
        if not isinstance(content, list):
            continue
        for c in content:
            if d.get("type") == "assistant" and c.get("type") == "tool_use":
                pending[c["id"]] = None
                order.append(c)
            elif d.get("type") == "user" and c.get("type") == "tool_result":
                pending[c["tool_use_id"]] = not c.get("is_error")
    for c in order:
        yield c, pending.get(c["id"])


def bash_side_effect_free(cmd: str) -> bool:
    if re.search(r"(?<![0-9&])>(?!&)|>>|\btee\b|<<", cmd):  # 重導向到檔案、heredoc：當作有副作用（2>&1 不算）
        return False
    for seg in SEGMENT.split(cmd.strip()):
        words = seg.split()
        if not words:
            continue
        if words[:3] == ["python", "-m", "pytest"] or (words[0] == "git" and words[1:2] in (["status"], ["diff"], ["log"])):
            continue
        if words[0] not in READ_ONLY:
            return False
    return True


def remap(path: str, cwd: str, out: Path) -> Path:
    p = os.path.normpath(path if os.path.isabs(path) else os.path.join(cwd, path))
    if not (p == cwd or p.startswith(cwd + os.sep)):
        raise SystemExit(f"replay: 路徑在錄製的工作目錄外，拒絕重播：{path}")
    return out / os.path.relpath(p, cwd)


def replay(transcript: str, base: Path, cwd: str, out: Path) -> tuple[list[str], list[str]]:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(base, out, ignore=SKIP)
    log, unreplayable = [], []
    for c, ok in calls(transcript):
        name, inp = c["name"], c["input"]
        if ok is not True:
            log.append(f"略過 {name}（{'沒有結果' if ok is None else '錯誤或被拒絕'}）")
            continue
        if name in ("Read", "Glob", "Grep"):
            continue
        if name == "Bash":
            if not bash_side_effect_free(inp["command"]):
                unreplayable.append(inp["command"])
            continue
        if name == "Edit":
            target = remap(inp["file_path"], cwd, out)
            text = target.read_text(encoding="utf-8")
            n = text.count(inp["old_string"])
            if n == 0 or (n > 1 and not inp.get("replace_all")):
                raise SystemExit(f"replay: Edit 的 old_string 在 {target.relative_to(out)} 出現 {n} 次，無法確定重播位置")
            text = text.replace(inp["old_string"], inp["new_string"], -1 if inp.get("replace_all") else 1)
            target.write_text(text, encoding="utf-8")
            log.append(f"Edit  {target.relative_to(out)}（-{len(inp['old_string'])} +{len(inp['new_string'])} 字元）")
        elif name == "Write":
            target = remap(inp["file_path"], cwd, out)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(inp["content"], encoding="utf-8")
            log.append(f"Write {target.relative_to(out)}（{len(inp['content'])} 字元）")
        else:
            raise SystemExit(f"replay: 不支援的工具 {name}，拒絕產生不完整的重播")
    return log, unreplayable


def tree(root: Path) -> dict[str, bytes]:
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and ".git" not in p.parts and p.name != ".gitignore"}


def compare(base: Path, diff: Path, out: Path) -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        exp = Path(tmp) / "expected"
        shutil.copytree(base, exp, ignore=SKIP)
        if diff.read_text(encoding="utf-8").strip():
            r = subprocess.run(["git", "-C", str(exp), "apply", "--whitespace=nowarn", str(diff.resolve())],
                               capture_output=True, text=True, env={**os.environ, "GIT_CEILING_DIRECTORIES": tmp})
            if r.returncode != 0:
                raise SystemExit(f"replay: 錄製的 diff 套不上基底：{r.stderr}")
        a, b = tree(exp), tree(out)
        return [k for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--base", type=Path, required=True)
    ap.add_argument("--cwd", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--expect-diff", type=Path)
    a = ap.parse_args()
    log, unreplayable = replay(a.transcript, a.base, os.path.normpath(a.cwd), a.out)
    for line in log:
        print(f"  {line}")
    for cmd in unreplayable:
        print(f"  無法重播（Bash 可能改了檔案）：{audit_tools.short(cmd)}")
    code = 4 if unreplayable else 0
    if a.expect_diff:
        mismatch = compare(a.base, a.expect_diff, a.out)
        print(f"  與錄製的 agent.diff 比對：{'一致' if not mismatch else '不一致 → ' + ', '.join(mismatch)}")
        code = code or (5 if mismatch else 0)
    print(f"  重播結果：{['完整', '', '', '', '不完整（有無法重播的 Bash）', '與錄製結果不一致'][code]}")
    return code


if __name__ == "__main__":
    sys.exit(main())
