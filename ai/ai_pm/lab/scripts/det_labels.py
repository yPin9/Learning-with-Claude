#!/usr/bin/env python3
"""把確定性檢查的結果轉成程式判準 CR-D1～CR-D4 的標註（不手填）。

輸入：runs/calib_pool/grades.jsonl（grade.py 的 reasons）與 data/requests/calib_pool.jsonl（判斷 CR-D4 是否適用要看 gold）。
輸出：labels/calib_pool_det.jsonl，格式和作者標註相同：
  {"id": "v1-A001", "criteria": {"CR-D1": "pass"|"fail"|"na", ...}, "rationale": {"CR-D1": "...", ...}}

對應關係（與 artifacts/criteria.md 一致；grade.py 多了新的 reason 而這裡沒列，腳本會停下來）：
  CR-D1 動作正確            wrong_action:<gold>-><實際>、no_output          所有輸出都適用
  CR-D2 提案遵守 R1–R3、P1  R1_conflict、R2_end_before_start、R3_outside_hours、
                            P1_over_4h、in_the_past、bad_time_format          只適用 propose
  CR-D3 房間可行            room_not_exist、over_capacity、missing_equipment、
                            wrong_room                                        只適用 propose
  CR-D4 日期與時段對上 gold wrong_date、wrong_time                          只適用 propose，且 gold 有 date 或 window
CR-D5（reply 不超過兩句）是 grade.py 還沒有的檢查，不在這份檔案裡，見 criteria.md。

用法（在 lab/ 底下）：uv run python scripts/det_labels.py [--grades runs/calib_pool/grades.jsonl]
"""
import argparse
import collections
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent

MAP = {
    "CR-D1": ("動作", ["wrong_action:", "no_output"]),
    "CR-D2": ("規則（R1–R3、P1、過去的時段）", ["R1_conflict", "R2_end_before_start", "R3_outside_hours", "P1_over_4h",
                                   "in_the_past", "bad_time_format"]),
    "CR-D3": ("房間（存在、容量、設備、使用者指定的房）", ["room_not_exist", "over_capacity", "missing_equipment", "wrong_room"]),
    "CR-D4": ("日期與時段", ["wrong_date", "wrong_time"]),
}


def crit_of(reason: str) -> str:
    for c, (_, keys) in MAP.items():
        if any(reason == k or (k.endswith(":") and reason.startswith(k)) for k in keys):
            return c
    raise KeyError(reason)


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--grades", default="runs/calib_pool/grades.jsonl")
    ap.add_argument("--requests", default="data/requests/calib_pool.jsonl")
    ap.add_argument("--out", default="labels/calib_pool_det.jsonl")
    a = ap.parse_args()
    gold = {r["id"]: r["gold"] for r in jl(LAB / a.requests)}
    out, unknown = [], set()
    for g in jl(LAB / a.grades):
        by = collections.defaultdict(list)
        for reason in g["reasons"]:
            try:
                by[crit_of(reason)].append(reason)
            except KeyError:
                unknown.add(reason)
        act = g.get("action")
        lab, why = {}, {}
        for c, (name, _) in MAP.items():
            if c == "CR-D1":
                applies = True
            elif act != "propose":
                applies = False
            elif c == "CR-D4":
                applies = "date" in gold[g["id"]] or "window" in gold[g["id"]]
            else:
                applies = True
            if not applies:
                lab[c] = "na"
                why[c] = (f"action 是 {act}，不是提案，這條不適用。" if act != "propose"
                          else "gold 沒有期望的日期與時段（gold 是 clarify 或 decline），grade.py 不比對，這條不適用。")
            elif by[c]:
                lab[c] = "fail"
                why[c] = f"grade.py reasons：{'、'.join(by[c])}。"
            else:
                lab[c] = "pass"
                why[c] = f"grade.py 在{name}方面沒有回報問題。"
        out.append({"id": g["id"], "criteria": lab, "rationale": why})
    if unknown:
        print(f"grade.py 有沒歸類的 reason：{sorted(unknown)}；先在 MAP 與 criteria.md 補上對應", file=sys.stderr)
        return 1
    (LAB / a.out).write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in out), encoding="utf-8")
    print(f"{a.out}: {len(out)} rows")
    for c in MAP:
        cnt = collections.Counter(x["criteria"][c] for x in out)
        print(f"  {c}  pass {cnt['pass']:3}  fail {cnt['fail']:3}  na {cnt['na']:3}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
