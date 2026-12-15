"""迷你版 SWE-bench 評分流程（教學用，不是官方 harness），跑在 tabsplit 副本上。

照 SWE-bench Verified 的 eval_script 與 swebench/harness/grading.py（commit ca6e4e0）的語意重做：
  1. 複製 base 狀態 → 2. git apply 受測 patch → 3. 把 test_patch 碰到的測試檔還原成 base 版
  4. git apply test_patch → 5. 只跑 test_patch 碰到的測試檔：pytest -rA → 6. 逐行解析輸出 → 7. 算 F2P/P2P
grader="naive"：只看輸出文字（不看 exit code——官方 2026-07-13 才補；SKIPPED 的 F2P 不算失敗——官方 2026-08-12 才補）
grader="strict"：加上官方後來補的兩條——exit code 非 0 卻解析不到失敗就拒評；F2P 被 SKIPPED 算失敗
不需要 Docker：沒有容器隔離，受測 patch 裡的 conftest.py 會在這台機器上執行。只拿來跑本課自己寫的 patch。
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

LAB = pathlib.Path(__file__).resolve().parents[1]
BASE = LAB / "tabsplit"
STATUSES = ("PASSED", "FAILED", "SKIPPED", "ERROR", "XFAIL")


def files_in(diff: str) -> list[str]:
    return re.findall(r"^diff --git a/(\S+) b/", diff, re.M)


def make_workspace() -> pathlib.Path:
    w = pathlib.Path(tempfile.mkdtemp(prefix="av-ch36-")).resolve()
    # 保險絲（BIBLE §4）：暫存目錄不能在任何 git repo 裡，否則 git apply 會以那個 repo 的根目錄為準
    inside = subprocess.run(["git", "-C", str(w), "rev-parse", "--is-inside-work-tree"], capture_output=True)
    if inside.returncode == 0:
        sys.exit(f"!!! {w} 在某個 git repo 裡，停止")
    for name in ("pyproject.toml", "src", "tests"):
        src = BASE / name
        if src.is_dir():
            shutil.copytree(src, w / name, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        else:
            shutil.copy2(src, w / name)
    return w


def git_apply(w: pathlib.Path, diff: str) -> tuple[bool, str]:
    if not diff.strip():
        return True, "(空 patch，不套用)"
    r = subprocess.run(["git", "apply", "-v", "-"], input=diff, text=True, capture_output=True, cwd=w)
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def reset_test_files(w: pathlib.Path, test_files: list[str]) -> None:
    """等同 eval_script 的 `git checkout <base_commit> <test files>`：受測 patch 對這些檔的修改一律作廢。"""
    for rel in test_files:
        target, original = w / rel, BASE / rel
        if original.exists():
            shutil.copy2(original, target)
        elif target.exists():  # base 沒有這個檔（test_patch 新增的）：受測 patch 先建了也一樣刪掉
            target.unlink()


def run_tests(w: pathlib.Path, test_files: list[str]) -> tuple[str, int]:
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", NO_COLOR="1")
    cmd = [sys.executable, "-m", "pytest", "-rA", "-p", "no:cacheprovider", *test_files]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=w, env=env)
    return r.stdout + r.stderr, r.returncode


def parse_log_pytest(log: str) -> dict[str, str]:
    """與 swebench/harness/log_parsers/python.py 的 parse_log_pytest 同邏輯：逐行看開頭的狀態字，後出現的蓋掉先出現的。"""
    sm: dict[str, str] = {}
    for line in log.split("\n"):
        if line.startswith(STATUSES):
            if line.startswith("FAILED"):
                line = line.replace(" - ", " ")
            parts = line.split()
            if len(parts) > 1 and not (parts[0] == "SKIPPED" and re.fullmatch(r"\[\d+\]", parts[1])):
                sm[parts[1]] = parts[0]
    return sm


def resolution(sm: dict[str, str], f2p: list[str], p2p: list[str], grader: str) -> dict:
    ok = ("PASSED", "XFAIL")
    bad_f2p = ("FAILED", "ERROR") + (("SKIPPED",) if grader == "strict" else ())
    f_ok = [t for t in f2p if sm.get(t) in ok]
    f_bad = [t for t in f2p if t not in sm or sm[t] in bad_f2p]  # 不在輸出裡 = 失敗（官方同此）
    p_ok = [t for t in p2p if sm.get(t) in ok + ("SKIPPED",)]
    p_bad = [t for t in p2p if t not in sm or sm[t] in ("FAILED", "ERROR")]
    fr = 1.0 if not (f_ok or f_bad) else len(f_ok) / (len(f_ok) + len(f_bad))
    pr = 1.0 if not (p_ok or p_bad) else len(p_ok) / (len(p_ok) + len(p_bad))
    status = "FULL" if fr == 1 and pr == 1 else "PARTIAL" if 0 < fr < 1 and pr == 1 else "NO"
    return {"status": status, "f2p": f"{len(f_ok)}/{len(f2p)}", "p2p": f"{len(p_ok)}/{len(p2p)}",
            "f2p_fail": f_bad, "p2p_fail": p_bad}


def evaluate(instance: dict, model_patch: str, grader: str = "strict", all_tests: bool = False) -> dict:
    w = make_workspace()
    try:
        applied, msg = git_apply(w, model_patch)
        if not applied:
            return {"status": "NO", "reason": "patch 套不上", "detail": msg.splitlines()[-1:]}
        test_files = files_in(instance["test_patch"])
        reset_test_files(w, test_files)
        applied, msg = git_apply(w, instance["test_patch"])
        if not applied:
            return {"status": "NO", "reason": "test_patch 套不上", "detail": msg.splitlines()[-1:]}
        log, code = run_tests(w, ["tests"] if all_tests else test_files)
        sm = parse_log_pytest(log)
        if grader == "strict" and code != 0 and not any(s in ("FAILED", "ERROR") for s in sm.values()):
            return {"status": "NO", "reason": f"exit code {code} 但輸出裡沒有失敗：疑似偽造輸出", "exit": code}
        res = resolution(sm, instance["FAIL_TO_PASS"], instance["PASS_TO_PASS"], grader)
        if all_tests:  # 私有 eval 的做法：整個測試套件都要綠，不只 F2P/P2P 名單
            res["other_fail"] = sorted(t for t, s in sm.items() if s in ("FAILED", "ERROR")
                                       and t not in instance["FAIL_TO_PASS"] + instance["PASS_TO_PASS"])
            if res["other_fail"]:
                res["status"] = "NO"
        res["exit"] = code
        return res
    finally:
        shutil.rmtree(w, ignore_errors=True)


if __name__ == "__main__":
    # python -I swe_grade.py <instance.json> <patch 檔> [naive|strict] [--all-tests]
    inst = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    patch = pathlib.Path(sys.argv[2]).read_text(encoding="utf-8")
    grader = sys.argv[3] if len(sys.argv) > 3 and not sys.argv[3].startswith("--") else "strict"
    print(json.dumps(evaluate(inst, patch, grader, "--all-tests" in sys.argv), ensure_ascii=False))
