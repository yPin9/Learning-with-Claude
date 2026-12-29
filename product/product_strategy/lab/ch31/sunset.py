"""徵才的四條路，接下來 12 個月的現金，和「維持原樣」比。人轉不轉得過去是假設，其他用財務表推。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, pnl, portfolio, unit
from pslib.fmt import table

f = data.load("finance_monthly").set_index("month"); d = data.load("direct_costs"); cost = float(d[(d["product"] == "徵才") & (d.month >= "2026-07")].amount.mean())
rev = f.jobs_revenue; person = float(f.rd["2026-12"]) / sum(pnl.PEOPLE.values()); B = portfolio.bets(); CLOSE = float(portfolio.mid(B, "cost")["B9"]); K = 1e4
def ahead(n): y = rev.iloc[-n:].to_numpy(float); a, b = np.polyfit(np.arange(n), y, 1); return np.clip(b + a * np.arange(n, n + 12), 0, None), a
slow, s12 = ahead(12); fast, s6 = ahead(6); keep = lambda y: y * (1 - data.PAY_RATE) - cost
net = (keep(slow).sum() + keep(fast).sum()) / 2 / K; dry = next((i + 1 for i, x in enumerate(keep(fast)) if x < 0), None); dry2 = next((i + 1 for i, x in enumerate(keep(slow)) if x < 0), None)
now = rev.iloc[-1] * (1 - data.PAY_RATE) - cost; full = pnl.product_pnl("人力")["徵才"]["profit"] / 6
print(f"[關掉它，公司每月少賠多少] 報表（照人力分攤）：{full / K:.0f} 萬；如果三個人留在原地：{-now / K:+.1f} 萬（收入 {rev.iloc[-1]:,}，直接成本與手續費 {cost + rev.iloc[-1] * data.PAY_RATE:,.0f}）")
print(f"[收入還在往下] 照近一年每月 {s12:,.0f} 元、照近半年每月 {s6:,.0f} 元；第 {dry2} 個月、第 {dry} 個月起連直接成本都付不出來；12 個月合計約 {net:+.0f} 萬")
bet = lambda k: float(portfolio.mid(B, k)["B8"])


def road(freed, r, closed, close=CLOSE): return freed * person * 12 / K * r - (close + net if closed else 0)
print(f"[四條路，和維持原樣比] 12 個月，萬元；一位研發一個月 {person / K:.1f} 萬；r＝空出來的時間有幾成變成本來要另外花錢的工作")
R = (0, .25, .5, .75, 1); table([[n, *[f"{road(k, r, c):+.0f}" for r in R]] for n, k, c in (("縮成半個人看著", 2.5, False), ("下架", 3, True))], ["", *[f"r＝{r:.0%}" for r in R]])
print(f"  繼續投入（B8）：花 {bet('cost'):.0f}，成功率 {bet('p'):.1%}，成功一年 {bet('annual_gm'):.0f} → 第一年期望 {bet('p') * bet('annual_gm') - bet('cost'):+.0f}")
be = (CLOSE + net) / (3 * person * 12 / K); lo, hi = (B.loc["B9", f"annual_gm_{x}"] / (3 * person * 12 / K) for x in ("low", "high")); print(f"[打平] 下架要 r 超過 {be:.0%} 才比維持原樣好；提案寫的一年 100–200 萬，等於假設 r＝{lo:.0%}–{hi:.0%}")
same = next((x / 100 for x in range(0, 101) if road(3, x / 100, True) >= road(2.5, x / 100, False)), None); print(f"[下架對縮編] 第一年 r 要到 {same:.0%} 才追上；第二年不用再付下架的 {CLOSE:.0f} 萬" if same else "[下架對縮編] 第一年怎麼樣都追不上；差別在第二年")
print("[哪個假設最要緊] 下架，其他放中間（r＝50%）")
rows = [("人轉過去的比例 r（0–100%）", road(3, 0, True), road(3, 1, True)), ("下架的一次性花費（30–60 萬）", road(3, .5, True, 60), road(3, .5, True, 30))]; table([[n, f"{a:+.0f}", f"{b:+.0f}", f"{b - a:.0f}"] for n, a, b in rows], ["", "差的一端", "好的一端", "擺動"])
c = data.customers(); m = data.mrr_matrix()[data.LAST]; live = c[~c.churned]; gm = {s: unit.margin(m[live[live.segment == s].customer_id].mean(), s) for s in data.SEGMENTS}; room = road(3, .5, True)
print(f"[有客戶因此離開呢] r＝50% 時好處 {room:.0f} 萬，等於一年內平均少掉每月 {room / 12:.1f} 萬毛利：{room * K / 12 / gm['單店']:.0f} 家單店，或 {room * K / 12 / gm['連鎖']:.0f} 家連鎖")
wk = 2 * 12 * .5; plan = 65; print(f"[第一季的 {data.CAPACITY} 人週] 13 位工程師裡有 2 位在徵才（本章設定），占 {wk:.0f} 人週；Ch 25 的計畫排了 {plan}。兩位不轉過來：只剩 {data.CAPACITY - wk:.0f}；三月初才轉（剩四週）：{data.CAPACITY - wk + 2 * 4 * .5:.0f}")
