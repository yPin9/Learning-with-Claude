#!/usr/bin/env python3
"""每次成功任務成本：從凍結的 run（results.jsonl + grades.jsonl）算出每次嘗試與每次成功的成本。

  每次成功任務成本 =（模型成本總和 + 人工覆核成本 × 需要覆核的次數）÷ 成功次數

用法（在 lab/ 底下，先對 run 跑過 grade.py）：
  uv run python scripts/cost.py runs/cost_v0_haiku runs/cost_v0_sonnet --review-usd 0.5 --review-on fail
參數：
  --review-usd  每次人工覆核的成本（美元，假設值；例如 PM 或客服花 2 分鐘、時薪 15 美元 ≈ 0.5）
  --review-on   哪些情況要人工覆核：fail（評分不通過的）、all（每一筆）、none
注意：cost_usd 是 claude -p 回報的 total_cost_usd，依官方價目換算的等值金額（costBasis: list）；
claude -p 的結構化輸出多一次工具往返（num_turns=2），正式產品直接打 Messages API 會再便宜一點。
"""
import argparse
import json
import pathlib
import statistics
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def load(run: pathlib.Path):
    res = [json.loads(l) for l in (run / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    grades = {(g["id"], g["rep"]): g for g in
              (json.loads(l) for l in (run / "grades.jsonl").read_text(encoding="utf-8").splitlines() if l.strip())}
    return res, grades


def pct(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def analyse(run_rel: str, review_usd: float, review_on: str) -> dict:
    run = LAB / run_rel
    res, grades = load(run)
    n = len(res)
    model_cost = sum(r["cost_usd"] or 0 for r in res)
    success = sum(1 for r in res if grades[(r["id"], r["rep"])]["det_pass"])
    fails = n - success
    n_review = {"fail": fails, "all": n, "none": 0}[review_on]
    total = model_cost + review_usd * n_review
    dur = [r["duration_ms"] for r in res if r.get("duration_ms")]
    model = json.loads((run / "MANIFEST.json").read_text(encoding="utf-8"))["model"]
    return {
        "run": run_rel, "model": model, "n": n, "success": success, "success_rate": success / n if n else 0,
        "model_cost_usd": model_cost, "cost_per_attempt_usd": model_cost / n if n else 0,
        "model_cost_per_success_usd": model_cost / success if success else float("inf"),
        "review_usd_each": review_usd, "n_review": n_review,
        "total_cost_per_success_usd": total / success if success else float("inf"),
        "avg_input_tokens": statistics.mean(r["input_tokens"] for r in res),
        "avg_output_tokens": statistics.mean(r["output_tokens"] or 0 for r in res),
        "p50_ms": pct(dur, 0.5), "p95_ms": pct(dur, 0.95),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--review-usd", type=float, default=0.0)
    ap.add_argument("--review-on", choices=["fail", "all", "none"], default="fail")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rows = [analyse(r, a.review_usd, a.review_on) for r in a.runs]
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print(f"review: ${a.review_usd:.2f} each, on {a.review_on}")
    print(f"{'run':28} {'model':18} {'succ':>7} {'$/attempt':>10} {'$/success(model)':>17} {'$/success(+review)':>19} {'in_tok':>7} {'out_tok':>7} {'p50s':>5} {'p95s':>5}")
    for x in rows:
        print(f"{x['run']:28} {x['model']:18} {x['success']:>3}/{x['n']:<3} {x['cost_per_attempt_usd']:>10.5f} "
              f"{x['model_cost_per_success_usd']:>17.5f} {x['total_cost_per_success_usd']:>19.4f} "
              f"{x['avg_input_tokens']:>7.0f} {x['avg_output_tokens']:>7.0f} {x['p50_ms']/1000:>5.1f} {x['p95_ms']/1000:>5.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
