#!/usr/bin/env python3
"""Ch 27 試點計畫的樣本數：事先算「這個試點量得出多大的差」，不看試點結果。

  uv run python scripts/pilot_sample_size.py            # 用基準期的數字算
  uv run python scripts/pilot_sample_size.py --json

只讀 artifacts/baseline_numbers.json 的**基準期**（2026-09～11，合成資料）：比例的基準值、每家租戶每週的
session 與預約筆數。不讀 simulated_pilot（那是試點結果，計畫要在看到結果之前寫好）。只用標準函式庫。

算三件事：
1. 主要指標 MET-02（預約 2 分鐘完成率，以 session 計）：兩組各 K 家、W 週時，能偵測到的最小差距（MDE）。
2. 護欄 MET-10（幽靈預約率）、MET-11（訂錯房重訂率）：要證明「上升不超過容許幅度」（非劣性）每組要幾筆，
   和試點預期的筆數比。
3. 隨機分派的單位是租戶，不是 session：同一家租戶的 session 彼此相關，有效樣本數要除以
   設計效應 DE = 1 + (m − 1) × ICC（m＝每家租戶的平均筆數）。ICC 沒有量過，列三個假設值。
限制：常態近似；把試點期兩組直接比，沒有算差中差（pilot_did.sql 另外扣基準期，變異數會再大一點）。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
from statistics import NormalDist

LAB = pathlib.Path(__file__).resolve().parent.parent
Z = NormalDist().inv_cdf

# 計畫的假設（assumption）
PLAN = {
    "tenants_per_arm": 10,          # 假設：試點每組 10 家（20 家配成 10 對，每對抽一家進 treatment）
    "weeks": 4,                     # 假設：小群體顯示 4 週
    "alpha": 0.05,
    "power": 0.8,
    "icc_grid": [0.0, 0.01, 0.05],  # 假設：租戶內相關係數，沒有量過
    "noninferiority_margin_pp": {"MET-10": 3.0, "MET-11": 1.0},  # PM 的決定：護欄「不得上升」容許的幅度（百分點）
    "baseline_weeks": 13.0,
    "n_tenants_baseline": 36,
}


def n_superiority(p1: float, p2: float, alpha: float, power: float) -> float:
    """兩組比例比較（雙尾），每組需要的樣本數。"""
    pbar = (p1 + p2) / 2
    a = Z(1 - alpha / 2) * math.sqrt(2 * pbar * (1 - pbar))
    b = Z(power) * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))
    return (a + b) ** 2 / (p2 - p1) ** 2


def n_noninferiority(p: float, margin: float, alpha: float, power: float) -> float:
    """非劣性（單尾 alpha），假設兩組真實比例相同，每組需要的樣本數。"""
    return (Z(1 - alpha) + Z(power)) ** 2 * 2 * p * (1 - p) / margin ** 2


def mde(p1: float, n: float, alpha: float, power: float) -> float:
    """每組 n 時能偵測到的最小上升幅度（二分搜尋）。"""
    lo, hi = 1e-6, 1 - p1 - 1e-6
    for _ in range(100):
        mid = (lo + hi) / 2
        if n_superiority(p1, p1 + mid, alpha, power) > n:
            lo = mid
        else:
            hi = mid
    return hi


def build(alpha: float | None = None) -> dict:
    bl = json.loads((LAB / "artifacts" / "baseline_numbers.json").read_text(encoding="utf-8"))
    met = bl["metrics"]
    P = dict(PLAN, alpha=alpha) if alpha is not None else PLAN
    per_tenant_week = lambda den: den / P["baseline_weeks"] / P["n_tenants_baseline"]  # noqa: E731
    out = {"_notice": "由 scripts/pilot_sample_size.py 從 baseline_numbers.json 的基準期算出；PLAN 裡的都是假設或 PM 的決定。",
           "plan": P, "metrics": {}}
    for mid, kind in (("MET-02", "superiority"), ("MET-10", "noninferiority"), ("MET-11", "noninferiority")):
        m = met[mid]
        k, n = m["numerator"], m["denominator"]
        p = k / n
        units_per_arm = per_tenant_week(n) * P["tenants_per_arm"] * P["weeks"]
        m_per_tenant = units_per_arm / P["tenants_per_arm"]
        row = {"name": m["name"], "baseline": {"k": k, "n": n, "p": round(p, 4)},
               "expected_units_per_arm": round(units_per_arm), "units_per_tenant": round(m_per_tenant, 1),
               "by_icc": {}}
        for icc in P["icc_grid"]:
            de = 1 + (m_per_tenant - 1) * icc
            n_eff = units_per_arm / de
            r = {"design_effect": round(de, 2), "effective_n_per_arm": round(n_eff)}
            if kind == "superiority":
                r["mde_pp"] = round(100 * mde(p, n_eff, P["alpha"], P["power"]), 1)
            else:
                margin = P["noninferiority_margin_pp"][mid] / 100
                need = n_noninferiority(p, margin, P["alpha"], P["power"])
                r["margin_pp"] = P["noninferiority_margin_pp"][mid]
                r["needed_effective_n_per_arm"] = round(need)
                r["enough"] = n_eff >= need
                r["weeks_needed"] = round(P["weeks"] * need / n_eff, 1)
            row["by_icc"][f"{icc:g}"] = r
        out["metrics"][mid] = row
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--alpha", type=float, default=None,
                    help="改用別的 alpha（預設 0.05＝非劣性單尾 90%% 區間）；0.025 對應試點計畫判定用的 95%% 區間（2026-12-03 加，Ch 27、Ch 34 引用）")
    a = ap.parse_args()
    d = build(a.alpha)
    if a.json:
        print(json.dumps(d, ensure_ascii=False, indent=1))
        return 0
    P = d["plan"]
    print(f"計畫：每組 {P['tenants_per_arm']} 家租戶 × {P['weeks']} 週；alpha {P['alpha']}、power {P['power']}；"
          f"每組的預期筆數＝基準期每家每週的筆數 × 家數 × 週數（基準期 {P['baseline_weeks']:g} 週、{P['n_tenants_baseline']} 家，合成資料）")
    for mid, r in d["metrics"].items():
        b = r["baseline"]
        print(f"\n{mid} {r['name']}：基準 {b['k']}/{b['n']} = {b['p']*100:.1f}%；每組預期 {r['expected_units_per_arm']} 筆"
              f"（每家約 {r['units_per_tenant']} 筆）")
        for icc, x in r["by_icc"].items():
            if "mde_pp" in x:
                print(f"  ICC {icc:>4}：DE {x['design_effect']:>5}，有效樣本 {x['effective_n_per_arm']:>4}／組 → 能偵測的最小上升 {x['mde_pp']} 個百分點")
            else:
                print(f"  ICC {icc:>4}：DE {x['design_effect']:>5}，有效樣本 {x['effective_n_per_arm']:>4}／組；證明上升不超過 {x['margin_pp']} 個百分點"
                      f"需要 {x['needed_effective_n_per_arm']}／組 → {'夠' if x['enough'] else '不夠'}（約需 {x['weeks_needed']} 週）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
