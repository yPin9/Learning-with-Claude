"""月費 × 多久要回本 → 找一家客戶最多能花多少；再看現在的兩套動作各花多少。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data, unit
from pslib.fmt import table

A, B, RULE = "2026-01", data.LAST, 12
c = data.customers(); m = data.mrr_matrix(); new = c[(c.start_month >= A) & (c.promo == 0)].copy(); new["fee"] = [m.loc[i, s] for i, s in zip(new.customer_id, new.start_month)]
d = data.load("deals"); pos = {x: i for i, x in enumerate(data.MONTHS)}; w = d[(d.result == "贏") & (d.close_month >= A)]
if w.empty: sys.exit("沒有談成的商機，算不出談判期")
talk = float(np.mean([pos[b] - pos[a] for a, b in zip(w.open_month, w.close_month)]))
def kept(s, months):                                         # 花錢起算：前面 months 個月裡實際收得到幾個月的錢（計入中途離開）
    S = cohorts.survival(c[(c.segment == s) & (c.promo == 0)], 24); k = int(months); return S[:k].sum() + (months - k) * S[k]
print(f"[找一家客戶最多能花多少] 規則：花錢起算 {RULE} 個月內回本；月費用 2026 年新客的起始月費，不含開年半價"); rows, cap = [], {}
for s in data.SEGMENTS:
    fee = new[new.segment == s].fee.mean(); v = unit.margin(fee, s); cap[s] = (v * kept(s, RULE), v * kept(s, RULE - talk))
    rows.append([s, f"{fee:,.0f}", f"{v:,.0f}", f"{cap[s][0]:,.0f}", f"{cap[s][1]:,.0f}"])
table(rows, ["", "起始月費", "每月毛利", "自助：馬上開始收錢", f"業務：先談 {talk:.1f} 個月"])

g = new[new.channel == "業務"]; print(f"[現在的動作實際花多少] 業務通路 {len(g)} 家、共 {g.stores.sum()} 店"); biz = unit.spend(A, B, ["業務"]); rows = []
for name, wt in [("按店數分（本課口徑）", g.stores), ("按家數分", g.stores * 0 + 1), ("一半按家數、一半按店數", g.stores / g.stores.sum() + 1 / len(g))]:
    x = (biz * wt / wt.sum()).groupby(g.segment).mean(); rows.append([name, *[f"{x[s]:,.0f}（{'過' if x[s] <= cap[s][1] else '不過'}，上限的 {x[s] / cap[s][1]:.1f} 倍）" for s in ("多店", "連鎖")]])
table(rows, ["業務動作，一家的成本", "多店", "連鎖"])
self_ = unit.cac(A, B, ["自助"]); print(f"  自助動作一家 {self_:,.0f}：" + "、".join(f"{s} 上限 {cap[s][0]:,.0f}（{'過' if self_ <= cap[s][0] else '不過'}）" for s in data.SEGMENTS if s != "連鎖"))

per = lambda n: biz / n
print(f"[業務動作要多有效率才過] 去年 {biz / 1e4:,.0f} 萬談成 {len(g)} 家；連鎖上限 {cap['連鎖'][1]:,.0f} 元 → 同樣的錢要談成 {biz / cap['連鎖'][1]:.0f} 家；多店上限 {cap['多店'][1]:,.0f} 元 → {biz / cap['多店'][1]:.0f} 家")
print(f"  去年談成的連鎖，起始月費最高 {g[g.segment == '連鎖'].fee.max():,.0f}、中位數 {g[g.segment == '連鎖'].fee.median():,.0f}；按家數的成本 {per(len(g)):,.0f} 元，8.6 個月內要回本，月費至少 {(per(len(g)) / (RULE - talk) + data.SERVICE['連鎖']) / (1 - data.PAY_RATE):,.0f}")
one = unit.spend(A, B, ["業務"], ["業務人員薪資"]) / 4; room = cap["多店"][0] - self_
print(f"[中間那一格：自助進來，再加一個人線上協助] 一個人一年 {one / 1e4:.0f} 萬（業務薪資 ÷ 4 人）；多店上限扣掉自助成本剩 {room:,.0f} 元 → 一年至少要多帶進 {one / room:.0f} 家「本來不會成交」的多店；2026 年全部多店新客 {int((new.segment == '多店').sum())} 家")

HOURS = 1200                                                 # 假設：一個人一年真的花在客戶身上的時數（約 240 天 × 5 小時）
print(f"[換成時數] 假設一個人一年有 {HOURS:,} 小時花在客戶身上，一小時約 {one / HOURS:,.0f} 元")
print("  找一家客戶最多能用掉幾小時的人：" + "、".join(f"{s} {max(0, (cap[s][0] - self_) / (one / HOURS)):.0f}" for s in ("單店", "診所", "多店")) + f"（先扣掉自助成本）、連鎖 {cap['連鎖'][1] / (one / HOURS):.0f}（沒有扣廣告）")

print("[多店從哪裡進來，後來怎樣] 全部年份"); rows = []; k = c[c.segment == "多店"]
for ch in ("自助", "夥伴", "轉介", "業務"):
    q = k[k.channel == ch]; first = np.mean([m.loc[i, s] / n for i, s, n in zip(q.customer_id, q.start_month, q.stores)]); S = cohorts.survival(q, 12)
    rows.append([ch, len(q), int(q.churned.sum()), f"{S[12]:.0%}", f"{first:,.0f}", f"{q.discount.mean():.0%}"])
table(rows, ["", "家數", "已離開", "滿 12 個月還在", "起始月費／店", "平均折扣"])

x = d[d.result != "進行中"].copy(); x["mo"] = [pos[b] - pos[a] for a, b in zip(x.open_month, x.close_month)]; x["size"] = np.select([x.stores <= 8, x.stores <= 15], ["5–8 店", "9–15 店"], "16 店以上")
print("[店多，談得比較久嗎] 結案的商機"); table([[k, len(q), f"{q.mo.mean():.1f} 個月", int((q.result == "贏").sum()), f"{q[q.result == '贏'].mo.mean():.1f} 個月"] for k in ("5–8 店", "9–15 店", "16 店以上") for q in [x[x["size"] == k]]], ["", "結案", "平均多久", "其中談成", "談成的多久"])
