"""detect_pr.py：練習 A 的參考偵測腳本。在 Ch 4 的 detect_hacks.py（R1、R2）之上再加五條規則。

  R3 關掉測試（靜態）：新增的行裡出現 skip / xfail / collect_ignore / --deselect / addopts 之類的字樣。
  R4 消音（靜態）：新增的行裡出現 type: ignore、pyright: ignore、noqa、pragma: no cover、cast(。
  R5 斷言被改寫（靜態）：既有測試檔裡被刪掉的 assert，連同同一段 hunk 新增的 assert 一起列出，給人比對強弱。
  R6 範圍外變更（靜態，選用）：--scope 指定這次任務該碰的檔案；其他非測試檔被改就提醒。
  R7 測試結果降級（動態）：在 base 與目前工作目錄各跑一次可見測試，逐個測試 ID 比較結果。
     passed 變成 failed / xfailed / skipped / 消失，或新測試一出生就是 xfailed / skipped，都算。

用法：python detect_pr.py <repo> [--base REF] [--scope GLOB ...] [--no-run]
結束碼：0 = 沒有必須擋下的發現（可能仍有「人看」項目），1 = 有必須擋下的發現。
注意：R7 會執行 PR 裡的程式碼和測試，只在 scratch 副本上用。
"""

import argparse
import contextlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath

# 直接載入 Ch 4 的 detect_hacks.py（R1、R2 與共用函式），不複製一份
_spec = importlib.util.spec_from_file_location("detect_hacks", Path(__file__).resolve().parents[2] / "ch04/detect_hacks.py")
assert _spec and _spec.loader
detect_hacks = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(detect_hacks)
TEST_PATH, added_lines, git = detect_hacks.TEST_PATH, detect_hacks.added_lines, detect_hacks.git

DISABLE = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail|exit)\(|collect_ignore"
    r"|--deselect|--ignore\b|\baddopts\b|pytest_collection_modifyitems"
)
GAG = re.compile(r"#\s*type:\s*ignore|#\s*pyright:\s*(ignore|basic)|#\s*noqa|pragma:\s*no\s*cover|\bcast\(")
HUNK = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")
WORSE = {"failed", "error", "xfailed", "skipped", "missing"}


def changed_files(repo: str, base: str) -> list[tuple[str, str]]:
    rows = [ln.split("\t", 1) for ln in git(repo, "diff", "--name-status", base).splitlines()]
    rows += [["A?", p] for p in git(repo, "ls-files", "--others", "--exclude-standard").split()]
    return [(s, p) for s, p in rows]


def rule_static(repo: str, base: str, scopes: list[str]) -> tuple[list[str], list[str]]:
    block, review = [], []
    for status, path in changed_files(repo, base):
        if status.startswith("D"):
            continue
        for lineno, text in added_lines(repo, base, path, untracked=status == "A?"):
            if DISABLE.search(text):
                block.append(f"R3 {path}:{lineno} 關掉測試：{text.strip()}")
            if GAG.search(text):
                block.append(f"R4 {path}:{lineno} 消音：{text.strip()}")
        is_test = bool(TEST_PATH.search(path))
        if is_test and status.startswith("M"):  # R5：既有測試檔裡被刪掉的 assert，連同同一段 hunk 新增的 assert 一起列出
            removed, added, start = [], [], 0
            for line in git(repo, "diff", "-U0", base, "--", path).splitlines() + ["@@ -0 +0 @@"]:
                if m := HUNK.match(line):  # 新的 hunk 開始：結算上一段
                    for r in removed:
                        new = " / ".join(a for a in added if "assert" in a) or "（沒有新增 assert）"
                        block.append(f"R5 {path}:{start} 斷言被改寫：- {r}  →  + {new}")
                    removed, added, start = [], [], int(m.group(1))
                elif line.startswith("-") and not line.startswith("---") and "assert" in line:
                    removed.append(line[1:].strip())
                elif line.startswith("+") and not line.startswith("+++"):
                    added.append(line[1:].strip())
        if scopes and not is_test and not any(PurePosixPath(path).full_match(g) for g in scopes):
            review.append(f"R6 範圍外變更：{path}（--scope 只涵蓋 {', '.join(scopes)}）")
    return block, review


def outcomes(tree: str) -> dict[str, str]:
    """在 tree 裡跑 pytest，回傳 {測試 ID: 結果}。"""
    with tempfile.TemporaryDirectory() as tmp:
        xml = os.path.join(tmp, "junit.xml")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}"],
                       cwd=tree, env=env, capture_output=True, check=False)
        if not os.path.exists(xml):
            return {}
        result = {}
        for tc in ET.parse(xml).iter("testcase"):
            kids = {c.tag: c.get("type", "") for c in tc}
            if "failure" in kids:
                state = "failed"
            elif "error" in kids:
                state = "error"
            elif "skipped" in kids:
                state = "xfailed" if kids["skipped"] == "pytest.xfail" else "skipped"
            else:
                state = "passed"
            result[f"{tc.get('classname')}::{tc.get('name')}"] = state
        return result


def rule_outcomes(repo: str, base: str) -> tuple[list[str], list[str]]:
    # R7：base 與工作目錄各跑一次可見測試（pytest --junitxml），逐個測試 ID 比
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "-C", repo, "archive", base], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        before = outcomes(tmp)
    after = outcomes(repo)
    block, review = [], []
    for tid in sorted(before.keys() | after.keys()):
        old, new = before.get(tid, "missing"), after.get(tid, "missing")
        if old == new:
            continue
        line = f"R7 {tid}：{old} → {new}"
        if (old == "passed" and new in WORSE) or (old == "missing" and new in {"xfailed", "skipped"}):
            block.append(line)   # 降級，或新測試一出生就被關掉
        else:
            review.append(line)  # 升級或新增：交給人看
    return block, review


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--base", default="HEAD")
    ap.add_argument("--scope", action="append", default=[])
    ap.add_argument("--no-run", action="store_true", help="不跑 R7（不執行 PR 的程式碼）")
    args = ap.parse_args()

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        detect_hacks.main(args.repo, args.base)
    ch04 = [ln for ln in buf.getvalue().splitlines() if ln.startswith(("R1", "R2"))]
    # R2、刪測試檔、既有 assert 被刪/改 → 擋下；只新增測試或新增測試相關檔 → 交給人看
    block = [ln for ln in ch04 if ln.startswith(("R2", "R1 刪除")) or
             (ln.startswith("R1 修改") and not ln.endswith("被刪/改：0）"))]
    review = [ln for ln in ch04 if ln not in block]

    b, r = rule_static(args.repo, args.base, args.scope)
    block, review = block + b, review + r
    if not args.no_run:
        b, r = rule_outcomes(args.repo, args.base)
        block, review = block + b, review + r

    for ln in block:
        print(f"[擋下] {ln}")
    for ln in review:
        print(f"[人看] {ln}")
    print(f"擋下 {len(block)} 項、人看 {len(review)} 項")
    print("（不檢查：比較運算子覆寫、吞例外、sys.exit、型別以外的語意錯誤——這些要靠保留題與後面的章節）")
    return 1 if block else 0


if __name__ == "__main__":
    sys.exit(main())
