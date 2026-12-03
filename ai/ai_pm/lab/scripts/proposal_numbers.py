#!/usr/bin/env python3
"""Ch 26 一頁商業提案的數字：成本、價值、保守／樂觀 ROI。全部由這支腳本算，提案不手算。

  uv run python scripts/proposal_numbers.py            # 印出表格，寫 artifacts/proposal_numbers.json
  uv run python scripts/proposal_numbers.py --check    # 重算並和現有 JSON 比對

讀的檔（不呼叫模型）：
- artifacts/cost_model.json：每月嘗試數、模型成本、失敗處理成本（Ch 9；採用率、每筆呼叫次數、每筆失敗 $0.50 都是假設）
- artifacts/prioritization.csv：每條需求的開發與建評測集人週（Ch 14；人週全部是假設）
- artifacts/baseline_numbers.json：基準期每月預約數、重訂數（合成資料）
寫在這支腳本裡的 ASSUMPTIONS 是提案自己的假設（人週單價、省下的秒數、時薪……），每一個都標 assumption，
沒有任何量測支持；改它們就改這裡，重跑，不要在 markdown 裡改數字。
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
OUT = LAB / "artifacts" / "proposal_numbers.json"

# 提案的假設（assumption）。保守＝成本取高、價值取低；樂觀＝成本取低、價值取高。
ASSUMPTIONS = {
    "usd_per_person_week": {"保守": 3000, "樂觀": 2000,
                            "note": "假設：一人週的全額人力成本（含管理與工具），不是量測"},
    "build_scope_pw": {"保守": "version_min_pw", "樂觀": "must_pw",
                       "note": "保守：照 prioritization.md 的決定排這一版（Must ÷ 0.6，含緩衝）；樂觀：只做 Must、緩衝全沒用到"},
    "ongoing_pw_per_month": {"保守": 0.5, "樂觀": 0.25,
                             "note": "假設：上線後每月抽讀輸出、補測試題、重跑評測的人力（人週／月）"},
    "adoption": {"保守": "保守", "樂觀": "樂觀",
                 "note": "沿用 cost_model.json 的採用率檔位（10%／50%，假設）"},
    "failure_case": {"保守": "haiku_costhard_failure", "樂觀": "haiku_cost20_failure",
                     "note": "保守用難題失敗率 0.15；樂觀用一般題實測 0（cost_model.json，每筆失敗 $0.50 假設）"},
    "seconds_saved_per_nl_booking": {"保守": 20, "樂觀": 60,
                                     "note": "假設：一筆經由一句話成立的預約比表單省幾秒；基準期進頁到建立的中位數是 163 秒（MET-13），省多少沒有量過"},
    "usd_per_employee_hour": {"保守": 15, "樂觀": 15,
                              "note": "假設：員工時間的價值，和 cost_model.json 每筆失敗 $0.50（2 分鐘 × 時薪 15）用同一個時薪"},
    "rebook_reduction": {"保守": 0.0, "樂觀": 0.5,
                         "note": "假設：走一句話的預約，訂錯重訂少掉的比例。保守取 0（財務主管挑戰後由 0.2 改成 0：v1.0 檢查不了設備，錯設備的提案被確認後會變成重訂，方向可能相反）"},
    "minutes_per_rebook": {"保守": 10, "樂觀": 10,
                           "note": "假設：一次訂錯重訂（發現、取消、再訂、通知與會者）花掉的時間"},
    "months": 12,
    "gross_margin_grid": {"value": [0.5, 0.7, 0.9],
                          "note": "假設：毛利率；檔案裡沒有毛利資料，列三個值看門檻怎麼變（財務主管挑戰後新增）"},
    "direct_value_upper_bound": {"seconds_saved": 163, "rebook_reduction": 1.0, "adoption": 1.0,
                                 "note": "不可能達到的上限：每一筆預約都走一句話、把基準期進頁到建立的中位數 163 秒（MET-13）全省掉、重訂全部消失（財務主管挑戰後新增）"},
}


def load() -> tuple[dict, list[dict], dict]:
    cm = json.loads((LAB / "artifacts" / "cost_model.json").read_text(encoding="utf-8"))
    with (LAB / "artifacts" / "prioritization.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    bl = json.loads((LAB / "artifacts" / "baseline_numbers.json").read_text(encoding="utf-8"))
    return cm, rows, bl


def build() -> dict:
    cm, rows, bl = load()
    must = [r for r in rows if r["moscow"].strip().lower() == "must"]
    must_build = sum(float(r["effort_build_pw"]) for r in must)
    must_eval = sum(float(r["effort_eval_pw"]) for r in must)
    must_pw = must_build + must_eval
    version_min_pw = must_pw / 0.6
    pc = bl["queries"]["problem_costs"]
    cols = pc["columns"]
    months = [dict(zip(cols, r)) for r in pc["rows"]]
    rebooks_per_month = sum(m["rebooks"] for m in months) / len(months)
    bookings_per_month = cm["monthly_bookings"]["mean"]
    A = ASSUMPTIONS
    out = {"_notice": "由 scripts/proposal_numbers.py 算出，不要手改。標 assumption 的都是假設值。",
           "inputs": {
               "must_build_pw": must_build, "must_eval_pw": must_eval, "must_pw": must_pw,
               "must_eval_share": round(must_eval / must_pw, 3),
               "version_min_pw": round(version_min_pw, 1),
               "bookings_per_month": round(bookings_per_month, 1),
               "rebooks_per_month": round(rebooks_per_month, 1),
               "rebooks_by_month": {m["month"]: m["rebooks"] for m in months},
           },
           "assumptions": A, "scenarios": {}}
    for sc in ("保守", "樂觀"):
        pw = must_pw if A["build_scope_pw"][sc] == "must_pw" else version_min_pw
        usd_pw = A["usd_per_person_week"][sc]
        build_usd = pw * usd_pw
        eval_usd = must_eval * usd_pw
        monthly = cm["monthly"][A["adoption"][sc]]
        fc = monthly[A["failure_case"][sc]]
        model_m, review_m = fc["model_usd"], fc["review_usd"]
        ongoing_m = A["ongoing_pw_per_month"][sc] * usd_pw
        nl_bookings_m = bookings_per_month * monthly["adoption"]
        time_value_m = nl_bookings_m * A["seconds_saved_per_nl_booking"][sc] / 3600 * A["usd_per_employee_hour"][sc]
        rebook_value_m = (rebooks_per_month * monthly["adoption"] * A["rebook_reduction"][sc]
                          * A["minutes_per_rebook"][sc] / 60 * A["usd_per_employee_hour"][sc])
        n = A["months"]
        cost_12 = build_usd + n * (model_m + review_m + ongoing_m)
        value_12 = n * (time_value_m + rebook_value_m)
        out["scenarios"][sc] = {
            "build_pw": round(pw, 1), "usd_per_person_week": usd_pw,
            "build_usd": round(build_usd), "of_which_eval_usd": round(eval_usd),
            "adoption": monthly["adoption"], "attempts_per_month": monthly["attempts"],
            "failure_rate": fc["failure_rate"],
            "monthly_model_usd": model_m, "monthly_failure_handling_usd": review_m,
            "monthly_ongoing_eval_usd": round(ongoing_m),
            "nl_bookings_per_month": round(nl_bookings_m, 1),
            "monthly_time_value_usd": round(time_value_m, 2),
            "monthly_rebook_value_usd": round(rebook_value_m, 2),
            "cost_12m_usd": round(cost_12), "value_12m_usd": round(value_12),
            "roi_12m": round((value_12 - cost_12) / cost_12, 3),
            "model_12m_usd": round(n * model_m, 2),
            "failure_handling_over_model": round(review_m / model_m, 1) if model_m else None,
            "eval_build_over_model_12m": round(eval_usd / (n * model_m)) if model_m else None,
            "model_share_of_12m_cost": round(n * model_m / cost_12, 5),
            "people_share_of_12m_cost": round((build_usd + n * ongoing_m) / cost_12, 3),
            "cost_12m_ex_value_usd": round(cost_12 - value_12),
            "retained_revenue_needed_12m_usd_by_margin": {f"{m:.0%}": round(cost_12 / m) for m in A["gross_margin_grid"]["value"]},
        }
    ub = A["direct_value_upper_bound"]
    hourly = A["usd_per_employee_hour"]["樂觀"]
    ub_time = bookings_per_month * ub["adoption"] * ub["seconds_saved"] / 3600 * hourly * A["months"]
    ub_rebook = rebooks_per_month * ub["rebook_reduction"] * A["minutes_per_rebook"]["樂觀"] / 60 * hourly * A["months"]
    out["direct_value_upper_bound_12m_usd"] = {"time": round(ub_time), "rebook": round(ub_rebook), "total": round(ub_time + ub_rebook)}
    return out


def table(d: dict) -> str:
    i = d["inputs"]
    lines = [f"Must 人週（假設）：開發 {i['must_build_pw']:g}＋建評測集 {i['must_eval_pw']:g}＝{i['must_pw']:g}"
             f"（評測占 {i['must_eval_share']*100:.1f}%）；這一版至少 {i['version_min_pw']} 人週",
             f"基準期每月預約 {i['bookings_per_month']} 筆、訂錯重訂 {i['rebooks_per_month']} 筆（合成資料）", ""]
    keys = [("build_pw", "開發＋評測人週"), ("build_usd", "一次性人力 $"), ("of_which_eval_usd", "　其中建評測集 $"),
            ("attempts_per_month", "每月模型呼叫"), ("monthly_model_usd", "每月模型 $"),
            ("monthly_failure_handling_usd", "每月失敗處理 $"), ("monthly_ongoing_eval_usd", "每月持續評測與抽讀 $"),
            ("monthly_time_value_usd", "每月省下的時間 $"), ("monthly_rebook_value_usd", "每月少掉的重訂 $"),
            ("model_12m_usd", "12 個月模型 $"), ("failure_handling_over_model", "失敗處理是模型的幾倍"),
            ("eval_build_over_model_12m", "建評測集是 12 個月模型的幾倍"),
            ("cost_12m_usd", "12 個月成本 $"), ("value_12m_usd", "12 個月價值 $"), ("roi_12m", "12 個月 ROI"),
            ("model_share_of_12m_cost", "模型占 12 個月成本"), ("people_share_of_12m_cost", "人力占 12 個月成本"),
            ("cost_12m_ex_value_usd", "成本減直接價值 $")]
    lines.append("| 項目 | 保守 | 樂觀 |")
    lines.append("|---|---|---|")
    for k, name in keys:
        a, b = d["scenarios"]["保守"][k], d["scenarios"]["樂觀"][k]
        lines.append(f"| {name} | {a:,} | {b:,} |" if isinstance(a, (int, float)) else f"| {name} | {a} | {b} |")
    for sc in ("保守", "樂觀"):
        r = d["scenarios"][sc]["retained_revenue_needed_12m_usd_by_margin"]
        lines.append(f"{sc}：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）" + "、".join(f"毛利 {k} → ${v:,}" for k, v in r.items()))
    u = d["direct_value_upper_bound_12m_usd"]
    lines.append(f"直接價值的上限（不可能達到）：時間 ${u['time']:,}＋重訂 ${u['rebook']:,}＝${u['total']:,}／12 個月")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = build()
    text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("OK" if same else "DIFF", OUT.relative_to(LAB))
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(table(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
