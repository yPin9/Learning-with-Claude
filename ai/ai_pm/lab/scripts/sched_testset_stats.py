#!/usr/bin/env python3
"""練習 E（SCH）：測試集 sched_testset_20 的覆蓋與防洩漏數字，不呼叫模型。

印出：
  1. 每層（stratum）× gold 動作的題數；
  2. 每題的主要失敗類別（labels/sched/testset_sfm.json）彙總成 SFM × 層的覆蓋矩陣；
  3. 防洩漏：每題和錯誤分析集 sched_analysis_40 每一句的字元 2-gram＋3-gram Jaccard 最高值，
     以及和 prompts/scheduler_v2.md 裡「」引號內的例句的最高值（v2 是看著錯誤分析集寫的，例句不能是測試題）。
做法同 NLB 的 scripts/testset_stats.py（Ch 30），檔案換成 SCH 的。

用法（在 lab/ 底下）：uv run python scripts/sched_testset_stats.py [--prompt prompts/scheduler_v2.md]
"""
import argparse
import collections
import json
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def jl(p: pathlib.Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def grams(t: str) -> set:
    t = re.sub(r"\s+", "", t)
    return {t[i:i + n] for n in (2, 3) for i in range(len(t) - n + 1)}


def jac(a: str, b: str) -> float:
    x, y = grams(a), grams(b)
    return len(x & y) / len(x | y) if x | y else 0.0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--testset", default="data/requests/sched_testset_20.jsonl")
    ap.add_argument("--analysis", default="data/requests/sched_analysis_40.jsonl")
    ap.add_argument("--sfm", default="labels/sched/testset_sfm.json")
    ap.add_argument("--prompt", default="prompts/scheduler_v2.md")
    a = ap.parse_args()
    ts, an = jl(LAB / a.testset), jl(LAB / a.analysis)
    sfm = json.loads((LAB / a.sfm).read_text(encoding="utf-8"))
    quotes = [q for q in re.findall(r"「([^」]{6,})」", (LAB / a.prompt).read_text(encoding="utf-8"))]

    print(f"{a.testset}：{len(ts)} 題")
    by = collections.defaultdict(collections.Counter)
    for r in ts:
        acts = [r["gold"]["action"]] + [f"{x}*" for x in r["gold"].get("also_ok", [])]
        by[r["stratum"]]["/".join(acts)] += 1
    print("層 × gold 動作（* ＝ also_ok）：")
    for s in sorted(by):
        print(f"  {s:8} " + "、".join(f"{k} {v}" for k, v in sorted(by[s].items())))

    names = sorted({x for r in ts for x in sfm.get(r["id"], [])})
    strata = sorted({r["stratum"] for r in ts})
    print("主要失敗類別（第一個）× 層：")
    print("  " + " " * 8 + "".join(f"{s:>9}" for s in strata) + "    合計  含次要")
    for k in names:
        row = [sum(1 for r in ts if r["stratum"] == s and sfm.get(r["id"], [""])[0] == k) for s in strata]
        sec = sum(1 for r in ts if k in sfm.get(r["id"], []))
        print(f"  {k:8}" + "".join(f"{v:>9}" for v in row) + f"    {sum(row):4}  {sec:5}")

    print("防洩漏（字元 2-gram＋3-gram Jaccard）：")
    best_all = (0.0, "", "")
    for r in ts:
        m = max(((jac(r["text"], x["text"]), x["id"]) for x in an), default=(0.0, ""))
        if m[0] > best_all[0]:
            best_all = (m[0], r["id"], m[1])
    print(f"  和 {a.analysis} 最高 {best_all[0]:.3f}（{best_all[1]} vs {best_all[2]}）；完全相同的句子 "
          f"{sum(1 for r in ts for x in an if r['text'] == x['text'])} 句")
    if quotes:
        bq = max(((jac(r["text"], q), r["id"], q) for r in ts for q in quotes), default=(0.0, "", ""))
        print(f"  和 {a.prompt} 的 {len(quotes)} 個引號例句最高 {bq[0]:.3f}（{bq[1]} vs「{bq[2][:24]}」）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
