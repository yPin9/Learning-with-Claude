#!/usr/bin/env python3
"""Ch 9 成本模型：從凍結的 cost run 與 baseline_numbers.json 推每次成功成本、每月成本與 Haiku／Sonnet 的損益兩平點。

不呼叫模型。輸入全部是凍結檔：
  runs/cost_v0_haiku、runs/cost_v0_sonnet、runs/costhard_v0_haiku、runs/costhard_v0_sonnet（results.jsonl + grades.jsonl）
  artifacts/baseline_numbers.json（queries.problem_costs 的每月預約量，合成資料）
其他輸入都是假設值，寫在下面的 ASSUMPTIONS，輸出時原樣帶著，引用時要標「假設」。

公式（f＝失敗率、c＝每次嘗試的模型成本、r＝每筆失敗的處理成本）：
  每次成功成本 = (c + r·f) / (1 − f)            和 scripts/cost.py 的 --review-on fail 相同
  Sonnet 比 Haiku 便宜的條件（只在 f_S < f_H 時可能成立）：
    r > r* = [c_S·(1 − f_H) − c_H·(1 − f_S)] / (f_H − f_S)
  固定 r 時，Sonnet 的失敗率要低到多少才打平：
    f_S* = (H − c_S) / (r + H)，H＝Haiku 的每次成功成本（含 r）
  每月：嘗試數 = 每月預約量 × 採用率 × 每筆預約的呼叫次數
        模型成本 = 嘗試數 × c；失敗處理成本 = 嘗試數 × f × r

用法（在 lab/ 底下）：
  uv run python scripts/cost_model.py            # 印出摘要並寫 artifacts/cost_model.json
  uv run python scripts/cost_model.py --check    # 只比對 artifacts/cost_model.json，不一致時 exit 1
"""
import argparse
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from cost import analyse  # noqa: E402

OUT = LAB / "artifacts" / "cost_model.json"

RUNS = {
    "cost_20": {"label": "cost_20（一般難度）", "haiku": "runs/cost_v0_haiku", "sonnet": "runs/cost_v0_sonnet"},
    "cost_hard_20": {"label": "cost_hard_20（難題）", "haiku": "runs/costhard_v0_haiku", "sonnet": "runs/costhard_v0_sonnet"},
}

ASSUMPTIONS = {
    "review_usd_per_failure": {
        "value": 0.50,
        "note": "假設值：每筆失敗由人處理（使用者改用表單、客服或 PM 覆核）約 2 分鐘 × 時薪 15 美元；和 KEY_NUMBERS §C 用的一樣",
    },
    "review_usd_grid": {"value": [0.0, 0.1, 0.5, 1.0, 2.0], "note": "假設值：敏感度分析用"},
    "adoption": {
        "value": {"保守": 0.10, "中間": 0.25, "樂觀": 0.50},
        "note": "假設值：每月預約裡改用一句話建立的比例；沒有任何資料支持，要等試點量",
    },
    "calls_per_booking": {
        "value": 1.5,
        "note": "假設值：一筆經由一句話成立的預約平均要幾次模型呼叫（追問後的第二次呼叫、送出後放棄的請求都要付錢）；上線後用 EVT-02 的筆數 ÷ EVT-11（created_via = nl）重算",
    },
    "sonnet_failure_grid": {
        "value": [0.10, 0.05, 0.0],
        "note": "假設值：如果 Sonnet 在難題上的失敗率比實測低，損益兩平點在哪裡（實測 Sonnet 沒有比較準）",
    },
}

PRICING_NOTE = ("cost_usd 是 claude -p 回報的 total_cost_usd：依官方價目換算的等值金額（costBasis: list），"
                "以 2026-11 官方價目為準；用訂閱登入時不會逐次計費。claude -p 的 --json-schema 透過結構化輸出工具完成，"
                "num_turns = 2，輸出 token 比直接打 Messages API 多一些；正式產品一次往返，實際每次成本會再低一些（本檔不估這個差距）。")


def r6(x):
    return None if x is None else round(x, 6)


def per_success(c: float, f: float, r: float):
    return None if f >= 1 else (c + r * f) / (1 - f)


def breakeven_r(cH: float, fH: float, cS: float, fS: float):
    """Sonnet 每次成功成本 < Haiku 所需的最低 r；f_S ≥ f_H 時沒有解。"""
    if fS >= fH:
        return None
    return (cS * (1 - fH) - cH * (1 - fS)) / (fH - fS)


def breakeven_fS(cH: float, fH: float, cS: float, r: float):
    """固定 r，Sonnet 失敗率低於這個值才比 Haiku 便宜；負值表示怎樣都追不上。"""
    H = per_success(cH, fH, r)
    return (H - cS) / (r + H)


def monthly_bookings() -> dict:
    d = json.loads((LAB / "artifacts/baseline_numbers.json").read_text(encoding="utf-8"))
    q = d["queries"]["problem_costs"]
    i_m, i_b = q["columns"].index("month"), q["columns"].index("bookings")
    rows = [(r[i_m], r[i_b]) for r in q["rows"]]
    seg = d["queries"]["reach_segments"]
    tenants = max(r[seg["columns"].index("tenants")] for r in seg["rows"])
    return {"source": "artifacts/baseline_numbers.json → queries.problem_costs（sql/problem_costs.sql；合成資料）",
            "scope": f"全體租戶（{tenants} 家），基準期每月 booking_created 筆數的平均",
            "by_month": dict(rows), "mean": sum(b for _, b in rows) / len(rows)}


def build() -> dict:
    r0 = ASSUMPTIONS["review_usd_per_failure"]["value"]
    sets = {}
    for key, s in RUNS.items():
        models = {}
        for m in ("haiku", "sonnet"):
            x = analyse(s[m], 0.0, "none")
            f = 1 - x["success_rate"]
            c = x["cost_per_attempt_usd"]
            models[m] = {
                "run": s[m], "model": x["model"], "n": x["n"], "success": x["success"], "failure_rate": r6(f),
                "failure_rate_upper95_rule_of_three": r6(3 / x["n"]) if x["success"] == x["n"] else None,
                "cost_per_attempt_usd": r6(c),
                "cost_per_success_model_only_usd": r6(per_success(c, f, 0.0)),
                "cost_per_success_with_review_usd": r6(per_success(c, f, r0)),
                "cost_per_success_by_review_usd": {f"{r:.2f}": r6(per_success(c, f, r)) for r in ASSUMPTIONS["review_usd_grid"]["value"]},
                "avg_input_tokens": round(x["avg_input_tokens"]), "avg_output_tokens": round(x["avg_output_tokens"]),
                "p50_s": round(x["p50_ms"] / 1000, 1), "p95_s": round(x["p95_ms"] / 1000, 1),
            }
        h, so = models["haiku"], models["sonnet"]
        cH, fH, cS, fS = h["cost_per_attempt_usd"], h["failure_rate"], so["cost_per_attempt_usd"], so["failure_rate"]
        be = breakeven_r(cH, fH, cS, fS)
        hypo = []
        for fs in ASSUMPTIONS["sonnet_failure_grid"]["value"]:
            if fs < fH:
                hypo.append({"sonnet_failure_rate_hypothetical": fs, "breakeven_review_usd": r6(breakeven_r(cH, fH, cS, fs))})
        fs_star = breakeven_fS(cH, fH, cS, r0) if fH > 0 else None
        sets[key] = {
            "label": s["label"], "haiku": h, "sonnet": so,
            "sonnet_over_haiku_cost_per_attempt": round(cS / cH, 1),
            "breakeven": {
                "observed": ("沒有損益兩平點：Sonnet 每次嘗試比較貴，失敗率也沒有比較低（f_S ≥ f_H），任何覆核成本下 Sonnet 的每次成功成本都比較高"
                             if be is None else f"r* = {be:.6f}"),
                "observed_breakeven_review_usd": r6(be),
                "hypothetical_sonnet_failure_rates": hypo,
                "max_sonnet_failure_rate_to_tie_at_review_usd": ({"review_usd": r0, "value": r6(fs_star)} if fs_star is not None else None),
            },
        }
    mb = monthly_bookings()
    calls = ASSUMPTIONS["calls_per_booking"]["value"]
    h_hard = sets["cost_hard_20"]["haiku"]
    h_norm = sets["cost_20"]["haiku"]
    monthly = {}
    for name, a in ASSUMPTIONS["adoption"]["value"].items():
        attempts = mb["mean"] * a * calls
        row = {"adoption": a, "attempts": round(attempts)}
        for tag, m, f in (("haiku_cost20_failure", h_norm, h_norm["failure_rate"]),
                          ("haiku_cost20_failure_upper95", h_norm, h_norm["failure_rate_upper95_rule_of_three"] or h_norm["failure_rate"]),
                          ("haiku_costhard_failure", h_hard, h_hard["failure_rate"])):
            model_usd = attempts * m["cost_per_attempt_usd"]
            review_usd = attempts * f * ASSUMPTIONS["review_usd_per_failure"]["value"]
            row[tag] = {"failure_rate": f, "cost_per_attempt_usd": m["cost_per_attempt_usd"],
                        "model_usd": round(model_usd, 2), "review_usd": round(review_usd, 2), "total_usd": round(model_usd + review_usd, 2)}
        s_hard = sets["cost_hard_20"]["sonnet"]
        row["sonnet_costhard_failure"] = {
            "failure_rate": s_hard["failure_rate"], "cost_per_attempt_usd": s_hard["cost_per_attempt_usd"],
            "model_usd": round(attempts * s_hard["cost_per_attempt_usd"], 2),
            "review_usd": round(attempts * s_hard["failure_rate"] * ASSUMPTIONS["review_usd_per_failure"]["value"], 2)}
        row["sonnet_costhard_failure"]["total_usd"] = round(row["sonnet_costhard_failure"]["model_usd"] + row["sonnet_costhard_failure"]["review_usd"], 2)
        monthly[name] = row
    return {
        "_notice": "由 scripts/cost_model.py 從凍結檔與 baseline_numbers.json 算出，不要手改。標 assumption 的都是假設值。",
        "generated_by": "uv run python scripts/cost_model.py",
        "pricing_note": PRICING_NOTE,
        "formulas": {
            "cost_per_success": "(c + r·f) / (1 − f)",
            "breakeven_review_usd": "r* = [c_S·(1 − f_H) − c_H·(1 − f_S)] / (f_H − f_S)，只在 f_S < f_H 時有解",
            "max_sonnet_failure_rate_to_tie": "f_S* = (H − c_S) / (r + H)，H = Haiku 含覆核的每次成功成本",
            "monthly_attempts": "每月預約量 × 採用率 × 每筆預約的呼叫次數",
        },
        "assumptions": ASSUMPTIONS,
        "sets": sets,
        "monthly_bookings": {k: (r6(v) if isinstance(v, float) else v) for k, v in mb.items()},
        "monthly": monthly,
    }


def render_text(d: dict) -> str:
    L = []
    for key, s in d["sets"].items():
        L.append(f"[{s['label']}]")
        for m in ("haiku", "sonnet"):
            x = s[m]
            L.append(f"  {x['model']:18} 成功 {x['success']}/{x['n']}  f={x['failure_rate']:.2f}  $/attempt {x['cost_per_attempt_usd']:.5f}  "
                     f"$/success 模型 {x['cost_per_success_model_only_usd']:.5f}  含覆核 $0.50 {x['cost_per_success_with_review_usd']:.5f}")
        L.append(f"  Sonnet／Haiku 每次嘗試成本 {s['sonnet_over_haiku_cost_per_attempt']} 倍")
        b = s["breakeven"]
        L.append(f"  損益兩平（實測）：{b['observed']}")
        for hy in b["hypothetical_sonnet_failure_rates"]:
            L.append(f"    假設 Sonnet 失敗率 {hy['sonnet_failure_rate_hypothetical']:.2f} → 覆核成本 > ${hy['breakeven_review_usd']:.4f}／筆 時 Sonnet 較便宜")
        if b["max_sonnet_failure_rate_to_tie_at_review_usd"]:
            t = b["max_sonnet_failure_rate_to_tie_at_review_usd"]
            L.append(f"    覆核 ${t['review_usd']:.2f}／筆 時，Sonnet 失敗率要低於 {t['value']:.4f} 才打平")
    mb = d["monthly_bookings"]
    L.append(f"[每月] {mb['scope']}：{mb['by_month']} → 平均 {mb['mean']:.1f} 筆；每筆預約 {d['assumptions']['calls_per_booking']['value']} 次呼叫（假設）")
    for name, row in d["monthly"].items():
        a, b, c, s = row["haiku_cost20_failure"], row["haiku_cost20_failure_upper95"], row["haiku_costhard_failure"], row["sonnet_costhard_failure"]
        L.append(f"  {name} 採用率 {row['adoption']:.0%}：{row['attempts']} 次/月｜Haiku 模型 ${a['model_usd']:.2f}；"
                 f"失敗處理 f=0 ${a['review_usd']:.2f}、f≤{b['failure_rate']:.2f} ${b['review_usd']:.2f}、難題 f={c['failure_rate']:.2f} 模型 ${c['model_usd']:.2f}＋${c['review_usd']:.2f}｜"
                 f"Sonnet 難題 模型 ${s['model_usd']:.2f}＋${s['review_usd']:.2f}")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = build()
    text = json.dumps(d, ensure_ascii=False, indent=1, sort_keys=False) + "\n"
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("artifacts/cost_model.json 與凍結檔一致" if same else "artifacts/cost_model.json 和凍結檔算出來的不一致，請重新產生")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(render_text(d))
    return 0


if __name__ == "__main__":
    sys.exit(main())
