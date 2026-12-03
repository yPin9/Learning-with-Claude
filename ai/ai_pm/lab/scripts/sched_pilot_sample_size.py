#!/usr/bin/env python3
"""練習 D 試點計畫的樣本數：AI 排會建議的 AI 層（treatment）對只有 OPT-B（control），事先算「這個試點量得出多大的差」。

  uv run python scripts/sched_pilot_sample_size.py            # 印出摘要，寫 artifacts/practice-d/pilot_sample_size.json
  uv run python scripts/sched_pilot_sample_size.py --check    # 重算並和現有 JSON 比對（不一致 exit 1）

和 scripts/pilot_sample_size.py（Ch 27，NLB）同一套公式（直接 import 它的 n_superiority、n_noninferiority、mde），
差別在於**排會沒有任何事件資料**：OPT-B 還沒做，events.db 只有會議室預約。所以：
- 量（每家每週有幾場要排的會）用 data/events.db 基準期的跨時區預約（bookings.has_remote_tz = 1）當代理，只看有海外據點的租戶。
  這個代理兩個方向都會偏：純線上的會沒有訂房、不在 bookings 裡（低估）；不是每一筆跨時區預約都是「要協調多人時間」的會（高估）。
- 主要指標「排會完成率」（開始排一場會的 session 裡，最後發出邀請的比例）沒有基準值，列兩個假設值。
- 分派單位是租戶，ITT：treatment 裡只有採用 AI 層的那部分會議受影響，租戶層級的差＝採用率 × 使用者層級的差；
  所以同時印出「使用者層級要多大，租戶層級才量得到」。
- 護欄「邀請後重排率」用 baseline_numbers.json 的跨時區訂錯重訂率（rebook_by_segment，8.87%）當代理基準。
只讀基準期（2026-09～11，合成資料）與凍結的 JSON；不讀 pilot_events（那是 NLB 的模擬試點）。只用標準函式庫。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sqlite3
import statistics
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from pilot_sample_size import mde, n_noninferiority  # noqa: E402

OUT = LAB / "artifacts" / "practice-d" / "pilot_sample_size.json"

PLAN = {
    "tenants_per_arm_grid": [9, 5],   # 9：有海外據點的 19 家配 9 對；5：validation-plan A 只過一半左右時（假設）
    "weeks_grid": [4, 8],
    "alpha": 0.05,
    "power": 0.8,
    "icc_grid": [0.0, 0.01, 0.05],    # 假設：租戶內相關，沒有量過（同 Ch 27）
    "completion_baseline_grid": [0.5, 0.7],  # 假設：只有 OPT-B 時，開始排一場會、最後發出邀請的比例；OPT-B 還沒做，沒有資料
    "adoption_grid": [0.25, 0.5],     # 沿用 sched_cost_model.json 的中間、樂觀檔（假設）
    "rebook_margin_pp": 2.0,          # PM 的決定：護欄「邀請後重排率」容許上升的幅度
    "baseline_weeks": 13.0,
    "overseas_offices": ["Tokyo", "Seoul", "London", "New York"],
}


def build() -> dict:
    P = PLAN
    con = sqlite3.connect(LAB / "data" / "events.db")
    tenants = con.execute("select tenant_id, seats, offices from tenants").fetchall()
    overseas = [t for t, _, offices in tenants if any(o in json.loads(offices) for o in P["overseas_offices"])]
    seats = sum(s for t, s, _ in tenants if t in overseas)
    q = f"select tenant_id, sum(has_remote_tz), count(*) from bookings where tenant_id in ({','.join('?' * len(overseas))}) group by tenant_id"
    per = {t: (x, n) for t, x, n in con.execute(q, overseas).fetchall()}
    con.close()
    xtz = [per.get(t, (0, 0))[0] for t in overseas]
    per_tw = [x / P["baseline_weeks"] for x in xtz]
    mean_tw = sum(xtz) / P["baseline_weeks"] / len(overseas)
    bl = json.loads((LAB / "artifacts" / "baseline_numbers.json").read_text(encoding="utf-8"))
    rb = bl["queries"]["rebook_by_segment"]
    row = next(dict(zip(rb["columns"], r)) for r in rb["rows"] if r[0] == "has_remote_tz" and r[1] == "跨時區")
    p_rebook = row["rebooks"] / row["bookings"]
    out = {"_notice": "由 scripts/sched_pilot_sample_size.py 從 data/events.db 的基準期與 baseline_numbers.json 算出；"
                      "PLAN 裡的都是假設或 PM 的決定。排會沒有事件資料，量用跨時區預約當代理。",
           "plan": P,
           "volume_proxy": {
               "overseas_tenants": len(overseas), "overseas_tenant_ids": overseas, "overseas_seats": seats,
               "cross_tz_bookings": sum(xtz),
               "per_tenant_week_mean": round(mean_tw, 2),
               "per_tenant_week_min": round(min(per_tw), 2), "per_tenant_week_median": round(statistics.median(per_tw), 2),
               "per_tenant_week_max": round(max(per_tw), 2),
           },
           "primary": [], "guardrail": {}}
    for k in P["tenants_per_arm_grid"]:
        for w in P["weeks_grid"]:
            units = mean_tw * k * w
            m = units / k
            for p0 in P["completion_baseline_grid"]:
                for icc in P["icc_grid"]:
                    de = 1 + (m - 1) * icc
                    n_eff = units / de
                    d = mde(p0, n_eff, P["alpha"], P["power"])
                    out["primary"].append({
                        "tenants_per_arm": k, "weeks": w, "units_per_arm": round(units), "baseline": p0, "icc": icc,
                        "design_effect": round(de, 2), "effective_n_per_arm": round(n_eff),
                        "mde_pp": round(100 * d, 1),
                        "user_level_effect_needed_pp": {f"{a:.0%}": round(100 * d / a, 1) for a in P["adoption_grid"]},
                        "user_level_feasible": {f"{a:.0%}": p0 + d / a <= 1 for a in P["adoption_grid"]},
                    })
    margin = P["rebook_margin_pp"] / 100
    need = n_noninferiority(p_rebook, margin, P["alpha"], P["power"])
    g = {"name": "邀請後重排率（代理基準：跨時區訂錯重訂率）", "baseline": {"k": row["rebooks"], "n": row["bookings"], "p": round(p_rebook, 4)},
         "margin_pp": P["rebook_margin_pp"], "needed_effective_n_per_arm": round(need), "by_design": []}
    for k in P["tenants_per_arm_grid"]:
        for w in P["weeks_grid"]:
            units = mean_tw * k * w
            for icc in P["icc_grid"]:
                de = 1 + (units / k - 1) * icc
                n_eff = units / de
                g["by_design"].append({"tenants_per_arm": k, "weeks": w, "icc": icc, "effective_n_per_arm": round(n_eff),
                                       "enough": n_eff >= need, "weeks_needed": round(w * need / n_eff, 1)})
    out["guardrail"] = g
    # 每組家數不同時，要幾週才湊到「每組 9 家 × 8 週」的預期場數（最少樣本）
    target = mean_tw * P["tenants_per_arm_grid"][0] * max(P["weeks_grid"])
    out["min_units_per_arm"] = round(target)
    out["weeks_to_min_units"] = {str(k): round(target / (mean_tw * k), 1) for k in P["tenants_per_arm_grid"]}
    # 同一組設計，4 週比 8 週能偵測的最小上升大多少（百分點）
    rows = {(r["tenants_per_arm"], r["weeks"], r["baseline"], r["icc"]): r["mde_pp"] for r in out["primary"]}
    diffs = [round(rows[(k, min(P["weeks_grid"]), b, i)] - rows[(k, max(P["weeks_grid"]), b, i)], 1)
             for k in P["tenants_per_arm_grid"] for b in P["completion_baseline_grid"] for i in P["icc_grid"]]
    out["mde_gap_short_vs_long_pp"] = {"min": min(diffs), "max": max(diffs)}
    return out


def text(d: dict) -> str:
    P, v = d["plan"], d["volume_proxy"]
    L = [f"有海外據點的租戶 {v['overseas_tenants']} 家、席位 {v['overseas_seats']:,}（合成）；基準期 {P['baseline_weeks']:g} 週跨時區預約 "
         f"{v['cross_tz_bookings']:,} 筆 → 每家每週平均 {v['per_tenant_week_mean']} 筆（最少 {v['per_tenant_week_min']}、中位數 "
         f"{v['per_tenant_week_median']}、最多 {v['per_tenant_week_max']}）。這是要排的會的代理，不是排會的量。",
         f"alpha {P['alpha']}、power {P['power']}；主要指標「排會完成率」沒有基準，列 {P['completion_baseline_grid']}（假設）；"
         f"ICC 沒有量過，列 {P['icc_grid']}（假設）",
         "", "主要指標：能偵測的最小上升（租戶層級，ITT）與使用者層級要多大才量得到（採用率 25%／50%；超過 100% 標「不可能」）"]
    for r in d["primary"]:
        u = "、".join(f"採用 {a} → {x} 個百分點{'' if r['user_level_feasible'][a] else '（不可能）'}"
                     for a, x in r["user_level_effect_needed_pp"].items())
        L.append(f"  每組 {r['tenants_per_arm']} 家 × {r['weeks']} 週（每組 {r['units_per_arm']} 場）基準 {r['baseline']:.0%} ICC {r['icc']:>4}："
                 f"DE {r['design_effect']:>5}、有效 {r['effective_n_per_arm']:>4}／組 → 最小上升 {r['mde_pp']} 個百分點；{u}")
    g = d["guardrail"]
    b = g["baseline"]
    L += ["", f"護欄 {g['name']}：基準 {b['k']}/{b['n']} = {b['p']*100:.2f}%；證明上升不超過 {g['margin_pp']} 個百分點需要有效樣本 "
              f"{g['needed_effective_n_per_arm']}／組"]
    for r in g["by_design"]:
        L.append(f"  每組 {r['tenants_per_arm']} 家 × {r['weeks']} 週 ICC {r['icc']:>4}：有效 {r['effective_n_per_arm']:>4}／組 → "
                 f"{'夠' if r['enough'] else '不夠'}（約需 {r['weeks_needed']} 週）")
    L += ["", f"最少樣本：每組 {d['min_units_per_arm']} 場（每組 {P['tenants_per_arm_grid'][0]} 家 × {max(P['weeks_grid'])} 週的預期值）；"
              + "、".join(f"每組 {k} 家約需 {w} 週" for k, w in d["weeks_to_min_units"].items()),
          f"{min(P['weeks_grid'])} 週比 {max(P['weeks_grid'])} 週能偵測的最小上升大 {d['mde_gap_short_vs_long_pp']['min']}～{d['mde_gap_short_vs_long_pp']['max']} 個百分點（同一組家數、基準、ICC）"]
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    d = build()
    js = json.dumps(d, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == js
        print("OK" if same else "DIFF", OUT.relative_to(LAB))
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(js, encoding="utf-8")
    print(text(d))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
