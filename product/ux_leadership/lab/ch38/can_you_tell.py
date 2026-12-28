"""停損條件到了那一天，看得出來嗎？
用法：uv run python ch38/can_you_tell.py"""
import csv
import math
from collections import Counter

from scipy.stats import poisson

rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8")))
ATTEMPTS = len({r["attempt"] for r in rows("data/events.csv") if r["event"] == "form_open"})  # 四週
T = Counter(r["ux_id"] for r in rows("data/support_tickets.csv"))                              # 三個月

print("[用比例當停損] 第一個錯是 E-4012 的比例，現況 28.2%，兩組觀察期等長")
for weeks in (1, 2, 4):
    n = ATTEMPTS * weeks / 4
    noise = 1.96 * math.sqrt(2 * 0.282 * 0.718 / n) * 100
    print(f"  看 {weeks} 週（約 {n:.0f} 次）：什麼都沒改也會差到 {noise:.1f} 個百分點；要求降 7.2 個 → {'看得出來' if noise < 7.2 else '看不出來'}")
print("[用客服單張數當停損] 什麼都沒改，張數也剛好少一半以上的機率")
for ux in ("UX-07", "UX-10", "UX-01", "UX-05"):
    m = T[ux] / 3
    print(f"  {ux}：看一個月（平均 {m:.1f} 張）{poisson.cdf(math.floor(m / 2), m):.1%}；看三個月（{T[ux]} 張）{poisson.cdf(T[ux] // 2, T[ux]):.1%}")
