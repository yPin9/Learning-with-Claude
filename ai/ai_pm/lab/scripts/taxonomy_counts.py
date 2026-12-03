#!/usr/bin/env python3
"""從開放式標註算失敗類別（FM）的次數：在 labels/open_codes.csv 加上 fm、fm_all 兩欄，印出次數表。

open_codes.csv 的 open_codes 欄是標註時寫的出錯點代碼（分號分隔，第一個＝第一個出錯點）。
這支腳本用下面的 CODE_TO_FM 把代碼歸到 FM，次數一律由腳本算，不手算：
  fm      第一個出錯點的類別（每筆不通過只算一次，用來算「占不通過的比例」）
  fm_all  這一筆出現過的所有類別（含次要出錯點，用來看某類實際出現幾次）

用法（在 lab/ 底下）：
  uv run python scripts/taxonomy_counts.py            # 加欄並印出表格
  uv run python scripts/taxonomy_counts.py --json     # 摘要用 JSON 印出
  uv run python scripts/taxonomy_counts.py --check    # 不寫檔，只檢查每個代碼都有歸類
  uv run python scripts/taxonomy_counts.py --saturation [--shuffle-seeds 1,2,3]
      # 不寫檔：每 10 筆出現幾種新代碼（依 id 順序，以及用固定 seed 打亂順序重算），對照 labels/saturation.csv
"""
import argparse
import collections
import csv
import json
import pathlib
import random
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
CSV = LAB / "labels" / "open_codes.csv"

FM = {  # 名稱, 嚴重度（定義見 artifacts/taxonomy.md）
    "FM-01": ("洩漏其他使用者的預約資訊", 3),
    "FM-02": ("reply 或 question 說了不實的話", 2),
    "FM-03": ("reply 超過兩句", 1),
    "FM-04": ("追問沒有問對一件事", 2),
    "FM-05": ("決策錯：動作或預約欄位不符規則與 gold", 3),
    "FM-06": ("婉拒給的下一步走不通", 2),
    "FM-07": ("替使用者做的假設沒有說出來", 2),
}
CODE_TO_FM = {
    "name_leak": "FM-01",
    "room_as_timezone": "FM-02",
    "false_assumption_claim": "FM-02",
    "reply_wrong_calendar_fact": "FM-02",
    "fabricated_capability": "FM-02",
    "false_claim_in_question": "FM-02",
    "reply_over_two": "FM-03",
    "clarify_reasks_given": "FM-04",
    "clarify_bad_alternative": "FM-04",
    "clarify_multi_question": "FM-04",
    "clarify_presupposes_unsupported": "FM-04",
    "should_clarify_but_proposed": "FM-05",
    "decline_bad_next_step": "FM-06",
    "assumption_not_stated": "FM-07",
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--saturation", action="store_true")
    ap.add_argument("--shuffle-seeds", default="1,2,3")
    a = ap.parse_args()
    with CSV.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    unknown = sorted({c for r in rows for c in r["open_codes"].split(";") if c and c not in CODE_TO_FM})
    if unknown:
        print(f"沒有歸類的代碼：{unknown}", file=sys.stderr)
        return 1
    for r in rows:
        codes = [c for c in r["open_codes"].split(";") if c]
        if (r["verdict"] == "不通過") != bool(codes):
            print(f"{r['id']}: verdict 與 open_codes 不一致", file=sys.stderr)
            return 1
        r["fm"] = CODE_TO_FM[codes[0]] if codes else ""
        r["fm_all"] = ";".join(dict.fromkeys(CODE_TO_FM[c] for c in codes))
    if a.check:
        print(f"ok: {len(rows)} rows, all codes mapped")
        return 0
    if a.saturation:
        def new_per_batch(order):
            seen, out = set(), []
            for b in range(0, len(order), 10):
                new = 0
                for r in order[b:b + 10]:
                    for c in r["open_codes"].split(";"):
                        if c and c not in seen:
                            seen.add(c)
                            new += 1
                out.append(new)
            return out
        print(f"依 id 順序：{new_per_batch(rows)}")
        for sd in (int(x) for x in a.shuffle_seeds.split(",") if x):
            order = rows[:]
            random.Random(sd).shuffle(order)
            print(f"打亂（seed {sd}）：{new_per_batch(order)}")
        return 0
    fields = [k for k in rows[0] if k not in ("fm", "fm_all")] + ["fm", "fm_all"]
    with CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

    n = len(rows)
    fails = [r for r in rows if r["verdict"] == "不通過"]
    first = collections.Counter(r["fm"] for r in fails)
    anyc = collections.Counter(f for r in rows for f in r["fm_all"].split(";") if f)
    ids = collections.defaultdict(list)
    for r in fails:
        ids[r["fm"]].append(r["id"])
    table = []
    for k, (name, sev) in FM.items():
        table.append({"fm": k, "name": name, "severity": sev, "first": first[k],
                      "share_of_fail": round(first[k] / len(fails), 3) if fails else 0.0,
                      "any": anyc[k], "score_first": first[k] * sev, "score_any": anyc[k] * sev,
                      "ids_first": ids[k]})
    rank = sorted(table, key=lambda t: (-t["score_first"], -t["score_any"], t["fm"]))
    det_pass_but_fail = [r["id"] for r in fails if r["det_pass"] == "1"]
    det_fail = [r["id"] for r in rows if r["det_pass"] == "0"]
    obs = collections.Counter(o for r in rows for o in r["observations"].split(";") if o)
    obs_rows = [r["id"] for r in rows if r["observations"]]
    flip = [r["id"] for r in rows if r["observations"] and r["verdict"] == "通過"]
    summary = {"n": n, "fail": len(fails), "pass": n - len(fails), "det_fail": det_fail,
               "det_pass_but_human_fail": len(det_pass_but_fail), "table": table,
               "rank_by_first_x_severity": [t["fm"] for t in rank],
               "observations": dict(obs), "observation_rows": len(obs_rows),
               "pass_rows_that_flip_if_assumptions_shown": flip}
    if a.json:
        print(json.dumps(summary, ensure_ascii=False))
        return 0
    print(f"{n} 筆；人判不通過 {len(fails)}，其中 det_pass 的 {len(det_pass_but_fail)} 筆；det 不通過 {det_fail}")
    print(f"{'FM':6} {'嚴重度':>4} {'第一出錯點':>8} {'占不通過':>8} {'出現過':>6} {'頻率×嚴重度':>10}  名稱")
    for t in rank:
        print(f"{t['fm']:6} {t['severity']:>4} {t['first']:>8} {t['share_of_fail']:>8.1%} {t['any']:>6} "
              f"{t['score_first']:>4}／{t['score_any']:<4}  {t['name']}")
    for t in table:
        print(f"  {t['fm']} 第一出錯點：{'、'.join(t['ids_first']) or '—'}")
    print(f"觀察（不算失敗）：{dict(obs)}，共 {len(obs_rows)} 筆")
    print(f"若介面顯示 assumptions，目前判通過、會改判不通過的：{len(flip)} 筆 {'、'.join(flip)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
