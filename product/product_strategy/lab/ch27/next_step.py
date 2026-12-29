"""日本案要多少客戶才回本；以及用「願不願意先付錢」當下一步時，過關門檻有多會判錯。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scipy.stats import binom
from pslib import data, portfolio
from pslib.fmt import table

b = portfolio.bets(); r = b.loc["B6"]; cost = (r.cost_low + r.cost_high) / 2; j = data.load("japan_pilot"); jp = j[j.hq_country == "日本"]; fee = jp.mrr.mean()
print(f"[B6] 投入 {cost:.0f} 萬（{r.cost_low}–{r.cost_high}），還要先做 {r.needs}；日本總部的客戶平均月費 {fee:,.0f} 元（{len(jp)} 家）"); rows = []
for name, k in (("照現在的月費", 1), ("月費變兩倍", 2)):
    m = fee * k * (1 - data.PAY_RATE) - data.SERVICE["多店"]
    for stay, q in (("三年都沒有人走", 1.0), ("每半年剩六成", .6 ** (1 / 6))): rows.append([name, stay, f"{cost * 1e4 / sum(m * q ** t for t in range(36)):,.0f}"])
table(rows, ["", "", "第一天就要有幾家"])
ASK, PASS = 12, 4
if not 0 < PASS <= ASK: sys.exit("門檻要在 1 和邀請家數之間")
print(f"[下一步] 找 {ASK} 家總部在日本、每週都要排班的店，請對方先付三個月的錢；至少 {PASS} 家付才往下走"); table([[f"{p:.0%}", *[f"{binom.sf(k - 1, ASK, p):.0%}" for k in (2, PASS, 6)]] for p in (.05, .1, .2, .4, .5)], ["真正願意先付的比例", "門檻 2 家", f"門檻 {PASS} 家", "門檻 6 家"])
