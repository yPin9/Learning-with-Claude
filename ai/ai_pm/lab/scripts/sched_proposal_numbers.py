#!/usr/bin/env python3
"""練習 D 一頁提案的數字：AI 排會建議的 AI 層（疊在 OPT-B 上的增量）的成本、價值、保守／樂觀 ROI。

  uv run python scripts/sched_proposal_numbers.py            # 印出表格，寫 artifacts/practice-d/proposal_numbers.json
  uv run python scripts/sched_proposal_numbers.py --check    # 重算並和現有 JSON 比對（不一致 exit 1）

做法照 scripts/proposal_numbers.py（Ch 26，NLB），另存一支，不改 NLB 的腳本。和 NLB 不同的地方只有一個，但它決定一切：
**AI 層的價值要和「只有 OPT-B」比，不是和現況比。** 共同空檔、時差、會議室的價值屬於 OPT-B（不用模型的規則式查詢），
AI 層只多了一件事：主辦人用一句話交代需求，而不是填 OPT-B 的表單。所以價值只算「每場用一句話排的會比填表省下的秒數」，
而這個秒數沒有量過（PRD C-9 的原型試用要量）；腳本同時算出「要打平，每場要省幾秒」。

讀的檔（不呼叫模型）：
- artifacts/practice-b/prioritization.csv：REQ-09（AI 層）與 REQ-06、REQ-07（AI 層的前提，PD-8）的人週；OPT-B 的 Must 人週只當對照
- runs/sched_analysis_v1（scripts/cost.py 的 analyse）：v1 設計（candidates 情境）的每次嘗試成本與延遲；39/40 是看過的題目、
  只算確定性檢查，**不是失敗率的估計**，失敗率另用假設
- artifacts/practice-b/sched_cost_model.json：發起人比例、每月會議數、採用率、每場呼叫次數、每筆失敗處理、座位價格、匯率（都是假設）
- artifacts/proposal_numbers.json（Ch 26）：人週單價、員工時薪、上線後每月評測人週（沿用同一套假設，兩份提案才比得起來）
- data/events.db：租戶數與席位（合成）
寫在 ASSUMPTIONS 的是這份提案自己的假設，每個都沒有量測支持；改它們就改這裡、重跑，不要在 markdown 裡改數字。
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sqlite3
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from cost import analyse  # noqa: E402

OUT = LAB / "artifacts" / "practice-d" / "proposal_numbers.json"
V1_RUN = "runs/sched_analysis_v1"

ASSUMPTIONS = {
    "scope_reqs": {"保守": ["REQ-09", "REQ-06", "REQ-07"], "樂觀": ["REQ-09"],
                   "note": "保守：OPT-B 第一版沒做 REQ-06（擋住的條件）與 REQ-07（現場人數推估），AI 層要自己補（PRD PD-8 把它們列為前提）；"
                           "樂觀：OPT-B 第一版已經做了，AI 層只有 REQ-09。資料控制功能（PRD Q15：送出前遮蔽、關閉開關、欄位清單、輸入框提示）沒有估人週，兩檔都沒算"},
    "adoption": {"保守": "保守", "樂觀": "樂觀", "note": "沿用 sched_cost_model.json 的採用率檔位（10%／50%，假設）"},
    "failure_rate": {"保守": 0.5, "樂觀": 0.05,
                     "note": "保守＝練習 B PoC（v0 設計、10 題難題）的 Haiku 實測，偏高；樂觀＝sched_cost_model.json 的分工後目標 0.05（假設）。"
                             "runs/sched_analysis_v1 的 1/40 是看過的題目、只算確定性檢查，不能當失敗率"},
    "form_seconds": {"保守": 60, "樂觀": 180,
                     "note": "假設：主辦人填 OPT-B 表單（與會者、時長、範圍、現場人數）要幾秒。OPT-B 還沒做，沒有任何量測；"
                             "NLB 的 MET-13（訂房表單進頁到建立 163 秒）量的是另一張表單，不拿來用"},
    "meetings_per_month_override": {"value": None,
                                     "note": "Stage 0 的決策規則用：OPT-B 上線後量到的每月排會 session 數填在這裡，取代「席位 × 發起人比例 × 每人每月會議數」的假設；"
                                             "None＝沿用假設（2026-12-03 的版本）"},
    "saving_ratio": {"保守": 0.30, "樂觀": 0.50,
                     "note": "假設：一句話比表單省下的比例。保守取 PRD C-9 的門檻 30%（試用時低於這個就不做 AI 層，所以做了的話至少是它）；"
                             "樂觀 50%。C-9 量的是從開始到選定的完成時間，已含等模型回應的時間"},
}


def load_csv() -> dict[str, dict]:
    with (LAB / "artifacts" / "practice-b" / "prioritization.csv").open(encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def pw(row: dict) -> tuple[float, float]:
    return float(row["effort_build_pw"]), float(row["effort_eval_pw"])


def build() -> dict:
    reqs = load_csv()
    scm = json.loads((LAB / "artifacts" / "practice-b" / "sched_cost_model.json").read_text(encoding="utf-8"))
    nlb = json.loads((LAB / "artifacts" / "proposal_numbers.json").read_text(encoding="utf-8"))["assumptions"]
    sa = scm["assumptions"]
    con = sqlite3.connect(LAB / "data" / "events.db")
    n_tenants, seats = con.execute("select count(*), sum(seats) from tenants").fetchone()
    con.close()
    v1 = analyse(V1_RUN, 0.0, "none")
    c_attempt = v1["cost_per_attempt_usd"]
    review = sa["review_usd_per_failure"]["value"]
    calls = sa["calls_per_meeting"]["value"]["單步 1.5"]          # PD-1：一次呼叫，沿用單步 1.5
    meetings_all = seats * sa["organizer_share"]["value"] * sa["meetings_per_organizer_per_month"]["value"]
    if ASSUMPTIONS["meetings_per_month_override"]["value"] is not None:
        meetings_all = ASSUMPTIONS["meetings_per_month_override"]["value"]
    seat_rev_month = seats * sa["seat_price_twd_per_user_month"]["value"] / sa["twd_per_usd"]["value"]
    optb_must = [r for r in reqs.values() if r["moscow"].strip().lower() == "must"]
    optb_build = sum(pw(r)[0] for r in optb_must)
    optb_eval = sum(pw(r)[1] for r in optb_must)
    A = ASSUMPTIONS
    n = 12
    out = {"_notice": "由 scripts/sched_proposal_numbers.py 算出，不要手改。標 assumption 的都是假設值；名錄、事件資料庫全部是合成的。",
           "inputs": {
               "v1_run": V1_RUN, "v1_n": v1["n"], "v1_det_pass": v1["success"],
               "v1_cost_per_attempt_usd": round(c_attempt, 6),
               "v1_p50_s": round(v1["p50_ms"] / 1000, 1), "v1_p95_s": round(v1["p95_ms"] / 1000, 1),
               "v1_avg_input_tokens": round(v1["avg_input_tokens"]),
               "tenants": n_tenants, "seats": seats,
               "meetings_per_month_all": meetings_all,
               "meetings_over_measured_bookings": round(meetings_all / json.loads((LAB / "artifacts" / "cost_model.json").read_text(encoding="utf-8"))["monthly_bookings"]["mean"], 1),
               "calls_per_meeting": calls, "review_usd_per_failure": review,
               "seat_revenue_usd_per_month": round(seat_rev_month, 2),
               "req_pw": {k: {"build": pw(reqs[k])[0], "eval": pw(reqs[k])[1], "moscow": reqs[k]["moscow"]}
                          for k in ("REQ-09", "REQ-06", "REQ-07")},
               "optb_must_pw": {"build": optb_build, "eval": optb_eval, "total": optb_build + optb_eval,
                                "reqs": [r["id"] for r in optb_must]},
               "reused_from_nlb_proposal": {k: nlb[k] for k in ("usd_per_person_week", "usd_per_employee_hour", "ongoing_pw_per_month")},
               "reused_from_sched_cost_model": {k: sa[k] for k in ("organizer_share", "meetings_per_organizer_per_month", "adoption",
                                                                   "seat_price_twd_per_user_month", "twd_per_usd")},
           },
           "assumptions": A, "scenarios": {}}
    for sc in ("保守", "樂觀"):
        scope = A["scope_reqs"][sc]
        b = sum(pw(reqs[k])[0] for k in scope)
        e = sum(pw(reqs[k])[1] for k in scope)
        usd_pw = nlb["usd_per_person_week"][sc]
        hourly = nlb["usd_per_employee_hour"][sc]
        adoption = sa["adoption"]["value"][A["adoption"][sc]]
        f = A["failure_rate"][sc]
        meetings_ai = meetings_all * adoption
        attempts = meetings_ai * calls
        model_m = attempts * c_attempt
        fail_m = attempts * f * review
        ongoing_m = nlb["ongoing_pw_per_month"][sc] * usd_pw
        saved_s = A["form_seconds"][sc] * A["saving_ratio"][sc]
        value_m = meetings_ai * saved_s / 3600 * hourly
        build_usd = (b + e) * usd_pw
        cost_12 = build_usd + n * (model_m + fail_m + ongoing_m)
        value_12 = n * value_m
        # 打平：每場用一句話排的會要比填表省幾秒（成本不變，解 value_12 = cost_12）
        breakeven_s = cost_12 / (n * meetings_ai * hourly / 3600)
        out["scenarios"][sc] = {
            "scope": scope, "build_pw": b, "eval_pw": e, "total_pw": b + e, "usd_per_person_week": usd_pw,
            "share_of_optb_must_pw": round((b + e) / (optb_build + optb_eval), 3),
            "build_usd": round(build_usd), "of_which_eval_usd": round(e * usd_pw),
            "adoption": adoption, "meetings_via_ai_per_month": round(meetings_ai, 1),
            "attempts_per_month": round(attempts, 1), "failure_rate": f,
            "monthly_model_usd": round(model_m, 2), "monthly_failure_handling_usd": round(fail_m, 2),
            "monthly_ongoing_eval_usd": round(ongoing_m),
            "seconds_saved_per_meeting": saved_s,
            "monthly_time_value_usd": round(value_m, 2),
            "model_12m_usd": round(n * model_m, 2),
            "cost_12m_usd": round(cost_12), "value_12m_usd": round(value_12),
            "roi_12m": round((value_12 - cost_12) / cost_12, 3),
            "model_share_of_12m_cost": round(n * model_m / cost_12, 4),
            "people_share_of_12m_cost": round((build_usd + n * ongoing_m) / cost_12, 3),
            "failure_share_of_12m_cost": round(n * fail_m / cost_12, 3),
            "breakeven_seconds_saved_per_meeting": round(breakeven_s, 1),
            "cost_12m_share_of_seat_revenue_12m": round(cost_12 / (n * seat_rev_month), 3),
            "retained_revenue_needed_12m_usd_by_margin": {f"{m:.0%}": round(cost_12 / m) for m in (0.5, 0.7, 0.9)},
        }
    # 打平秒數對採用率的敏感度（成本用各檔自己的設定，只換採用率）
    grid = {}
    for sc in ("保守", "樂觀"):
        s = out["scenarios"][sc]
        hourly = nlb["usd_per_employee_hour"][sc]
        row = {}
        for k, adoption in sa["adoption"]["value"].items():
            meetings_ai = meetings_all * adoption
            attempts = meetings_ai * calls
            cost_12 = s["build_usd"] + n * (attempts * c_attempt + attempts * s["failure_rate"] * review + s["monthly_ongoing_eval_usd"])
            row[f"{k} {adoption:.0%}"] = round(cost_12 / (n * meetings_ai * hourly / 3600), 1)
        grid[sc] = row
    out["breakeven_seconds_by_adoption"] = grid
    # 量的敏感度：「每月多人會議」是假設（席位 × 發起人比例 × 每人每月會議數），換成 events.db 量得到的兩個數，
    # 其他設定不變，看 12 個月價值與 ROI 怎麼變（會議室預約不等於要排的會：純線上的會不在裡面，同辦公室的小會不需要排）
    cm = json.loads((LAB / "artifacts" / "cost_model.json").read_text(encoding="utf-8"))
    bl = json.loads((LAB / "artifacts" / "baseline_numbers.json").read_text(encoding="utf-8"))
    rb = bl["queries"]["rebook_by_segment"]
    xtz = next(dict(zip(rb["columns"], r)) for r in rb["rows"] if r[0] == "has_remote_tz" and r[1] == "跨時區")["bookings"]
    volumes = {"假設：席位 × 發起人比例 × 每人每月會議數": meetings_all,
               "events.db：全部預約（每月平均）": cm["monthly_bookings"]["mean"],
               "events.db：跨時區預約（基準期 3 個月平均）": xtz / 3}
    sens = {}
    for name, vol in volumes.items():
        row = {"meetings_per_month": round(vol, 1)}
        for sc in ("保守", "樂觀"):
            s = out["scenarios"][sc]
            hourly = nlb["usd_per_employee_hour"][sc]
            meetings_ai = vol * s["adoption"]
            attempts = meetings_ai * calls
            cost_12 = s["build_usd"] + n * (attempts * c_attempt + attempts * s["failure_rate"] * review + s["monthly_ongoing_eval_usd"])
            value_12 = n * meetings_ai * s["seconds_saved_per_meeting"] / 3600 * hourly
            row[sc] = {"cost_12m_usd": round(cost_12), "value_12m_usd": round(value_12),
                       "roi_12m": round((value_12 - cost_12) / cost_12, 3),
                       "breakeven_seconds": round(cost_12 / (n * meetings_ai * hourly / 3600), 1)}
        sens[name] = row
    out["volume_sensitivity"] = sens
    return out


def table(d: dict) -> str:
    i = d["inputs"]
    L = [f"AI 層（REQ-09）與前提（REQ-06、REQ-07）的人週來自練習 B 的 prioritization.csv（假設）；OPT-B 本身的 Must "
         f"{i['optb_must_pw']['total']:g} 人週（{'、'.join(i['optb_must_pw']['reqs'])}）不算在這份提案裡",
         f"v1 實測（{i['v1_run']}，{i['v1_n']} 題、確定性檢查 {i['v1_det_pass']}/{i['v1_n']}，看過的題目）：每次嘗試 "
         f"${i['v1_cost_per_attempt_usd']}、p50 {i['v1_p50_s']} 秒、p95 {i['v1_p95_s']} 秒、平均輸入 {i['v1_avg_input_tokens']:,} token",
         f"租戶 {i['tenants']} 家、席位 {i['seats']:,}（合成）；每月多人會議 {i['meetings_per_month_all']:,.0f} 場（席位 × 發起人比例 × 每人每月會議數，假設）；"
         f"每月座位營收 ${i['seat_revenue_usd_per_month']:,}",
         f"這個每月會議數是 events.db 每月預約數（基準期平均）的 {i['meetings_over_measured_bookings']} 倍", ""]
    keys = [("total_pw", "AI 層人週（開發＋評測）"), ("share_of_optb_must_pw", "是 OPT-B Must 人週的幾倍"),
            ("build_usd", "一次性人力 $"), ("of_which_eval_usd", "　其中建評測集 $"),
            ("meetings_via_ai_per_month", "每月用一句話排的會"), ("attempts_per_month", "每月模型呼叫"),
            ("monthly_model_usd", "每月模型 $"), ("monthly_failure_handling_usd", "每月失敗處理 $"),
            ("monthly_ongoing_eval_usd", "每月持續評測與抽讀 $"),
            ("seconds_saved_per_meeting", "每場比填表省下的秒數（假設）"), ("monthly_time_value_usd", "每月省下的時間 $"),
            ("model_12m_usd", "12 個月模型 $"), ("cost_12m_usd", "12 個月成本 $"), ("value_12m_usd", "12 個月價值 $"),
            ("roi_12m", "12 個月 ROI"), ("model_share_of_12m_cost", "模型占 12 個月成本"),
            ("failure_share_of_12m_cost", "失敗處理占 12 個月成本"), ("people_share_of_12m_cost", "人力占 12 個月成本"),
            ("breakeven_seconds_saved_per_meeting", "要打平，每場要省幾秒"),
            ("cost_12m_share_of_seat_revenue_12m", "12 個月成本占 12 個月座位營收")]
    L += ["| 項目 | 保守 | 樂觀 |", "|---|---|---|"]
    for k, name in keys:
        a, b = d["scenarios"]["保守"][k], d["scenarios"]["樂觀"][k]
        L.append(f"| {name} | {a:,} | {b:,} |" if isinstance(a, (int, float)) else f"| {name} | {a} | {b} |")
    for sc in ("保守", "樂觀"):
        r = d["scenarios"][sc]["retained_revenue_needed_12m_usd_by_margin"]
        L.append(f"{sc}：12 個月要多留住的營收（＝12 個月成本 ÷ 毛利率，毛利率是假設）" + "、".join(f"毛利 {k} → ${v:,}" for k, v in r.items()))
    L.append("要打平每場要省幾秒，對採用率的敏感度（成本用各檔自己的設定，只換採用率）：")
    for sc, row in d["breakeven_seconds_by_adoption"].items():
        L.append(f"  {sc}：" + "、".join(f"{k} → {v} 秒" for k, v in row.items()))
    L.append("每月要排的會換成 events.db 量得到的數（其他設定不變）：")
    for name, row in d["volume_sensitivity"].items():
        L.append(f"  {name} {row['meetings_per_month']:,} 場／月：" + "；".join(
            f"{sc} 12 個月成本 ${row[sc]['cost_12m_usd']:,}、價值 ${row[sc]['value_12m_usd']:,}、ROI {row[sc]['roi_12m']}、打平要省 {row[sc]['breakeven_seconds']} 秒"
            for sc in ("保守", "樂觀")))
    return "\n".join(L)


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
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(table(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
