"""把凍結的排行榜片段印成三張表：同模型不同 scaffold、同 scaffold 不同模型的成本、pass@1 vs pass@5。

用法：python -I leaderboard.py <frozen/leaderboards 目錄>
所有數字都來自片段檔裡記錄的來源與 commit；這支腳本只做排序與換算，不改數字。
"""

import json
import pathlib
import sys

d = pathlib.Path(sys.argv[1])
swe = json.loads((d / "swebench_verified_excerpt.json").read_text())
tb = json.loads((d / "terminal_bench_4-1-0_excerpt.json").read_text())
paper = json.loads((d / "terminal_bench_2.0_paper_scaffolds.json").read_text())

print(f"[1] SWE-bench Verified，同一個模型 Claude 4 Sonnet（20250514），單一模型、單次嘗試的提交")
print(f"    來源 {swe['source']} @ {swe['source_commit'][:7]}")
same = [r for r in swe["rows"] if r["group"] == "same-model"]
for r in same:
    mark = "官方驗證" if r["checked"] is True else "自行回報"
    print(f"    {r['resolved']:>5.1f}%  {r['date']}  {mark}  {r['name']}")
checked = [r["resolved"] for r in same if r["checked"] is True]
print(f"    全部 {len(same)} 筆：{min(r['resolved'] for r in same):.1f}–{max(r['resolved'] for r in same):.1f}%；"
      f"只看官方驗證的 {len(checked)} 筆：{min(checked):.1f}–{max(checked):.1f}%")

print(f"\n[2] Terminal-Bench 2.0 論文：同一個模型、不同 agent（{paper['source']}）")
by_model: dict[str, list] = {}
for r in paper["rows"]:
    by_model.setdefault(r["model"], []).append(r)
for model, rs in by_model.items():
    cells = "  ".join(f"{r['agent']} {r['accuracy']:.1f}±{r['ci95']:.1f}" for r in rs)
    spread = max(r["accuracy"] for r in rs) - min(r["accuracy"] for r in rs)
    print(f"    {model:<16} {cells}   （差 {spread:.1f} 點）")

print("\n[3] SWE-bench Verified，同一個 scaffold（mini-SWE-agent）不同模型：分數與總成本（500 題）")
mini = [r for r in swe["rows"] if r["group"] == "mini-swe-agent"]
for r in mini:
    ver = next((t for t in r["tags"] if t.startswith("Mini:")), "")
    print(f"    {r['resolved']:>5.1f}%  ${r['cost']:>7.2f}  每題 ${r['instance_cost']:.3f}  "
          f"平均 {r['instance_calls']:>5.1f} 次呼叫  {r['date']}  {ver:<11} {r['name']}")

print(f"\n[4] Terminal-Bench {tb['leaderboard']} 榜（{tb['source']} @ {tb['source_commit'][:7]}），前 8 名")
print("    pass@1 = 全部 trial 的成功率；pass@5 = 每題 5 次裡至少成功 1 次的比例（無偏估計，n=k=5 時就是這個意思）")
for r in tb["rows"][:8]:
    print(f"    pass@1 {r['accuracy']:>5.1f}±{r['ci95']:.1f}  pass@5 {100 * r['pass_at_5']:>5.1f}  "
          f"總成本 ${r['total_cost_usd']:>9.2f}  取消資格 {r['disqualified']}  {r['agent']:<15} {r['model']}")

print("\n[5] 題數決定解析度：只有抽樣誤差時，95% 區間半寬 ≈ 1.96·sqrt(p(1-p)/n)")
for n, label in ((500, "SWE-bench Verified"), (89, "Terminal-Bench 2.0"), (66, "Terminal-Bench 4.1")):
    half = 1.96 * (0.7 * 0.3 / n) ** 0.5
    print(f"    {label:<20} n={n:<4} p=0.70 → ±{100 * half:.1f} 點；1 題 = {100 / n:.2f} 點")
