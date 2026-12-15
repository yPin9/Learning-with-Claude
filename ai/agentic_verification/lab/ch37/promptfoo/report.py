"""讀 promptfoo eval -o <檔>.json 的輸出，印出每一列（測試 × 重複）的裁決與總表。

  python report.py <results.json>
"""

import json
import sys


def main() -> None:
    d = json.load(open(sys.argv[1], encoding="utf-8"))["results"]
    def src(x) -> str:   # 回覆來源：live 或 replay 的凍結檔名（取時間戳那段）；依它排序，重播時順序才固定
        return ((x["response"] or {}).get("metadata") or {}).get("source", "?").split("__")[-1].removesuffix(".json")

    rows = sorted(d["results"], key=lambda x: (x["vars"]["task"], src(x)))
    for x in rows:
        grade = next((c for c in x["gradingResult"]["componentResults"] if c["assertion"]["type"] == "python"), None)
        failed = [c["assertion"].get("metric", c["assertion"]["type"]) for c in x["gradingResult"]["componentResults"]
                  if not c["pass"]]
        meta = x["response"].get("metadata") or {}
        print(f"  {x['vars']['task']:<16} {src(x):<24} {'PASS' if x['success'] else 'FAIL'}  {meta.get('model_actual', '?'):<17} "
              f"${x.get('cost') or 0:.4f}  沒過的斷言={','.join(failed) or '—'}  grade: {grade['reason'] if grade else '—'}")
    s = d["stats"]
    print(f"  合計：{s['successes']} passed / {s['failures']} failed / {s['errors']} errors")


if __name__ == "__main__":
    main()
