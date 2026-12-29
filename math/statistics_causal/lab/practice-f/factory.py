"""三份報告的資料工廠。交件之前不要讀：真正的效果寫在這裡。

公司、機制、數字都是虛構的。每個函式回傳 (df, truth)，df 是作者拿到的檔案，truth 封著答案。
"""
import numpy as np
import pandas as pd

expit = lambda v: 1 / (1 + np.exp(-v))  # noqa: E731


def ride(seed=3, n=3_200, weeks=12, stations=8):
    """甲：新外送員報到，每站每週抽一半的人，由資深外送員陪跑三天。一列一位新人，離職的人單數是 0。"""
    g = np.random.default_rng(seed)
    station, week = g.integers(1, stations + 1, n), g.integers(1, weeks + 1, n)
    lot = g.random(n)
    rank = pd.Series(lot).groupby([station, week]).rank(method="first").to_numpy()
    size = pd.Series(lot).groupby([station, week]).transform("size").to_numpy()
    ride = (rank <= size // 2 + (size % 2) * (g.random(n) < 0.5)).astype(int)
    exp = np.where(g.random(n) < 0.55, 0, g.gamma(1.6, 7.0, n)).round(0)            # 以前在別家跑過幾個月
    scooter = (g.random(n) < 0.78).astype(int)
    drive = g.normal(size=n)                                                          # 多想跑，沒有欄位
    skill = 0.02 * exp + 0.25 * scooter + g.normal(0, 0.06, stations)[station - 1]
    e_hours, noise = g.normal(0, 7.0, n), g.normal(size=n)
    hours = lambda d: np.clip(30 + 9.0 * drive + 8 * skill + 5.5 * d + e_hours, 0, 84)            # noqa: E731  報到後 14 天的在線時數
    u_quit = g.random(n)

    def orders(d, h=None):
        h = hours(d) if h is None else h                                              # h：把起步時數固定在別的值，用來拆出「不經過起步時數」的那一部分
        stay = u_quit < expit(0.35 + 0.050 * (h - 30) + 0.15 * drive)
        level = 205 + 4.4 * (h - 30) + 14 * drive + 40 * skill + 14 * d + 60 * noise
        return np.where(stay, np.clip(level, 0, None), 0).round(0)

    y0, y1 = orders(0), orders(1)
    df = pd.DataFrame(dict(rider=np.arange(1, n + 1), station=station, week=week, ride=ride, exp=exp, scooter=scooter,
                           start_hours=np.where(ride, hours(1), hours(0)).round(1), orders=np.where(ride, y1, y0)))
    return df, dict(effect=float((y1 - y0).mean()), direct=float((orders(1, hours(0)) - y0).mean()), hours=float((hours(1) - hours(0)).mean()))


SHARE = np.array([[.12, .20, .45], [.30, .45, .70], [.60, .75, .88]])                 # 客服系統的派工比例：金額 × 時段
REFUSE = np.array([[.045, .055, .080], [.075, .095, .140], [.130, .160, .230]])       # 沒打電話時的棄單率


def call(seed=5, n=40_000):
    """乙：貨到付款大單，出餐前先打電話確認。打不打由系統照金額級距與時段的比例抽。一列一張單。"""
    g = np.random.default_rng(seed)
    band = g.choice(3, n, p=[.56, .31, .13])
    slot = g.choice(3, n, p=[.34, .47, .19])
    people = 26_000
    flaky = g.normal(size=people)                                                     # 這位客人多容易棄單
    who = g.integers(0, people, n)
    phoned = (g.random(n) < SHARE[band, slot]).astype(int)
    base = np.log(REFUSE / (1 - REFUSE))[band, slot] + 0.7 * flaky[who] - 0.22
    p0, p1 = expit(base), expit(base - 0.62)
    u = g.random(n)
    refused = u < np.where(phoned, p1, p0)
    before = (g.random(n) < expit(-2.6 + 0.7 * flaky[who] + 0.25 * band)).astype(int)  # 前半年棄過單嗎，跟這次打不打電話無關
    lost = g.random(n) < 0.007
    df = pd.DataFrame(dict(order=np.arange(1, n + 1), customer=who + 1, band=band, slot=slot, phoned=phoned, refused_before=before,
                           refused=np.where(lost, np.nan, refused.astype(float))))
    e = 100 * (p1 - p0)
    return df, dict(effect=float(e.mean()), uncalled=float(e[phoned == 0].mean()), low=float(e[band == 0].mean()))


def locker(seed=11, regions=40, weeks=44, start=28, installed=16, effect=4.0, drift=0.95):
    """丙：辦公大樓自取櫃，第 28 週裝進 16 區。y 是每千位活躍使用者每週幾單。"""
    g = np.random.default_rng(seed)
    pull = g.normal(size=regions)                                                     # 這一區的辦公人口長得多快，沒有欄位
    order = np.argsort(-(pull + 0.45 * g.normal(size=regions)))                       # 大樓好談的區，多半也是正在長的區
    on = np.zeros(regions, bool)
    on[order[:installed]] = True
    slope = 0.30 + drift * (pull - pull[~on].mean()) / (pull[on].mean() - pull[~on].mean()) + g.normal(0, 0.10, regions)
    t = np.arange(weeks)
    level = 520 + 45 * g.normal(size=regions)
    shock = np.cumsum(g.normal(0, 2.0, weeks)) * 0.6 + 6 * np.sin(2 * np.pi * t / 52)
    live = on[:, None] & (t >= start)
    y = level[:, None] + slope[:, None] * t + shock + effect * live + g.normal(0, 6.5, (regions, weeks))
    r, w = np.meshgrid(np.arange(1, regions + 1), t, indexing="ij")
    df = pd.DataFrame(dict(region=r.ravel(), week=w.ravel(), locker=np.repeat(on, weeks).astype(int), live=live.ravel().astype(int), y=y.ravel().round(1)))
    return df, dict(effect=effect, drift=float(slope[on].mean() - slope[~on].mean()))
