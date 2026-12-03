#!/usr/bin/env python3
"""兩版本逐題比較：同一份測試集、每版重跑 k 次，列出每題各版的通過次數、穩定翻轉與雜訊。

一筆輸出「通過」＝ grade.py 的確定性檢查通過，且（若有 --judge-a/--judge-b）每條適用的評審判準都通過。
每題分類（k 次重跑）：
  improved   B 全部通過，A 最多通過 k//3 次（k=3 時：B 3/3 且 A ≤1/3）
  regressed  反過來
  both_pass  兩版都至少通過 k-1 次
  both_fail  兩版都最多通過 1 次
  noise      其他（結果在重跑之間搖擺，不能算成改善或退步）
另外輸出：McNemar 精確檢定（以每題多數決的通過與否配對）、通過率差的 bootstrap 95% 信賴區間（以題為單位重抽，固定 seed）。

用法（在 lab/ 底下，先對兩個 run 跑過 grade.py，judge 可省略）：
  uv run python scripts/compare.py --requests data/requests/testset_50.jsonl \
      --a runs/testset_v1 --b runs/testset_v2 [--judge-a runs/judge_on_testset_v1 --judge-b runs/judge_on_testset_v2]

練習 E（SCH，2026-12-03 追加；不加這兩個選項時行為不變）：
  --criteria SCR-J1,SCR-J2,SCR-J4   評審必須判到的判準（預設 CR-J1,CR-J3,CR-J5，NLB）
  --fm-file labels/sched/testset_sfm.json   每題主要失敗類別的對照（{id: [SFM-…]}）；--group fm 時用它，
                                     沒給就讀請求檔的 fm 欄（NLB 的 testset_50 有，SCH 的請求檔沒有）
"""
import argparse
import collections
import json
import math
import pathlib
import random
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


REQUIRED = ("CR-J1", "CR-J3", "CR-J5")


def passes(run: str, judge: str | None, required: tuple = REQUIRED) -> dict:
    """一筆通過＝確定性檢查通過，且（有評審時）三條 CR-J 都判了、都不是「適用且不通過」。
    2026-12-03 修正：評審出錯、缺這一筆、或缺某一條判準時，原本會被當成通過；現在一律算不通過，
    並印出警告（launch-gates.md 的 P-03 要求這種情況不該發生）。"""
    grades = {(g["id"], g["rep"]): g["det_pass"] for g in jl(LAB / run / "grades.jsonl")}
    if judge:
        seen = set()
        for x in jl(LAB / judge / "results.jsonl"):
            key = (x["id"], x.get("rep", 1))
            crit = (x.get("output") or {}).get("criteria") or []
            have = {c.get("id") for c in crit}
            seen.add(key)
            if key not in grades:
                continue
            if not x.get("ok", True) or any(r not in have for r in required):
                print(f"警告：{judge} 的 {key} 評審出錯或缺判準，算不通過", file=sys.stderr)
                grades[key] = False
            elif any(c.get("applies", True) and not c.get("pass") for c in crit):
                grades[key] = False
        for key in grades:
            if key not in seen:
                print(f"警告：{judge} 沒有判 {key}，算不通過", file=sys.stderr)
                grades[key] = False
    per = collections.defaultdict(list)
    for (i, _), ok in sorted(grades.items()):
        per[i].append(ok)
    return per


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", required=True)
    ap.add_argument("--a", required=True)
    ap.add_argument("--b", required=True)
    ap.add_argument("--judge-a")
    ap.add_argument("--judge-b")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--criteria", default=",".join(REQUIRED), help="評審必須判到的判準（逗號分隔）")
    ap.add_argument("--fm-file", default="", help="JSON {id: [主要失敗類別, ...]}；--group fm 時優先用它")
    ap.add_argument("--group", choices=["stratum", "fm"], default="stratum",
                    help="按什麼彙總：stratum（S1–S8，預設）或 fm（測試集每題的主要失敗類別，fm 欄的第一個）")
    a = ap.parse_args()
    reqs = {r["id"]: r for r in jl(LAB / a.requests)}
    req_c = tuple(a.criteria.split(","))
    pa, pb = passes(a.a, a.judge_a, req_c), passes(a.b, a.judge_b, req_c)
    fm_map = json.loads((LAB / a.fm_file).read_text(encoding="utf-8")) if a.fm_file else {}
    rows = []
    for i in reqs:
        xa, xb = pa.get(i, []), pb.get(i, [])
        k = max(len(xa), len(xb))
        na, nb = sum(xa), sum(xb)
        if nb == k and na <= k // 3:
            cls = "improved"
        elif na == k and nb <= k // 3:
            cls = "regressed"
        elif na >= k - 1 and nb >= k - 1:
            cls = "both_pass"
        elif na <= 1 and nb <= 1:
            cls = "both_fail"
        else:
            cls = "noise"
        fm = fm_map.get(i) or reqs[i].get("fm") or []
        fm = fm[0] if isinstance(fm, list) and fm else (fm or "—")
        cat = fm if a.group == "fm" else (reqs[i].get("category") or reqs[i].get("stratum", ""))
        rows.append({"id": i, "category": cat, "a": f"{na}/{len(xa)}", "b": f"{nb}/{len(xb)}", "class": cls,
                     "a_major": na * 2 > len(xa), "b_major": nb * 2 > len(xb), "a_rate": na / len(xa) if xa else 0,
                     "b_rate": nb / len(xb) if xb else 0})
    b_ = sum(1 for r in rows if r["a_major"] and not r["b_major"])
    c_ = sum(1 for r in rows if not r["a_major"] and r["b_major"])
    rng = random.Random(20261202)
    diffs = []
    for _ in range(4000):
        s = [rng.choice(rows) for _ in rows]
        diffs.append(sum(r["b_rate"] for r in s) / len(s) - sum(r["a_rate"] for r in s) / len(s))
    diffs.sort()
    def wilson(k, n, z=1.96):
        if not n:
            return (None, None)
        p = k / n
        d = 1 + z * z / n
        c = (p + z * z / (2 * n)) / d
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
        return (c - h, c + h)
    ka = sum(sum(pa.get(i, [])) for i in reqs); na_ = sum(len(pa.get(i, [])) for i in reqs)
    kb = sum(sum(pb.get(i, [])) for i in reqs); nb_ = sum(len(pb.get(i, [])) for i in reqs)
    summary = {
        "n_items": len(rows),
        "a_attempts": f"{ka}/{na_}", "b_attempts": f"{kb}/{nb_}",
        # 每一次嘗試當一個樣本的 Wilson 區間；同一題 3 次不獨立，這個區間偏窄，只當參考（題目層級的差距看 diff_ci95）
        "a_wilson95_attempt_level": wilson(ka, na_), "b_wilson95_attempt_level": wilson(kb, nb_),
        "a_pass_rate": sum(r["a_rate"] for r in rows) / len(rows),
        "b_pass_rate": sum(r["b_rate"] for r in rows) / len(rows),
        "classes": dict(collections.Counter(r["class"] for r in rows)),
        "mcnemar": {"a_only": b_, "b_only": c_, "p_value": mcnemar_exact(b_, c_)},
        "diff_ci95": (diffs[int(0.025 * len(diffs))], diffs[int(0.975 * len(diffs)) - 1]),
        "by_category": {},
    }
    by = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        by[r["category"]][r["class"]] += 1
        by[r["category"]]["a_sum"] += r["a_rate"]; by[r["category"]]["b_sum"] += r["b_rate"]; by[r["category"]]["n"] += 1
    for cat, c in sorted(by.items()):
        summary["by_category"][cat] = {"n": c["n"], "a_rate": c["a_sum"] / c["n"], "b_rate": c["b_sum"] / c["n"],
                                       **{k: v for k, v in c.items() if k not in ("a_sum", "b_sum", "n")}}
    if a.json:
        print(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1))
        return 0
    print(f"{'id':8} {'category':10} {'A':>5} {'B':>5}  class")
    for r in rows:
        print(f"{r['id']:8} {r['category']:10} {r['a']:>5} {r['b']:>5}  {r['class']}")
    s = summary
    print(f"\npass rate A {s['a_pass_rate']:.1%}  B {s['b_pass_rate']:.1%}  diff 95% CI [{s['diff_ci95'][0]:+.1%}, {s['diff_ci95'][1]:+.1%}]")
    wa, wb = s["a_wilson95_attempt_level"], s["b_wilson95_attempt_level"]
    if wa[0] is not None:
        print(f"attempts A {s['a_attempts']} (Wilson 95% [{wa[0]:.1%}, {wa[1]:.1%}])  B {s['b_attempts']} (Wilson 95% [{wb[0]:.1%}, {wb[1]:.1%}])  ※每次嘗試當獨立樣本，偏窄")
    print(f"classes: {s['classes']}")
    print(f"McNemar (majority pass): A only {b_}, B only {c_}, exact p = {s['mcnemar']['p_value']:.3f}")
    print(f"by {'fm (主要失敗類別)' if a.group == 'fm' else 'category'}:")
    for cat, c in s["by_category"].items():
        extra = ", ".join(f"{k} {v}" for k, v in c.items() if k not in ("n", "a_rate", "b_rate"))
        print(f"  {cat:10} n={c['n']:2}  A {c['a_rate']:.0%}  B {c['b_rate']:.0%}  ({extra})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
