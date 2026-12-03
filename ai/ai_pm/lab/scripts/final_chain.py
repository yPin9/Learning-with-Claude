#!/usr/bin/env python3
"""Final Project（SCH）的編號鏈檢查：FB → FTH → 比較（H、N、D-F）→ PRD v1.2（C-10、Q22～Q27）→ 補題（SF、SFM）
→ 門檻（FGATE、SGATE）→ 判定 → 試點 v1.1。不呼叫模型，只讀檔。

為什麼另寫一支：`trace.py chain` 是 NLB 的格式（要 insights.md、metrics.md、events.md，REQ-nn 兩位數），
讀不了 SCH 的產物（練習 C 的 README 已經寫過）。這支照 trace.py chain 的精神，檢查「被引用的編號都定義在上游」：

  (a) 引用的 FB 都存在：FB-101～FB-130 在 data/feedback/deid/final_batch.csv，FB-31～FB-60 在 batch2.csv
  (b) 引用的 FTH 都定義在 artifacts/final/themes.md（表格第一欄）；TH 定義在 artifacts/practice-a/themes.md
  (c) 引用的 D-F 都定義在 comparison.md 第 6 節的表；H、N 都定義在 comparison.md（表格第一欄）
  (d) PRD v1.2：C-10 與 Q22～Q27 都在表格第一欄、每列 owner 欄不是空的；第 1 節「不在這一案」提到的 Q 都有定義；
      REQ-09.1～09.6 都還在；第 9 節對應表的每個 `…` 片段都逐字出現在 prompts/scheduler_v1.md（v1.2 沒改它）
  (e) 補題：sched_final_additions 的每個 id 都有 labels/final/additions_sfm.json 的主要 SFM，SFM 都定義在
      practice-e/taxonomy.md（### SFM-nn 標題）；eval-additions.md 的表每一列的 id 都在請求集
  (f) 門檻與判定：判定檔引用的 FGATE 都定義在 launch-gates-final.md 的總表、SGATE 都定義在練習 E 的 launch-gates.md
  (g) 試點 v1.1、判定、PRD 引用的 Q、C-10 都定義在 PRD v1.2
有任何 FAIL 就 exit 1。

已知的範圍限制（2026-12-03 補記，輸出不變）：(d) 的「7 列」寫死 C-10 與 Q22～Q27，冷讀後新增的 Q28 沒有逐列
檢查 owner（Q28 有定義，被引用時 (d) 第 3 項與 (g) 仍會檢查）；也不檢查「定義了但沒有人引用」的編號。

用法（在 lab/ 底下）：uv run python scripts/final_chain.py [--json] [--root <lab 的副本>]
  --root：對副本跑（例如故意改錯的對照組），預設是這個 lab。
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
ROOT = LAB
A = "artifacts/final"
FILES = {
    "themes": f"{A}/themes.md", "comparison": f"{A}/comparison.md", "prd": f"{A}/prd.md",
    "eval": f"{A}/eval-additions.md", "gates": f"{A}/launch-gates-final.md", "decision": f"{A}/launch-decision-final.md",
    "pilot": f"{A}/pilot-plan.md", "review": f"{A}/review.md",
}


def read(p: str) -> str:
    return (ROOT / p).read_text(encoding="utf-8")


def first_col_ids(text: str, prefix: str) -> set:
    pat = re.compile(rf"^\|\s*\**\s*({prefix})(?![\w.-])")
    return {m.group(1) for l in text.splitlines() if (m := pat.match(l))}


def refs(text: str, prefix: str) -> set:
    return set(re.findall(rf"(?<![\w-])({prefix})(?![\w.])", text))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--root", type=pathlib.Path, default=LAB)
    a = ap.parse_args()
    global ROOT
    ROOT = a.root.resolve()
    T = {k: read(p) for k, p in FILES.items()}
    checks = []

    def add(kind, where, bad, okmsg):
        checks.append({"check": kind, "where": where, "status": "FAIL" if bad else "OK",
                       "detail": f"沒有定義：{'、'.join(sorted(bad))}" if bad and isinstance(bad, (set, list)) else (bad or okmsg)})

    fb_final = {r["id"] for r in csv.DictReader((ROOT / "data/feedback/deid/final_batch.csv").open(encoding="utf-8", newline=""))}
    fb_b2 = {r["id"] for r in csv.DictReader((ROOT / "data/feedback/deid/batch2.csv").open(encoding="utf-8", newline=""))}
    # (a)
    for k in ("themes", "comparison", "prd", "eval", "decision", "pilot"):
        used = refs(T[k], r"FB-\d{2,3}")
        bad = {x for x in used if x not in fb_final and x not in fb_b2}
        add("a", f"{FILES[k]} 的 FB", bad, f"引用 {len(used)} 個，都存在")
    # (b)
    fth = first_col_ids(T["themes"], r"FTH-\d{2}")
    th = first_col_ids(read("artifacts/practice-a/themes.md"), r"TH-\d{2}")
    add("b", "themes.md", "" if len(fth) == 7 else f"FTH 定義 {len(fth)} 個，應為 7", f"定義 FTH {len(fth)} 個")
    for k in ("comparison", "prd", "eval", "decision", "pilot"):
        used = refs(T[k], r"FTH-\d{2}")
        add("b", f"{FILES[k]} 的 FTH", used - fth, f"引用 {len(used)} 個，都有定義")
    add("b", "comparison.md 的 TH（練習 A）", {x for x in refs(re.sub(r"FTH-\d{2}", "", T["comparison"]), r"TH-\d{2}")} - th,
        "練習 A 的 TH 都有定義")
    # (c)
    df = first_col_ids(T["comparison"], r"D-F\d+b?")
    hh = first_col_ids(T["comparison"], r"H-\d{2}")
    nn = first_col_ids(T["comparison"], r"N-\d")
    add("c", "comparison.md 第 6 節", "" if df else "找不到 D-F 定義", f"定義 D-F {len(df)} 個、H {len(hh)} 個、N {len(nn)} 個")
    for k in ("prd", "eval", "decision", "pilot"):
        for name, pre, dset in (("D-F", r"D-F\d+b?", df), ("H", r"H-\d{2}", hh), ("N", r"N-\d", nn)):
            used = refs(T[k], pre)
            if used:
                add("c", f"{FILES[k]} 的 {name}", used - dset, f"引用 {len(used)} 個，都有定義")
    # (d)
    prd = T["prd"]
    qrows = {m.group(1): l for l in prd.splitlines() if (m := re.match(r"^\|\s*(Q2[2-7]|C-10)\s*\|", l))}
    miss = {x for x in ["C-10"] + [f"Q{i}" for i in range(22, 28)] if x not in qrows}
    add("d", "prd.md 的 C-10、Q22～Q27", miss, "7 列都在表格第一欄")
    no_owner = [q for q, l in qrows.items() if q.startswith("Q") and len([c for c in l.split("|")[1:-1]]) >= 5
                and not l.split("|")[-3].strip()]
    add("d", "prd.md 8.2 的 owner", no_owner and "沒有 owner：" + "、".join(no_owner), "Q22～Q27 都有 owner")
    sec1 = prd[prd.index("## 1."):prd.index("## 2.")]
    qdef = first_col_ids(prd, r"Q\d{2}")
    add("d", "prd.md 第 1 節引用的 Q", refs(sec1, r"Q\d{2}") - qdef, "都定義在 8.2")
    reqs = {f"REQ-09.{i}" for i in range(1, 7)}
    add("d", "prd.md 的 REQ-09.1～09.6", {x for x in reqs if f"| {x} |" not in prd}, "6 條都在需求表")
    sec9 = prd[prd.index("## 9."):prd.index("## 10.")]
    pr = read("prompts/scheduler_v1.md")
    quotes = [q.replace("\\|", "|") for row in sec9.splitlines() if row.startswith("| ")
              for q in re.findall(r"`([^`]+)`", re.split(r"(?<!\\)\|", row)[3])]
    bad = [q[:20] for q in quotes if q not in pr]
    add("d", "prd.md 第 9 節 ↔ prompts/scheduler_v1.md", bad and "不在 prompt 裡：" + "；".join(bad),
        f"{len(quotes)} 段逐字引用都在 prompt 裡")
    # (e)
    reqs_sf = [json.loads(l) for l in read("data/requests/sched_final_additions.jsonl").splitlines() if l.strip()]
    ids = {r["id"] for r in reqs_sf}
    sfm = json.loads(read("labels/final/additions_sfm.json"))
    sfm_def = set(re.findall(r"^### (SFM-\d{2})", read("artifacts/practice-e/taxonomy.md"), re.M))
    add("e", "sched_final_additions ↔ additions_sfm.json", {i for i in ids if i not in sfm}, f"{len(ids)} 題都有主要 SFM")
    add("e", "additions_sfm.json 的 SFM", {x for i in ids for x in sfm.get(i, []) if x not in sfm_def}, "都定義在 taxonomy.md")
    add("e", "eval-additions.md 的題號", first_col_ids(T["eval"], r"SF\d{2}") - ids, "表格的題號都在請求集")
    add("e", "eval-additions.md 涵蓋全部題目", ids - first_col_ids(T["eval"], r"SF\d{2}"), "4 題都有一列")
    # (f)
    fg = first_col_ids(T["gates"], r"FGATE-\d{2}")
    sg = first_col_ids(read("artifacts/practice-e/launch-gates.md"), r"SGATE-\d{2}")
    for k in ("decision", "gates", "eval"):
        add("f", f"{FILES[k]} 的 FGATE", refs(T[k], r"FGATE-\d{2}") - fg, "都定義在 launch-gates-final.md 總表")
        add("f", f"{FILES[k]} 的 SGATE", refs(T[k], r"SGATE-\d{2}") - sg, "都定義在練習 E 的 launch-gates.md")
    # (g)
    cdef = first_col_ids(prd, r"C-\d+")
    for k in ("pilot", "decision", "eval", "comparison"):
        add("g", f"{FILES[k]} 的 Q", refs(T[k], r"Q2[2-7]") - qdef, "都定義在 PRD v1.2 8.2")
        add("g", f"{FILES[k]} 的 C-n", refs(T[k], r"C-\d+") - cdef, "都定義在 PRD v1.2 2.3")

    n_fail = sum(c["status"] == "FAIL" for c in checks)
    if a.json:
        print(json.dumps({"checks": checks, "OK": len(checks) - n_fail, "FAIL": n_fail}, ensure_ascii=False, indent=1))
    else:
        print("final_chain（Final Project 的 SCH 編號鏈）")
        for c in checks:
            print(f"  [{c['status']:4}] ({c['check']}) {c['where']}：{c['detail']}")
        print(f"總計：OK {len(checks) - n_fail}、FAIL {n_fail}")
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
