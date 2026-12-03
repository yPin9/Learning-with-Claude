#!/usr/bin/env python3
"""列出評審和作者標註的分歧（逐筆、附雙方理由），並在「整筆」層級對照（Ch 31）。

calibrate.py 算每條判準的 TPR／TNR；這支腳本補兩件事：
  1. 逐筆分歧：每一筆分歧印出作者判定、評審判定與評審理由，讓人逐筆讀「誰對」。
  2. 整筆層級：一筆輸出「評審判準全過」＝三條 CR-J 都不是 fail。合併判準之後，同一個問題常被作者記在
     一條、評審記在另一條（例如拆單的建議，作者記 CR-J1，評審記 CR-J3）；逐條看是兩筆分歧，
     整筆看兩邊都說這筆不合格。這張表把兩種分歧分開。
  3. 評審理由用英文寫的條數（prompt 沒規定理由的語言）。
  4. --compare：兩個評審 run 在共同的筆上逐條判定不同的地方（例如 v1 與 v2 在 dev 上）。

用法（在 lab/ 底下）：
  uv run python scripts/judge_disagreements.py --labels labels/calib_pool_author_judged.jsonl \
      --judge runs/judge_v2_on_calib --split labels/split.json [--part dev|test] [--compare runs/judge_v1_on_calib]
"""
import argparse
import json
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def judge_rows(run: pathlib.Path) -> dict:
    out = {}
    for x in jl(run / "results.jsonl"):
        d = {}
        for c in ((x.get("output") or {}).get("criteria") or []):
            v = "na" if not c.get("applies", True) else ("pass" if c.get("pass") else "fail")
            d[c["id"]] = (v, c.get("reason", ""))
        out[x["id"]] = d
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--part", choices=["dev", "test", "all"], default="all")
    ap.add_argument("--compare", help="另一個評審 run，列出兩個評審判定不同的地方")
    ap.add_argument("--width", type=int, default=160, help="理由最多印幾個字")
    a = ap.parse_args()
    labels = {x["id"]: x["criteria"] for x in jl(LAB / a.labels)}
    judge = judge_rows(LAB / a.judge)
    split = json.loads((LAB / a.split).read_text(encoding="utf-8"))
    parts = ["dev", "test"] if a.part == "all" else [a.part]
    crits = sorted({c for v in labels.values() for c in v})

    for part in parts:
        ids = [i for i in split[part] if i in judge]
        if not ids:
            continue
        print(f"## {part}（評審判了 {len(ids)} 筆）")
        print("### 逐條分歧（作者 → 評審）")
        for c in crits:
            for i in ids:
                lv = labels[i].get(c, "na")
                jv, why = judge[i].get(c, ("na", ""))
                if lv != jv and not (lv == "na" and jv == "na"):
                    print(f"{c}\t{i}\t{lv} → {jv}\t{why[:a.width]}")
        # 整筆層級
        tp = fn = tn = fp = 0
        moved = []
        for i in ids:
            l_ok = all(labels[i].get(c, "na") != "fail" for c in crits)
            j_ok = all(judge[i].get(c, ("na", ""))[0] != "fail" for c in crits)
            tp += l_ok and j_ok
            fn += l_ok and not j_ok
            tn += (not l_ok) and (not j_ok)
            fp += (not l_ok) and j_ok
            if not l_ok and not j_ok:
                lf = {c for c in crits if labels[i].get(c) == "fail"}
                jf = {c for c in crits if judge[i].get(c, ("na", ""))[0] == "fail"}
                if lf != jf:
                    moved.append(f"{i}（作者 {'+'.join(sorted(lf))}；評審 {'+'.join(sorted(jf))}）")
        f = lambda n, d: f"{n / d:.2f}" if d else "—"
        print("### 整筆層級（三條 CR-J 都不是 fail＝通過）")
        print(f"n={len(ids)}  TP={tp} FN={fn} TN={tn} FP={fp}  TPR={f(tp, tp + fn)}  TNR={f(tn, tn + fp)}  一致 {tp + tn}/{len(ids)}")
        print(f"兩邊都判不合格、但記在不同判準：{len(moved)}")
        for m in moved:
            print(f"  {m}")
        print()

    # 理由的語言：prompt 沒規定，偶爾會回英文（以英文常用字粗略判斷）
    eng = {}
    for x in jl(LAB / a.judge / "results.jsonl"):
        k = sum(1 for c in ((x.get("output") or {}).get("criteria") or []) if re.search(r"\b(the|is|and|does|not)\b", c.get("reason", "")))
        if k:
            eng[x["id"]] = k
    n_reasons = sum(len((x.get("output") or {}).get("criteria") or []) for x in jl(LAB / a.judge / "results.jsonl"))
    print(f"英文理由：{sum(eng.values())}/{n_reasons} 條，落在 {len(eng)} 筆：{', '.join(sorted(eng))}")
    print()

    if a.compare:
        other = judge_rows(LAB / a.compare)
        common = [i for i in split["dev"] + split["test"] if i in judge and i in other]
        print(f"## {a.compare} → {a.judge}：共同 {len(common)} 筆，逐條判定不同的地方")
        for c in crits:
            for i in common:
                v0, v1 = other[i].get(c, ("na", ""))[0], judge[i].get(c, ("na", ""))[0]
                if v0 != v1:
                    print(f"{c}\t{i}\t{v0} → {v1}\t作者 {labels.get(i, {}).get(c, '?')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
