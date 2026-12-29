"""選了 B 之後：哪一個假設錯了，會讓它不再成立？"""
import sys

sys.path.insert(0, ".")
from ch01.options import API_MS, PAGE_MS, WRITES, WRITE_MS, api, api_e, need, option, simulate, views, views_e
from sdlab import case
from sdlab.stats import table

v, a = views + views_e, api + api_e
print("[假設一] 索引讓查詢時間剩幾成？（大象加入後）")
rows = []
for f in (.3, .4, .5, .6, .7):
    o = option("", PAGE_MS * f, API_MS * f); p, rej = simulate(o, v, a)
    rows.append((f"剩 {f:.0%}", f"{need(o, v, a) / case.DB_SLOTS:.0%}", f"{p:,.0f} ms", f"{rej:.0%}"))
table(rows, ["查詢時間", "占用", "p95", "被拒"], right=(1, 2, 3))
limit = (.75 * case.DB_SLOTS * 1000 - WRITES * WRITE_MS - a * API_MS * .4) / (PAGE_MS * .4)
print(f"[觸發條件] 索引如預期時，占用到 75% 是查詢頁每秒 {limit:.0f} 次；現在尖峰 {views:.0f}，加上大象 {v:.0f}")
