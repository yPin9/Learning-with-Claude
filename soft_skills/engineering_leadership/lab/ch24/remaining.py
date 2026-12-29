"""做到一半要改日期：把舊帳的倍數套在「剩下的」估計上。"""
from datetime import date, timedelta

from record import C, pct, ratio

k = next(r for r in C if r["commit_id"] == "K23")
made, today, left = k["made"].date(), date(2026, 11, 6), 25   # left：11/6 重估，剩下的工作五成在 25 天內做完（虛構）
old = [ratio(r) for r in C if r["made"] + timedelta(days=r["actual_days"]) <= k["made"]]
m80, m90 = pct(old, 80), pct(old, 90)
print(f"K23　10/04 答應 {k['promised_days']} 天 → {made + timedelta(days=k['promised_days']):%m/%d}｜工程當時五成 {made + timedelta(days=k['eng_p50_days']):%m/%d}、九成 {made + timedelta(days=k['eng_p90_days']):%m/%d}")
print(f"  當時手上 {len(old)} 件舊帳，換算的九成 {made + timedelta(days=round(k['eng_p50_days'] * m90)):%m/%d}")
print(f"11/06 重估剩下 {left} 天（五成）：五成 {today + timedelta(days=left):%m/%d}｜八成（×{m80:.2f}）{today + timedelta(days=round(left * m80)):%m/%d}｜九成（×{m90:.2f}）{today + timedelta(days=round(left * m90)):%m/%d}")
print(f"實際 {k['actual_days']} 天 → {made + timedelta(days=k['actual_days']):%Y/%m/%d}")
