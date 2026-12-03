#!/usr/bin/env python3
"""週轉換率的變化是不是雜訊（Ch 38）：Wilson 區間、相鄰兩週差距的區間、各週是否一樣的卡方檢定。

  uv run python scripts/ci.py                      # 讀 data/events.db，跑 sql/weekly_conversion_ci.sql 取每週的分子分母
  uv run python scripts/ci.py --db /tmp/x.db --z 1.96 --json

分子分母不手抄：直接執行 sql/weekly_conversion_ci.sql，只取 sessions、converted 兩欄，再用標準函式庫算區間。
- Wilson 區間（score interval）：n 小或 p 靠近 0／1 時比常態近似 p ± z·sqrt(p(1−p)/n) 可靠；常態近似的上下限照抄 SQL 的欄位並列對照。
- 兩週差距的區間：Newcombe（1998）的 hybrid score 法，用兩週各自的 Wilson 上下限組出差距的區間；區間跨過 0 就是「分不出和雜訊的差別」。
- 卡方同質性檢定：只用「滿 7 天」的週，檢查各週轉換率的起伏是否比二項分布的抽樣雜訊大。
限制：把每個 session 當成獨立樣本；同一位使用者、同一家租戶的 session 彼此相關，真正的不確定性比這裡算的大。
"""
from __future__ import annotations

import argparse
import json
import math
import pathlib
import sqlite3
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def wilson(k: int, n: int, z: float) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z / denom * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, center - half), min(1.0, center + half))


def newcombe_diff(k1: int, n1: int, k2: int, n2: int, z: float) -> tuple[float, float, float]:
    """第二週減第一週（p2 − p1）的差距與 Newcombe hybrid score 區間。"""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1, z)
    l2, u2 = wilson(k2, n2, z)
    d = p2 - p1
    low = d - math.sqrt((p2 - l2) ** 2 + (u1 - p1) ** 2)
    high = d + math.sqrt((u2 - p2) ** 2 + (p1 - l1) ** 2)
    return d, low, high


def _gammainc_upper_reg(a: float, x: float) -> float:
    """正規化上不完全 gamma 函數 Q(a, x)（Numerical Recipes 的級數／連分數兩段式）。"""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:  # 級數求 P，再取 1 − P
        ap, s, term = a, 1.0 / a, 1.0 / a
        for _ in range(1000):
            ap += 1
            term *= x / ap
            s += term
            if abs(term) < abs(s) * 1e-15:
                break
        return 1.0 - s * math.exp(-x + a * math.log(x) - gln)
    b = x + 1 - a  # 連分數（Lentz）
    c = 1.0 / 1e-300
    d = 1.0 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def chi2_homogeneity(rows: list[dict]) -> dict:
    k = sum(r["converted"] for r in rows)
    n = sum(r["sessions"] for r in rows)
    p = k / n
    stat = 0.0
    for r in rows:
        e1 = r["sessions"] * p
        e0 = r["sessions"] * (1 - p)
        stat += (r["converted"] - e1) ** 2 / e1 + ((r["sessions"] - r["converted"]) - e0) ** 2 / e0
    df = len(rows) - 1
    return {"weeks": len(rows), "pooled_pct": round(100 * p, 1), "chi2": round(stat, 2), "df": df,
            "p_value": round(_gammainc_upper_reg(df / 2, stat / 2), 4)}


def load_weeks(db: pathlib.Path) -> list[dict]:
    sql = (LAB / "sql" / "weekly_conversion_ci.sql").read_text(encoding="utf-8")
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute(sql)]
    con.close()
    return rows


def pct(x: float) -> float:
    return round(100 * x, 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=pathlib.Path, default=LAB / "data" / "events.db")
    ap.add_argument("--z", type=float, default=1.96, help="1.96＝95%% 區間")
    ap.add_argument("--json", action="store_true", help="輸出 JSON 而不是表格")
    a = ap.parse_args()

    weeks = load_weeks(a.db)
    out_weeks = []
    for r in weeks:
        lo, hi = wilson(r["converted"], r["sessions"], a.z)
        out_weeks.append({"week_start": r["week_start"], "days": r["days"], "sessions": r["sessions"],
                          "converted": r["converted"], "conv_pct": r["conv_pct"],
                          "normal_low": r["ci_low"], "normal_high": r["ci_high"],
                          "wilson_low": pct(lo), "wilson_high": pct(hi), "wilson_width_pp": round(100 * (hi - lo), 1)})
    diffs = []
    for prev, cur in zip(weeks, weeks[1:]):
        d, lo, hi = newcombe_diff(prev["converted"], prev["sessions"], cur["converted"], cur["sessions"], a.z)
        diffs.append({"from": prev["week_start"], "to": cur["week_start"], "diff_pp": round(100 * d, 1),
                      "ci_low_pp": round(100 * lo, 1), "ci_high_pp": round(100 * hi, 1),
                      "excludes_0": lo > 0 or hi < 0})
    full = [r for r in weeks if r["days"] == 7]
    chi = chi2_homogeneity(full)
    result = {"db": str(a.db.name), "z": a.z, "weeks": out_weeks, "week_over_week": diffs,
              "n_comparisons": len(diffs), "n_excluding_0": sum(x["excludes_0"] for x in diffs),
              "expected_by_chance_if_no_change": round(len(diffs) * 0.05, 2) if a.z == 1.96 else None,
              "homogeneity_full_weeks": chi}
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
        return 0

    print(f"# 每週預約轉換率（session 計）與 95% 區間；z = {a.z}；來源 sql/weekly_conversion_ci.sql")
    print(f"{'week_start':<11} {'days':>4} {'sessions':>8} {'conv':>5} {'conv_pct':>8}  {'normal':>13}  {'wilson':>13}  {'寬度pp':>6}")
    for w in out_weeks:
        print(f"{w['week_start']:<11} {w['days']:>4} {w['sessions']:>8} {w['converted']:>5} {w['conv_pct']:>8}  "
              f"{w['normal_low']:>5}–{w['normal_high']:<6}  {w['wilson_low']:>5}–{w['wilson_high']:<6}  {w['wilson_width_pp']:>6}")
    print()
    print("# 相鄰兩週的差距（後一週 − 前一週，百分點）與 Newcombe 95% 區間")
    print(f"{'from':<11} {'to':<11} {'diff_pp':>7}  {'區間':>14}  跨過 0？")
    for x in diffs:
        print(f"{x['from']:<11} {x['to']:<11} {x['diff_pp']:>7}  {x['ci_low_pp']:>6}–{x['ci_high_pp']:<7}  "
              f"{'否（不像雜訊）' if x['excludes_0'] else '是（分不出）'}")
    print()
    print(f"相鄰比較 {result['n_comparisons']} 次，區間不含 0 的 {result['n_excluding_0']} 次；"
          f"就算轉換率完全沒變，95% 區間平均也會有 {result['expected_by_chance_if_no_change']} 次不含 0。")
    print(f"滿 7 天的 {chi['weeks']} 週合併轉換率 {chi['pooled_pct']}%；卡方同質性 χ² = {chi['chi2']}（df = {chi['df']}），p = {chi['p_value']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
