#!/usr/bin/env python3
"""練習 B：AI 排會建議（SCH）的每次成功成本、損益兩平與每月推估。不呼叫模型。

輸入全部是凍結檔：runs/sched_poc_v0（Haiku）、runs/sched_cost_sonnet（Sonnet）的 results.jsonl＋grades.jsonl
（先跑過 grade_scheduler.py）。每次嘗試與每次成功成本用 scripts/cost.py 的 analyse()，數字和 cost.py 一致。
其他輸入都是假設值，寫在 ASSUMPTIONS，輸出時原樣帶著，引用時要標「假設」。

公式（f＝失敗率、c＝每次嘗試的模型成本、r＝每筆失敗的處理成本）：
  每次成功成本 = (c + r·f) / (1 − f)                  和 cost.py 的 --review-on fail 相同
  Sonnet 比 Haiku 便宜的條件（只在 f_S < f_H 時可能成立）：r > r* = [c_S·(1 − f_H) − c_H·(1 − f_S)] / (f_H − f_S)
  固定 r，Haiku 的失敗率要降到多少才比 Sonnet 便宜：f_H* = (S − c_H) / (r + S)，S＝Sonnet 的每次成功成本（含 r）
  每月：嘗試數 = 人數 × 發起人比例 × 每位發起人每月的多人會議數 × 採用率 × 每場會議的呼叫次數
        模型成本 = 嘗試數 × c；失敗處理成本 = 嘗試數 × f × r

用法（在 lab/ 底下）：
  uv run python scripts/sched_cost_model.py            # 印出摘要並寫 artifacts/practice-b/sched_cost_model.json
  uv run python scripts/sched_cost_model.py --check    # 只比對既有的 JSON，不一致時 exit 1
"""
import argparse
import itertools
import json
import pathlib
import sqlite3
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from cost import analyse  # noqa: E402

OUT = LAB / "artifacts" / "practice-b" / "sched_cost_model.json"
RUNS = {"haiku": "runs/sched_poc_v0", "sonnet": "runs/sched_cost_sonnet"}

ASSUMPTIONS = {
    "review_usd_per_failure": {"value": 0.50, "note": "假設值：每筆失敗由人處理約 2 分鐘 × 時薪 15 美元；沿用 Ch 9 cost-model 與 KEY_NUMBERS §C"},
    "review_usd_grid": {"value": [0.0, 0.1, 0.5, 1.0, 2.0], "note": "假設值：敏感度分析用"},
    "tenant_sizes": {"value": {"名錄規模": "directory", "FB-39 租戶": 60, "北辰設計席位": "seats:北辰設計"},
                     "note": "名錄規模＝data/scheduler/directory.json 的人數（合成名錄，只是一個切片）；FB-39 租戶＝練習 A 的 FB-39 自述「我們 60 個人」（單則回饋，未核對）；北辰設計席位＝data/events.db 的 tenants.seats（合成）"},
    "organizer_share": {"value": 0.5, "note": "假設值：會自己發起多人會議的人占全體的比例；沒有資料"},
    "meetings_per_organizer_per_month": {"value": 8, "note": "假設值：每位發起人每月要協調的多人會議數（約每週 2 場）；沒有資料，TH-01 只說「來回好幾輪」"},
    "adoption": {"value": {"保守": 0.10, "中間": 0.25, "樂觀": 0.50}, "note": "假設值：多人會議裡改用 AI 排會建議的比例；沿用 Ch 9 的三檔，沒有資料"},
    "calls_per_meeting": {"value": {"單步 1.5": 1.5, "兩步 3.0": 3.0},
                          "note": "假設值：一場會議平均幾次模型呼叫。1.5 沿用 Ch 9（含追問與放棄）；3.0＝分工後先理解、後端算、再挑選說明的兩步設計再加追問。每次呼叫的成本用 v0 實測（情境是全部人的 free/busy），兩步設計的情境較小，實際每次成本未量"},
    "failure_scenarios": {"value": {"PoC 實測": None, "目標 0.05": 0.05},
                          "note": "PoC 實測＝poc_10 的失敗率，10 題都是刻意的難題，不是流量樣本，會高估；0.05 是假設的分工後目標，沒有量過"},
    "seat_price_twd_per_user_month": {"value": 150, "note": "練習 A 的 FB-39 自述「一個帳號一個月 150 元」（單則回饋，未核對）"},
    "twd_per_usd": {"value": 32.0, "note": "假設匯率，只用來把座位營收換成美元做量級比較"},
}

PRICING_NOTE = ("cost_usd 是 claude -p 回報的 total_cost_usd：依官方價目換算的等值金額（costBasis: list），"
                "以 2026-11 官方價目為準；用訂閱登入時不會逐次計費。--json-schema 讓每次呼叫多一次工具往返（num_turns = 2）。")


def r6(x):
    return None if x is None else round(x, 6)


def per_success(c, f, r):
    return None if f >= 1 else (c + r * f) / (1 - f)


def breakeven_r(cH, fH, cS, fS):
    if fS >= fH:
        return None
    return (cS * (1 - fH) - cH * (1 - fS)) / (fH - fS)


def breakeven_fH(cH, cS, fS, r):
    S = per_success(cS, fS, r)
    return (S - cH) / (r + S)


def resolve_size(v) -> int:
    """tenant_sizes 的值：整數照用；"directory"＝名錄人數；"seats:<租戶名>"＝events.db 的席位數。"""
    if isinstance(v, int):
        return v
    if v == "directory":
        return len(json.loads((LAB / "data/scheduler/directory.json").read_text(encoding="utf-8"))["people"])
    con = sqlite3.connect(f"file:{LAB / 'data/events.db'}?mode=ro", uri=True)
    (n,) = con.execute("SELECT seats FROM tenants WHERE name = ?", (v.split(":", 1)[1],)).fetchone()
    con.close()
    return n


def build() -> dict:
    A = {k: v["value"] for k, v in ASSUMPTIONS.items()}
    A["tenant_sizes"] = {f"{k} {resolve_size(v)} 人": resolve_size(v) for k, v in A["tenant_sizes"].items()}
    r = A["review_usd_per_failure"]
    m = {}
    for name, run in RUNS.items():
        x = analyse(run, r, "fail")
        f = 1 - x["success_rate"]
        m[name] = {"run": run, "model": x["model"], "n": x["n"], "success": x["success"], "failure_rate": r6(f),
                   "cost_per_attempt_usd": r6(x["cost_per_attempt_usd"]),
                   "cost_per_success_model_only_usd": r6(x["model_cost_per_success_usd"]),
                   "cost_per_success_with_review_usd": r6(x["total_cost_per_success_usd"]),
                   "avg_input_tokens": round(x["avg_input_tokens"]), "avg_output_tokens": round(x["avg_output_tokens"]),
                   "p95_s": round(x["p95_ms"] / 1000, 1),
                   "review_grid": {str(rr): r6(per_success(x["cost_per_attempt_usd"], f, rr)) for rr in A["review_usd_grid"]}}
    cH, fH = m["haiku"]["cost_per_attempt_usd"], m["haiku"]["failure_rate"]
    cS, fS = m["sonnet"]["cost_per_attempt_usd"], m["sonnet"]["failure_rate"]
    be = {"sonnet_over_haiku_cost_per_attempt": round(cS / cH, 1),
          "r_star_usd": r6(breakeven_r(cH, fH, cS, fS)),
          "r_star_note": "每筆失敗的處理成本高於 r* 時，以 PoC 實測失敗率計，Sonnet 的每次成功成本低於 Haiku",
          "fH_star_at_review": r6(breakeven_fH(cH, cS, fS, r)),
          "fH_star_note": f"每筆失敗 ${r:.2f} 時，Haiku 的失敗率降到這個值以下，每次成功成本就低於 Sonnet（Sonnet 用 PoC 實測失敗率）"}
    revenue = {}
    for tname, n in A["tenant_sizes"].items():
        revenue[tname] = r6(n * A["seat_price_twd_per_user_month"] / A["twd_per_usd"])
    monthly = []
    for (tname, n), (aname, a), (cname, calls), mname, (fname, fv) in itertools.product(
            A["tenant_sizes"].items(), A["adoption"].items(), A["calls_per_meeting"].items(), RUNS, A["failure_scenarios"].items()):
        f = m[mname]["failure_rate"] if fv is None else fv
        c = m[mname]["cost_per_attempt_usd"]
        meetings = n * A["organizer_share"] * A["meetings_per_organizer_per_month"] * a
        attempts = meetings * calls
        model_usd, review_usd = attempts * c, attempts * f * r
        monthly.append({"tenant": tname, "adoption": aname, "calls": cname, "model": mname, "failure": fname,
                        "failure_rate": r6(f), "meetings": round(meetings, 1), "attempts": round(attempts, 1),
                        "model_usd": r6(model_usd), "review_usd": r6(review_usd), "total_usd": r6(model_usd + review_usd),
                        "model_share_of_seat_revenue": r6(model_usd / revenue[tname]),
                        "total_share_of_seat_revenue": r6((model_usd + review_usd) / revenue[tname])})
    return {"_notice": "由 scripts/sched_cost_model.py 產生，不要手改。成本是等值金額；標「假設」的值都不是量出來的。",
            "pricing_note": PRICING_NOTE, "assumptions": ASSUMPTIONS, "measured": m, "breakeven": be,
            "seat_revenue_usd_per_month": revenue, "monthly": monthly}


def show(d: dict) -> None:
    print("== 實測（PoC 10 題，難題，每題一次）")
    for k, x in d["measured"].items():
        print(f"{x['model']:18} {x['success']}/{x['n']}  $/attempt {x['cost_per_attempt_usd']:.6f}  "
              f"$/success(model) {x['cost_per_success_model_only_usd']:.6f}  $/success(+$0.50) {x['cost_per_success_with_review_usd']:.4f}")
    print("\n== 每筆失敗處理成本 r 的敏感度：每次成功成本（美元）")
    print("| r | " + " | ".join(x["model"] for x in d["measured"].values()) + " |")
    print("|---|" + "---|" * len(d["measured"]))
    for rr in d["assumptions"]["review_usd_grid"]["value"]:
        print(f"| {rr:.2f} | " + " | ".join(f"{x['review_grid'][str(rr)]:.4f}" for x in d["measured"].values()) + " |")
    b = d["breakeven"]
    print(f"\n== 損益兩平\nSonnet 每次嘗試是 Haiku 的 {b['sonnet_over_haiku_cost_per_attempt']} 倍")
    print(f"r* = {b['r_star_usd']}（{b['r_star_note']}）")
    print(f"f_H* = {b['fH_star_at_review']}（{b['fH_star_note']}）")
    print("\n== 座位營收（每月，美元）：" + "、".join(f"{k} {v:.2f}" for k, v in d["seat_revenue_usd_per_month"].items()))
    for calls in d["assumptions"]["calls_per_meeting"]["value"]:
        print(f"\n== 每月推估（{calls}；total＝模型＋失敗處理，美元；括號＝模型成本占座位營收）")
        cols = [(mm, ff) for mm in RUNS for ff in d["assumptions"]["failure_scenarios"]["value"]]
        print("| 租戶 | 採用率 | 會議數 | 嘗試數 | " + " | ".join(f"{mm}・{ff}" for mm, ff in cols) + " |")
        print("|---|---|---|---|" + "---|" * len(cols))
        for tname in d["seat_revenue_usd_per_month"]:
            for aname in d["assumptions"]["adoption"]["value"]:
                rows = {(x["model"], x["failure"]): x for x in d["monthly"]
                        if x["tenant"] == tname and x["adoption"] == aname and x["calls"] == calls}
                x0 = rows[cols[0]]
                cells = [f"{rows[c]['total_usd']:.2f}（{rows[c]['model_share_of_seat_revenue']:.2%}）" for c in cols]
                print(f"| {tname} | {aname} | {x0['meetings']:g} | {x0['attempts']:g} | " + " | ".join(cells) + " |")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = build()
    text = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print(f"{OUT.relative_to(LAB)} 和重新計算的不一致")
            return 1
        print(f"{OUT.relative_to(LAB)} OK")
        return 0
    OUT.write_text(text, encoding="utf-8")
    show(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
