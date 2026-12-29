"""把「不知道」放進現金表：抽一萬種 2027～2029 年，看現金哪個月用完。範圍全部是假設。"""
import numpy as np

from money34 import ARR, CASH, COST, F, W

MONTHS, N = 48, 10_000
LEAVER, NEWCOMER = 153 * W, 150 * W
FIXED = {"基準": (410, 4, 75, 4), "收縮": (410, 10, -152, 5), "成長": (410, 4, 75, 4)}   # 調薪、哪個月、雲端與工具、哪個月（萬）
OUT = f"超過 {MONTHS} 個月"


def run(plan, seed=34, growth=(-.05, .05, .12), leave=(1, 7), big_loss=.25, fill=True):
    """回傳每一種未來裡，現金在第幾個月底變成負的（沒有變負的記成 MONTHS＋1）。"""
    r = np.random.default_rng(seed)
    g = r.triangular(*growth, N)[:, None]                         # 一年的收入成長
    t = np.arange(1, MONTHS + 1)
    rev = ARR * (1 + g * t / 12)
    lost, when = r.random(N) < big_loss, r.integers(1, 13, N)     # 今年內再走一家占 5% 的客戶
    rev = rev - np.where(lost[:, None] & (t >= when[:, None]), .05 * ARR, 0)
    raise_, m1, stuff, m2 = FIXED[plan]
    cost = COST + raise_ * W * (t >= m1) + stuff * W * (t >= m2)
    cost = np.tile(cost, (N, 1)).astype(float)
    rate = r.uniform(*leave, N)                                   # 工程一年走幾位
    for year in range(MONTHS // 12):
        k = r.poisson(rate)
        for j in range(k.max()):
            who = k > j
            go = year * 12 + r.integers(1, 13, N)
            cost -= np.where(who[:, None] & (t >= go[:, None]), LEAVER, 0)
            if plan != "收縮" and fill:
                back = go + r.integers(3, 8, N)                   # 三到七個月補上
                cost += np.where(who[:, None] & (t >= back[:, None]), NEWCOMER, 0)
    if plan == "成長":
        cost += 328 * W * (t >= 7)
    cash = CASH + np.cumsum((rev - cost) / 12, axis=1)
    neg = cash < 0
    return np.where(neg.any(1), neg.argmax(1) + 1, MONTHS + 1), cash


def label(m):
    m = int(round(m))
    return OUT if m > MONTHS else f"{2027 + (m - 1) // 12}-{(m - 1) % 12 + 1:02d}"


if __name__ == "__main__":
    print(f"[假設] 一年收入成長 −5%～12%（最可能 5%）；四分之一機會今年再走一家占 5% 的客戶；工程一年平均走 1～7 位")
    print("[現金用完的月份] 最糟的一成   中間   最好的一成   撐過 24 個月的機會")
    for p in FIXED:
        x, _ = run(p)
        a, b, c = np.percentile(x, (10, 50, 90))
        print(f"  {p}              {label(a)}   {label(b)}   {label(c)}       {np.mean(x > 24):.0%}")
    print("[哪個不知道最要緊] 基準版，一次釘住一個，看「撐過 24 個月」的機會")
    for name, kw in (("收入成長 −5%", dict(growth=(-.051, -.05, -.049))), ("收入成長 5%", dict(growth=(.049, .05, .051))), ("收入成長 12%", dict(growth=(.119, .12, .121))),
                     ("一定再走一家大客戶", dict(big_loss=1)), ("不會再走大客戶", dict(big_loss=0)),
                     ("工程一年走 1 位", dict(leave=(1, 1.01))), ("工程一年走 7 位", dict(leave=(6.99, 7)))):
        x, _ = run("基準", **kw)
        print(f"  {name:12s} 中間 {label(np.median(x))}｜{np.mean(x > 24):.0%}")
