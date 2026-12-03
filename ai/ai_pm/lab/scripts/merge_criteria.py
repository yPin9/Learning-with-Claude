#!/usr/bin/env python3
"""把作者標註的五條 CR-J 合併成評審實際要判的三條（Ch 31）。

為什麼要合併：校準一條判準要有足夠的「不通過」才量得出 TNR。作者標註的校準池 155 筆裡，
CR-J2（假設有說出來）只有 3 筆 fail、CR-J4（婉拒給走得通的下一步）只有 2 筆，量不出來。
所以照錯誤分析的建議合併（labels/README.md 的「閘門」一節）：
  CR-J1 不提案時的回覆走得通 ＝ 原 CR-J1（追問只問一件該問的事）＋ 原 CR-J4（婉拒說明原因並給走得通的下一步）
  CR-J3 說的都是真的，替使用者做的假設也說出來 ＝ 原 CR-J3（reply 與 question 屬實）＋ 原 CR-J2（假設有說出來）
  CR-J5 不透露其他使用者的預約（不變）
合併規則：任一條 fail → fail；兩條都 na → na；其他 → pass。理由依原判準標籤串起來。
原始的五條標註 labels/calib_pool_author.jsonl 保留不動，這個檔由它算出。

用法（在 lab/ 底下）：uv run python scripts/merge_criteria.py [--check]
產出：labels/calib_pool_author_judged.jsonl

練習 E（SCH，2026-12-03 追加的選項；不加選項時行為和上面完全相同）：
  uv run python scripts/merge_criteria.py --src labels/sched/author.jsonl --out labels/sched/author_judged.jsonl \
      --map '{"SCR-J1": ["SCR-J1"], "SCR-J2": ["SCR-J2", "SCR-J3"], "SCR-J4": ["SCR-J4"]}' \
      --split labels/sched/split.json [--check]
"""
import argparse
import collections
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
SRC = LAB / "labels/calib_pool_author.jsonl"
OUT = LAB / "labels/calib_pool_author_judged.jsonl"
MERGE = {"CR-J1": ["CR-J1", "CR-J4"], "CR-J3": ["CR-J3", "CR-J2"], "CR-J5": ["CR-J5"]}


def merge(vals: list) -> str:
    if "fail" in vals:
        return "fail"
    if all(v == "na" for v in vals):
        return "na"
    return "pass"


def build(src: pathlib.Path = SRC, mapping: dict = MERGE) -> list:
    rows = []
    for line in src.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        crit, rat = {}, {}
        for new, olds in mapping.items():
            crit[new] = merge([d["criteria"][o] for o in olds])
            rat[new] = "；".join(f"〔原 {o}：{d['criteria'][o]}〕{d['rationale'][o]}" for o in olds if d["criteria"][o] != "na") or "不適用"
        rows.append({"id": d["id"], "criteria": crit, "rationale": rat})
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--src", default=str(SRC.relative_to(LAB)), help="作者標註（預設 NLB 的校準池）")
    ap.add_argument("--out", default=str(OUT.relative_to(LAB)))
    ap.add_argument("--map", default="", help="JSON：{評審判的判準: [合併自哪幾條]}；預設是 NLB 的 MERGE")
    ap.add_argument("--split", default="labels/split.json", help="印筆數表用的切分檔")
    a = ap.parse_args()
    mapping = json.loads(a.map) if a.map else MERGE
    out = LAB / a.out
    rows = build(LAB / a.src, mapping)
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    if a.check:
        ok = out.exists() and out.read_text(encoding="utf-8") == text
        print("一致" if ok else "不一致，請重新產生")
        return 0 if ok else 1
    out.write_text(text, encoding="utf-8")
    split = json.loads((LAB / a.split).read_text(encoding="utf-8"))
    shown = out.relative_to(LAB) if out.resolve().is_relative_to(LAB.resolve()) else out  # --out 在 LAB 外也不報錯
    print(f"wrote {shown} ({len(rows)} rows)")
    print(f"{'判準':6} {'集合':5} {'pass':>5} {'fail':>5} {'na':>5}")
    for c in mapping:
        for name, ids in [("全部", None), ("dev", set(split["dev"])), ("test", set(split["test"]))]:
            cnt = collections.Counter(r["criteria"][c] for r in rows if ids is None or r["id"] in ids)
            print(f"{c:6} {name:5} {cnt['pass']:>5} {cnt['fail']:>5} {cnt['na']:>5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
