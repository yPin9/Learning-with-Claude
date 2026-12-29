"""三個故事（原因不同）、壞事一起發生的機率、對策要多早開始。相關係數與對策金額是假設。"""
import numpy as np
from scipy.stats import norm
from model import BASE, FLOOR, L, P, SPEND, WAN, first, run
from pslib.fmt import table

w = lambda x: f"{round(float(x) / WAN) + 0:,.0f}"
mr = lambda i: float(L.mrr.loc[i].iloc[-1])
STORY = {
    "照舊": (BASE, ()),
    "甲　連鎖推得動": ({**BASE, "每月新增月費": 125_000, "加店與加購": 38_000, "年繳續約率": .95}, ()),
    "乙　答應的事沒做到": ({**BASE, "每月新增月費": 75_000, "年繳續約率": .87}, [(3, mr(i), mr(i) * 9) for i in (15, 356)]),      # 四月終止，退九個月年費
    "丙　餐飲寒冬": ({**BASE, "每月新增月費": 75_000, "加店與加購": 12_000, "月繳客戶每月流失": .034, "年繳續約率": .84, "新客付年繳的比例": .32}, ()),
}
path = {k: run(p, 18, c) for k, (p, c) in STORY.items()}
print("[三個故事] 月底現金，萬元；都含示範的投資，保留款沒動")
table([[k, *(w(x[t]) for t in (2, 5, 8, 11)), first(x, FLOOR), first(x, 0)] for k, x in path.items()], ["", "3 月", "6 月", "9 月", "12 月", "跌破 300 萬", "用完"])
gap = lambda k, t: (path[k][t] - path["照舊"][t]) / WAN
print("[看得出來嗎] 和照舊的現金差多少，萬元：" + "；".join(f"{k[0]} 3 月 {gap(k, 2):+.0f}、6 月 {gap(k, 5):+.0f}、12 月 {gap(k, 11):+.0f}" for k in list(path)[1:]))

CUST = ["每月新增月費", "月繳客戶每月流失", "年繳續約率", "加店與加購", "新客付年繳的比例"]                         # 同一個景氣、同一個產品會一起影響的


def draw(rho, n=20_000, seed=34):
    """每個參數用三角分布抽；rho 是客戶面五個參數之間「一起變壞」的相關。每個參數自己的分布不變。"""
    if not 0 <= rho < 1: raise ValueError("相關要在 0 到 1 之間")
    r = np.random.default_rng(seed); common = r.normal(size=n); out = {}
    for k, (lo, mid, hi) in P.items():
        z = r.normal(size=n); z = np.sqrt(rho) * common + np.sqrt(1 - rho) * z if k in CUST else z; u = norm.cdf(z)       # u 小＝壞
        f = (mid - lo) / (hi - lo); out[k] = np.where(u < f, lo + np.sqrt(u * f) * (hi - lo), hi - np.sqrt((1 - u) * (1 - f)) * (hi - lo))
    return out


rows, probs = [], []
for rho in (0, .3, .6, .9):
    x = run(draw(rho))[11]; low = np.sort(x)[: len(x) // 20]; probs.append((x < 0).mean()); rows.append([f"{rho:.1f}", f"{np.median(x) / WAN:,.0f}", f"{np.percentile(x, 10) / WAN:,.0f}～{np.percentile(x, 90) / WAN:,.0f}", f"{(x < FLOOR).mean():.0%}", f"{(x < 0).mean():.1%}", f"{low.mean() / WAN:,.0f}"])
print("[一起變壞] 12 月底現金，抽 20,000 次；每個參數自己的範圍都沒有變"); table(rows, ["客戶面的相關", "中位數", "八成落在", "低於 300 萬", "低於 0", "最差 5% 平均"])
if not probs[0] < probs[1] < probs[2]: raise SystemExit("相關變高，歸零的機會卻沒有變大：檢查抽樣的方向")
a, b = draw(0), draw(.6); print("  檢查：每月新增月費的平均 " + "、".join(f"相關 {r}：{d['每月新增月費'].mean():,.0f} 元" for r, d in ((0, a), (.6, b))))

PAY, ADS = float(L.fin.rd.iloc[-1]) / 17, 260_150.0                     # 一位研發一個月（研發費用 ÷ 17 人）；2026 下半年每月廣告費
hire = lambda s: np.array([0 if t < s + 1 else 2 * PAY for t in range(18)]); ads = lambda s: np.array([0 if t < s else .3 * ADS for t in range(18)]); stop = lambda s: np.array([BASE["投資的額外現金"] * SPEND[t] if s <= t < 12 else 0 for t in range(18)])
bad = "丙　餐飲寒冬"; f = lambda k, x: run(*(STORY[k][0], 18), chain_loss=STORY[k][1], extra=x)
print("[對策要多早開始] 在丙的情況下，12 月底現金多多少，萬元；遇缺不補隔月見效")
table([[n] + [w(f(bad, g(m - 1))[11] - path[bad][11]) for m in (2, 4, 7, 10)] for n, g in (("走掉的兩位研發不補人", hire), ("廣告減三成（沒扣掉少來的新客，是上限）", ads), ("薪資串接停在當時的段落", stop))], ["", "2 月", "4 月", "7 月", "10 月"])
print("[示範的安排放進四個故事] 12 月底現金，萬元")
a, b = hire(1), hire(1) + ads(3) + stop(3)
table([[k, w(path[k][11]), w(f(k, a)[11]), w(f(k, b)[11]), first(f(k, b), FLOOR)] for k in path], ["", "什麼都不做", "二月起不補人", "四月再加兩項", "跌破 300 萬（三項都做）"])
