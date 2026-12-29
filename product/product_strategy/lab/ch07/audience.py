"""首頁給誰看？2026 年的新客戶從哪裡進來。再算示範的檢查分不分得出對錯。"""
import sys
from math import comb
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

c = data.customers(); n = c[(c.start_month >= "2026-01")]; chs = ["自助", "業務", "夥伴", "轉介"]
print("[2026 年新客戶從哪裡進來]")
table([[s, *[int(((n.segment == s) & (n.channel == h)).sum()) for h in chs]] for s in data.SEGMENTS], ["", *chs])
print(f"  自助註冊的 {(n.channel == '自助').sum()} 家裡，單店占 {pct((n[n.channel == '自助'].segment == '單店').mean(), 0)}，連鎖 {((n.channel == '自助') & (n.segment == '連鎖')).sum()} 家")

d = data.load("deals"); g = d[d.result == "進行中"]; now = data.MONTHS.index(data.LAST); N = int((g.open_month.map(data.MONTHS.index).rsub(now) <= 6).sum())
if N == 0: sys.exit("沒有可以試講的商機")
at_least = lambda k, p: sum(comb(N, i) * p ** i * (1 - p) ** (N - i) for i in range(k, N + 1))
print(f"[試講 {N} 場] 至少幾場說得出「總部看得到」才算過關；格子是過關的機會")
table([[f"真的有 {p:.0%} 聽得懂", *[pct(at_least(k, p), 0) for k in (4, 6, 8)]] for p in (.2, .4, .6, .8)], ["", "至少 4 場", "至少 6 場", "至少 8 場"])
