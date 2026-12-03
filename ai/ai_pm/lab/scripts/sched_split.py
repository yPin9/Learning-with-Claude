#!/usr/bin/env python3
"""練習 E（SCH）：把錯誤分析集 sched_analysis_40 切成評審校準用的 dev 16／test 24（labels/sched/split.json）。

做法照 NLB 的 scripts/make_split.py（Ch 31），規則先寫死再看結果：
  1. 以請求為單位。SCH 的校準池每個請求只有一筆輸出（runs/sched_analysis_v1，repeat 1），
     請求就是輸出；之後若補別的版本的輸出（例如 v0），同一句話的輸出要跟著請求落在同一邊。
  2. 依 stratum 分層。8 層各 5 題，每層 dev 配額＝5 × 16 / 40＝2 題，剛好整數，不需要補位。
  3. 每層用 random.Random(SEED) 從排序後的 id 抽 2 題進 dev，其餘進 test。
  4. SEED 在看任何評審結果之前寫進程式（2026-12-03），只跑一次，不為了讓 dev 有更多 fail 換 seed。
     每條判準的 fail 在 dev／test 各有幾筆照實印出；不夠就寫進校準紀錄，不重切。

用法（在 lab/ 底下）：
  uv run python scripts/sched_split.py            # 產生 labels/sched/split.json 並印出筆數表
  uv run python scripts/sched_split.py --check    # 不寫檔：確認 split.json 和規則、seed 重現的結果相同
"""
import argparse
import collections
import json
import pathlib
import random
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
REQS = LAB / "data/requests/sched_analysis_40.jsonl"
OUT = LAB / "labels/sched/split.json"
AUTHOR = LAB / "labels/sched/author.jsonl"
JUDGED = LAB / "labels/sched/author_judged.jsonl"
GRADES = LAB / "runs/sched_analysis_v1/grades.jsonl"
SEED = 20261208
DEV = 16


def jl(p: pathlib.Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def build() -> dict:
    by = collections.defaultdict(list)
    for r in jl(REQS):
        by[r["stratum"]].append(r["id"])
    total = sum(len(v) for v in by.values())
    rng = random.Random(SEED)
    dev = []
    for s in sorted(by):
        q = len(by[s]) * DEV / total
        if q != int(q):
            raise SystemExit(f"{s} 層的配額 {q} 不是整數，規則要改（先改規則再看結果）")
        dev += rng.sample(sorted(by[s]), int(q))
    ids = sorted(i for v in by.values() for i in v)
    return {"seed": SEED, "dev": sorted(dev), "test": [i for i in ids if i not in set(dev)]}


def counts(split: dict, labels: dict, crits: list) -> list:
    out = []
    for c in crits:
        row = [c]
        for part in (split["dev"] + split["test"], split["dev"], split["test"]):
            k = collections.Counter(labels[i].get(c, "na") for i in part)
            row.append(f"{k['pass']:2}/{k['fail']:2}/{k['na']:2}")
        out.append(row)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    split = build()
    if a.check:
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old != split:
            print("split.json 和規則重現的結果不同")
            return 1
        print("split.json 和規則、seed 重現的結果相同")
    else:
        OUT.write_text(json.dumps(split, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    reqs = {r["id"]: r for r in jl(REQS)}
    print(f"seed {SEED}：dev {len(split['dev'])}、test {len(split['test'])}")
    print("dev：" + "、".join(f"{i}（{reqs[i]['stratum']}）" for i in split["dev"]))
    labels = collections.defaultdict(dict)
    crits = []
    for path in (AUTHOR, JUDGED):
        if path.exists():
            for x in jl(path):
                for c, v in x["criteria"].items():
                    key = c if path == AUTHOR else f"{c}*"
                    labels[x["id"]][key] = v
                    if key not in crits:
                        crits.append(key)
    for g in jl(GRADES):
        labels[g["id"]]["det_pass"] = "pass" if g["det_pass"] else "fail"
    crits.append("det_pass")
    print("判準（* ＝評審實際判的合併版）  全部 40 pass/fail/na   dev 16      test 24")
    for c, allp, dev, test in counts(split, labels, crits):
        print(f"  {c:9}                     {allp}   {dev}   {test}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
