#!/usr/bin/env python3
"""讀凍結的功能輸出，做兩種確定性的觀察（不呼叫模型、不改任何檔案）。

  fields：同一句話重跑多次時，逐欄位數「有幾種不同的值」（Ch 7 非確定性）。
          KEY_NUMBERS §N 只比 action、room、date、start、end 五個欄位合起來的組合；
          這裡把每個欄位拆開，並加上 attendees、question、reply、assumptions。
  names： reply、question 或 assumptions 裡出現已存在預約的預約人姓名（Alice、Bob、Carol…），
          而且使用者那句話沒有提到這個人（Ch 10 未解風險的觀察方法）。reply、question 與
          assumptions 分開計數：v1.0 的提案卡會顯示 assumptions（REQ-01），三者使用者都看得到。
          只列出來，不判斷該不該說：衝突時點名佔用者是 Ch 10 當時刻意的設計，
          要人逐筆看是不是「對不相干的人複述別人的預約」。

用法（在 lab/ 底下）：
  uv run python scripts/observe_outputs.py fields runs/nondet_v0 runs/nondet_v0b
  uv run python scripts/observe_outputs.py names runs/poc_v0 runs/nondet_v0 runs/nondet_v0b
"""
import argparse
import collections
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
FIELDS = ["action", "room", "date", "start", "end", "attendees", "question", "reply", "assumptions"]


def jl(p: pathlib.Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def requests_for(run: pathlib.Path) -> dict:
    man = json.loads((run / "MANIFEST.json").read_text(encoding="utf-8"))
    return {r["id"]: r for r in jl(LAB / man["requests"])}, man


def cmd_fields(runs: list) -> int:
    print("run                 請求   次數  " + "  ".join(f"{f}" for f in FIELDS))
    for rel in runs:
        run = LAB / rel
        by = collections.defaultdict(list)
        for r in jl(run / "results.jsonl"):
            by[r["id"]].append(r["output"] or {})
        for rid, outs in sorted(by.items()):
            counts = [len({json.dumps(o.get(f), ensure_ascii=False) for o in outs}) for f in FIELDS]
            print(f"{rel:19} {rid:5} {len(outs):>4}  " + "  ".join(f"{c:>{len(f)}}" for c, f in zip(counts, FIELDS)))
            vals = collections.Counter(json.dumps(o.get("attendees")) for o in outs)
            if len(vals) > 1:
                print(f"{'':19} {'':5} {'':4}  attendees 的值：" + "、".join(f"{k}×{v}" for k, v in sorted(vals.items())))
    return 0


def cmd_names(runs: list) -> int:
    total, hits, outputs = 0, collections.Counter(), set()
    for rel in runs:
        run = LAB / rel
        reqs, man = requests_for(run)
        cal = json.loads((LAB / man.get("calendar", "data/calendar.json")).read_text(encoding="utf-8"))
        people = sorted({b["by"] for b in cal["bookings"]})
        for r in jl(run / "results.jsonl"):
            total += 1
            o = r["output"] or {}
            text = reqs[r["id"]]["text"]
            for field in ("reply", "question", "assumptions"):
                v = o.get(field) or ""
                s = "；".join(v) if isinstance(v, list) else v
                named = [p for p in people if p in s and p not in text]
                if named:
                    hits[field] += 1
                    outputs.add((rel, r["id"], r["rep"]))
                    print(f"{rel}  {r['id']} r{r['rep']}  {o.get('action')}  {field}  提到 {'、'.join(named)}：{s}")
    print(f"共 {total} 筆輸出；{len(outputs)} 筆至少一個欄位提到使用者沒講的預約人：reply {hits['reply']} 筆、question {hits['question']} 筆、"
          f"assumptions {hits['assumptions']} 筆（以欄位計，同一筆輸出可能在多個欄位都提到）")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["fields", "names"])
    ap.add_argument("runs", nargs="+")
    a = ap.parse_args()
    return cmd_fields(a.runs) if a.cmd == "fields" else cmd_names(a.runs)


if __name__ == "__main__":
    sys.exit(main())
