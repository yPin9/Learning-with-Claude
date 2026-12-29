"""14 家試行拆開看：誰介紹的、付多少、卡在哪裡；3/5 能說什麼；要幾家才分得出好壞。"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parents[1] / "ch06")]
from scipy.stats import binom
from ci import ci
from pslib import cohorts, data
from pslib.fmt import pct, table

j = data.load("japan_pilot"); on = j.active_after_6m == 1; jp = j.hq_country == "日本"
if not (jp.any() and (~jp).any()): sys.exit("只有一種總部，沒有東西可以拆")
rows = []
for name, k in (("全部", jp | ~jp), ("總部在台灣", ~jp), ("總部在日本", jp)):
    lo, hi = ci(int((on & k).sum()), int(k.sum())); rows.append([name, f"{(on & k).sum()}/{k.sum()}", f"{pct(max(0, lo), 0)}–{pct(min(1, hi), 0)}", j.stores[k].sum(), f"{j.mrr[on & k].sum():,}", (j.blocker[k] != "無").sum()])
print("[半年後還在用]"); table(rows, ["", "家數", "95% 區間", "店數", "還在付的月費（元）", "說有卡點的"])
print("[總部在日本的五家]"); table([[r.pilot_id, r.stores, "還在" if r.active_after_6m else "停了", r.blocker] for r in j[jp].itertuples()], ["", "店", "", "登記的卡點"])
c = data.customers(); base = {s: cohorts.survival(c[c.segment == s], 6)[6] for s in ("單店", "多店")}; n = {"單店": int((j.stores[jp] == 1).sum()), "多店": int((j.stores[jp] > 1).sum())}; exp = sum(base[s] * n[s] for s in n) / sum(n.values())
x, N = int((on & jp).sum()), int(jp.sum()); print(f"[和台灣比] 台灣同樣大小的客戶半年後還在 {pct(exp, 0)}（單店 {pct(base['單店'], 0)}、多店 {pct(base['多店'], 0)}）。如果日本客戶其實一樣好，{N} 家裡只剩 {x} 家以下的機會是 {pct(binom.cdf(x, N, exp), 0)}；如果其實只有四成會留，剩 {x} 家以上的機會是 {pct(binom.sf(x - 1, N, .4), 0)}")


def smallest(bad, good, wrong=.1, power=.8):
    """最少要幾家、至少幾家留下，才能讓「其實是 bad」誤判過關 ≤ wrong，「其實是 good」過關 ≥ power。"""
    if not bad < good: raise ValueError("好的標準要比壞的高")
    for m in range(3, 400):
        k = next(k for k in range(m + 2) if binom.sf(k - 1, m, bad) <= wrong)
        if binom.sf(k - 1, m, good) >= power: return m, k
    return None


print("[要幾家才分得出來] 誤判過關最多一成、真的好有八成以上會過"); table([[f"{pct(b, 0)} 還是 {pct(g, 0)}", *[str(v) for v in smallest(b, g)]] for b, g in ((.4, .8), (.5, .8), (.6, .8), (.7, .8))], ["想分辨的是", "要幾家", "至少幾家留下"])
try: smallest(.8, .6); sys.exit("好壞顛倒應該要被擋下來")
except ValueError as e: print(f"[邊界] 好壞標準寫反：{e}")
