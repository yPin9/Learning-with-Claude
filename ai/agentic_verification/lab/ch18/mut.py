"""Ch 18 共用工具：讀 mutmut 的倖存者、把單一 mutant 套進一份原始碼副本、只跑一個測試檔並分類結果。

不經過 mutmut 的 trampoline，而是把 `mutmut show` 的那一行替換直接寫進副本：
這樣「殺死 mutant」的判定不依賴 mutmut 的 stats/快取，讀者也看得到被跑的是哪份程式碼。
`python mut.py calibrate <專案>` 會先確認這個做法和 mutmut 的判決一致。
"""

import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

IGNORE = shutil.ignore_patterns("mutants", "__pycache__", ".pytest_cache", ".hypothesis", ".ruff_cache")
TIMEOUT_S = 5  # 單一測試檔的時限；mutmut 在這台機器上的時限約 (估計時間 + 1 s) × 15，我們用固定值


def mutmut(proj: Path, *args: str) -> str:
    r = subprocess.run(["mutmut", *args], cwd=proj, capture_output=True, text=True)
    return r.stdout + r.stderr


def verdicts(proj: Path, modules: tuple[str, ...] = ("settle", "allocate")) -> dict[str, str]:
    """mutmut results --all true 的輸出 → {mutant 名稱: 狀態}，只留指定模組。"""
    out = {}
    for line in mutmut(proj, "results", "--all", "true").splitlines():
        m = re.match(r"\s*(tabsplit\.(\w+)\.\S+): (.+)$", line)
        if m and m.group(2) in modules:
            out[m.group(1)] = m.group(3).strip()
    return out


def mutation(proj: Path, name: str) -> tuple[str, str, str]:
    """回傳 (相對檔案路徑, 原始那一行, mutant 那一行)。本章的倖存者都是單行替換。"""
    text = mutmut(proj, "show", name)
    path = re.search(r"^--- (\S+)", text, re.M).group(1)
    minus = [l[1:] for l in text.splitlines() if l.startswith("-") and not l.startswith("---")]
    plus = [l[1:] for l in text.splitlines() if l.startswith("+") and not l.startswith("+++")]
    assert len(minus) == len(plus) == 1, f"{name} 不是單行替換"
    return path, minus[0], plus[0]


def copy_with(proj: Path, dest: Path, mut: tuple[str, str, str] | None) -> Path:
    shutil.copytree(proj, dest, ignore=IGNORE)
    if mut:
        path, old, new = mut
        f = dest / path
        src = f.read_text()
        assert src.count(old + "\n") == 1, f"{path}: 找不到唯一的 {old!r}"
        f.write_text(src.replace(old + "\n", new + "\n"))
    return dest


def run_on(proj: Path, mut: tuple[str, str, str] | None, test: str, hashseed: int = 0, select: str = "") -> dict:
    """在 proj 的副本（可選擇套上一個 mutant）裡只跑一個測試檔，用 junit XML 數每種結果。

    test 以 "tests/" 開頭時視為副本裡既有的測試檔；否則是測試原始碼，寫成 tests/test_candidate.py。
    select 是測試函式名稱時只跑那一個（pytest 的 node id）。
    不只看 exit code：xfail/skip 也會讓 pytest 回 0，這裡把它們另外分類。
    回傳 outcome（整個檔案）與 cases（每個測試案例：pass / fail / error / skip/xfail）。
    """
    with tempfile.TemporaryDirectory() as tmp:
        work = copy_with(proj, Path(tmp) / "p", mut)
        if test.startswith("tests/"):
            target = work / test
        else:
            target = work / "tests" / "test_candidate.py"
            target.write_text(test)
        xml = Path(tmp) / "r.xml"
        env = dict(os.environ, PYTHONHASHSEED=str(hashseed), PYTHONDONTWRITEBYTECODE="1")
        env.pop("MUTANT_UNDER_TEST", None)
        node = f"{target}::{select}" if select else str(target)
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}", node]
        try:
            r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"outcome": "timeout"}
        if not xml.exists():
            return {"outcome": "error", "rc": r.returncode}
        suite = ET.parse(xml).getroot().find("testsuite")
        c = {k: int(suite.get(k, 0)) for k in ("tests", "failures", "errors", "skipped")}
        c["xfailed"] = sum(1 for s in suite.iter("skipped") if (s.get("type") or "") == "pytest.xfail")
        if c["tests"] == 0 or c["errors"]:
            c["outcome"] = "error"
        elif c["failures"]:
            c["outcome"] = "fail"
        elif c["skipped"]:
            c["outcome"] = "skip/xfail"   # exit 0，但有測試沒真的跑完：不算通過
        else:
            c["outcome"] = "pass"
        c["cases"] = {}
        for tc in suite.iter("testcase"):
            kinds = {child.tag for child in tc}
            c["cases"][tc.get("name")] = ("fail" if "failure" in kinds else "error" if "error" in kinds
                                          else "skip/xfail" if "skipped" in kinds else "pass")
        return c


def keep_only(src: str, keep: set[str]) -> str:
    """刪掉沒被留下的 test_ 函式（含類別裡的方法），其他（import、helper）原樣保留。"""
    tree = ast.parse(src)
    lines = src.splitlines(keepends=True)
    drop = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test") \
                and node.name not in keep:
            start = min([d.lineno for d in node.decorator_list] + [node.lineno])
            drop.append((start, node.end_lineno))
    for a, b in sorted(drop, reverse=True):
        del lines[a - 1:b]
    return "".join(lines)


def calibrate(proj: Path) -> None:
    """用原本的測試檔跑每個 settle/allocate mutant，和 mutmut 的判決比對。"""
    v = verdicts(proj)
    agree = disagree = 0
    for name, status in sorted(v.items()):
        module = name.split(".")[1]
        r = run_on(proj, mutation(proj, name), f"tests/test_{module}.py")
        mine = {"fail": "killed", "timeout": "timeout", "pass": "survived"}.get(r["outcome"], r["outcome"])
        ok = mine == status or {mine, status} == {"killed", "timeout"}
        agree += ok
        disagree += not ok
        if not ok:
            print(f"  DISAGREE {name}: mutmut={status} ours={mine}")
    print(f"calibrate: {agree} agree, {disagree} disagree (timeout 與 killed 視為同一類：都算 detected)")


if __name__ == "__main__":
    if sys.argv[1] == "calibrate":
        calibrate(Path(sys.argv[2]).resolve())
