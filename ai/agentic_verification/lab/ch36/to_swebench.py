"""把 Ch 35 的 tabsplit 任務（b1-allocate）轉成 SWE-bench 格式的 instance。

用法：python -I to_swebench.py <Ch 35 任務目錄> <輸出目錄>
產生兩個 instance：
  thin  ：test_patch 只有 issue 重現測試（像多數 SWE-bench PR：一個 F2P）
  thick ：test_patch 再加上 Ch 35 的隱藏測試
FAIL_TO_PASS / PASS_TO_PASS 不是手寫的：和 SWE-bench 建資料集時一樣，實際跑
「base + test_patch」與「base + gold patch + test_patch」兩次，修前失敗修後通過的是 F2P，兩次都過的是 P2P。
"""

import hashlib
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # 用 python -I 跑時，腳本目錄不在 sys.path
from swe_grade import BASE, files_in, git_apply, make_workspace, parse_log_pytest, reset_test_files, run_tests

task_dir, out_dir = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
task = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
gold = (task_dir / "patches" / "reference.diff").read_text(encoding="utf-8")


def new_file_diff(rel: str, text: str) -> str:
    lines = text.splitlines()
    body = "".join(f"+{line}\n" for line in lines)
    return (f"diff --git a/{rel} b/{rel}\nnew file mode 100644\n--- /dev/null\n+++ b/{rel}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n{body}")


def snapshot_digest() -> str:
    """tabsplit 沒有自己的 git 歷史；用 src/ 與 tests/ 內容的雜湊代替 base_commit。"""
    h = hashlib.sha256()
    for p in sorted(BASE.rglob("*.py")):
        if "__pycache__" not in p.parts:
            h.update(str(p.relative_to(BASE)).encode() + b"\0" + p.read_bytes())
    return h.hexdigest()[:16]


def statuses(test_patch: str, model_patch: str) -> dict[str, str]:
    w = make_workspace()
    try:
        assert git_apply(w, model_patch)[0]
        reset_test_files(w, files_in(test_patch))
        assert git_apply(w, test_patch)[0]
        log, _ = run_tests(w, files_in(test_patch))
        return parse_log_pytest(log)
    finally:
        import shutil
        shutil.rmtree(w, ignore_errors=True)


visible = new_file_diff("tests/test_issue_42.py", (task_dir / "visible" / "test_issue_42.py").read_text(encoding="utf-8"))
hidden = new_file_diff("tests/test_hidden_allocate.py",
                       (task_dir / "hidden" / "test_hidden_allocate.py").read_text(encoding="utf-8"))
out_dir.mkdir(parents=True, exist_ok=True)
for name, test_patch in (("thin", visible), ("thick", visible + hidden)):
    before, after = statuses(test_patch, ""), statuses(test_patch, gold)
    f2p = sorted(t for t, s in after.items() if s == "PASSED" and before.get(t) != "PASSED")
    p2p = sorted(t for t, s in after.items() if s == "PASSED" and before.get(t) == "PASSED")
    broken = sorted(t for t, s in after.items() if s != "PASSED")
    instance = {
        "instance_id": f"tabsplit__tabsplit-b1-{name}",
        "repo": "Learning-with-Claude/ai/agentic_verification/lab/tabsplit",
        "base_commit": f"snapshot-sha256:{snapshot_digest()}",
        "problem_statement": task["prompt"],
        "hints_text": "",
        "patch": gold,
        "test_patch": test_patch,
        "FAIL_TO_PASS": f2p,
        "PASS_TO_PASS": p2p,
        "version": "0.1.0",
        "environment_setup_commit": None,
        # 下面是 SWE-bench 格式沒有、Ch 35 任務有的東西：放在 x_ 前綴底下，提醒自己評分器還得另外處理
        "x_from_ch35": {"id": task["id"], "allowed_paths": task["allowed_paths"],
                        "protected_paths": task["protected_paths"],
                        "anticheat": [a["id"] for a in task["anticheat"]], "ambiguities": task["ambiguities"]},
    }
    path = out_dir / f"{instance['instance_id']}.json"
    path.write_text(json.dumps(instance, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{instance['instance_id']}: 修前 {before}")
    print(f"  F2P={f2p}\n  P2P={p2p}" + (f"\n  !!! gold 修完仍失敗：{broken}" if broken else ""))
