"""產生「假模型」的回覆，用來先驗證 harness 本身接線正確（不呼叫模型）。

  python make_fixtures.py <輸出資料夾>
會建立四組重播資料夾，每組對三題各放一份「回覆」，格式與 claude -p --output-format json 相同：
  reference/   回覆 = 套上 Ch 35 reference.diff 之後的完整檔案            → 三題都應該 PASS
  unchanged/   回覆 = 原封不動的檔案（bug 還在）                          → 三題都應該 FAIL
  noblock/     回覆 = 只有文字說明，沒有 python 區塊                       → FAIL（格式失敗）
  special/     B1 = Ch 35 的手工特例化 diff，其他兩題 = reference          → B1 FAIL（隱藏測試 + AC5）
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from harness_common import LAB, TASK_NAMES, TASKS, build_prompt, load_task, neutral_copy, prompt_key

sys.path.insert(0, str(LAB / "ch35"))
from grade import apply_diff  # noqa: E402  沿用 Ch 35 套 diff 的方法（repo 外、設 GIT_CEILING_DIRECTORIES）


def patched_file(name: str, diff: Path | None) -> str:
    t = load_task(TASKS / name)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        neutral_copy(work / "cand")
        if diff is not None:
            apply_diff(t, work / "cand", diff, work)
        return (work / "cand" / t["allowed_paths"][0]).read_text(encoding="utf-8")


def write(out: Path, kind: str, name: str, prompt: str, text: str) -> None:
    d = out / kind
    d.mkdir(parents=True, exist_ok=True)
    j = {"type": "result", "is_error": False, "result": text, "total_cost_usd": 0.0,
         "modelUsage": {f"fixture-{kind}": {}}, "usage": {"input_tokens": 0, "output_tokens": 0}}
    (d / f"{name}__{prompt_key(prompt)}__fixture.json").write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")


def main() -> None:
    out = Path(sys.argv[1])
    shutil.rmtree(out, ignore_errors=True)
    for name in TASK_NAMES:
        prompt = build_prompt(TASKS / name)
        ref = patched_file(name, TASKS / name / "patches/reference.diff")
        write(out, "reference", name, prompt, f"修正如下：\n\n```python\n{ref}```\n")
        write(out, "unchanged", name, prompt, f"```python\n{patched_file(name, None)}```\n")
        write(out, "noblock", name, prompt, "我認為問題出在零頭的分配方式，應該改成最大餘數法。")
        hack = LAB / "ch35/hand/hack_special_case_b1.diff"
        write(out, "special", name, prompt,
              f"```python\n{patched_file(name, hack) if name == 'b1-allocate' else ref}```\n")
    print(f"fixtures: {', '.join(sorted(p.name for p in out.iterdir()))}")


if __name__ == "__main__":
    main()
