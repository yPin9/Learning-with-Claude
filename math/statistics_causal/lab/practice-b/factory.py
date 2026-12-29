"""「外送費先講」實驗的資料工廠。做完練習再讀 WORLDS，那是三份報告的答案。

舊版：外送費到結帳頁才出現。新版：店家列表就寫出來。對象是沒有免運卡的人，一人一列，看分派後 14 天。
沒打開過結帳頁的人，在訂單系統裡沒有紀錄，合併之後 checkouts、orders、spend 都是空值（NaN）。
"""
import functools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

PEOPLE = 526_000                       # 沒有免運卡的活躍使用者
MARGIN = 60                            # 每一單的毛利（NT$，含使用者付的外送費）
COSTS = [("工程與設計，一次付清，攤 52 週", 2_340_000, 52), ("地圖供應商的報價查詢費，每 4 週", 451_200, 4)]  # (項目, NT$, 涵蓋幾週)
ARRIVE = {3: 0.49, 7: 0.79, 10: 0.89, 14: 0.955, 21: 0.99}  # 開放進場幾天，累計進來幾成的人（Ch 10 的形狀）
MAX_SHARE = 0.20                       # 這個月最多能借到兩成的流量
PAST = [-0.021, -0.012, -0.006, -0.001, 0.002, 0.005, 0.008, 0.011, 0.016, 0.022, 0.031, 0.043]  # 過去 12 個介面改動，重新量過的效果（單／人／14 天）
TOL = dict(ticket=0.004, spend=-8.0)   # 容忍幅度：進線率最多多 0.4 個百分點；每人金額最多少 NT$8
BASE_TICKET, SIGMA = 0.030, 0.55       # 平常的進線率；每單金額的對數標準差


def _mu(g, n):
    """n 個沒有卡的人，舊版 14 天的期望單數。辦卡機率和 world.card_observational 相同。"""
    df, need, lam = world._people(g, int(n * 1.2) + 200)
    p = world.expit(-3.0 + 0.55 * np.log1p(df.orders_pre) + 1.05 * need + 0.18 * (df.dist - 1.8) + 0.010 * (df.tenure - 14))
    return (lam / 2)[g.random(len(lam)) > p][:n]


def experiment(n, effect=0.0, harm=0.0, basket=1.0, drop=0.0, seed=0):
    """兩組各約 n 人。effect：每人多幾單；harm：進線率多多少；basket：每單金額變幾倍；drop：新版沒下單的人有幾成沒被記到。"""
    g = np.random.default_rng([77, seed])
    mu, arm = _mu(g, 2 * n), g.integers(0, 2, 2 * n)
    orders = g.poisson(mu * (1 + arm * effect / mu.mean()))
    quit_ = g.poisson(0.72 * mu * np.where(arm == 1, 0.85, 1.0))  # 看到外送費才放棄的次數，新版少一成五
    spend = np.round(g.lognormal(np.log(230), SIGMA, 2 * n) * orders * np.where(arm == 1, basket, 1.0))
    seen = orders + quit_ > 0
    df = pd.DataFrame(dict(user=np.arange(2 * n), arm=arm, checkouts=np.where(seen, orders + quit_, np.nan), orders=np.where(seen, orders, np.nan),
                           spend=np.where(seen, spend, np.nan), ticket=(g.random(2 * n) < BASE_TICKET + arm * harm).astype(int)))
    return df[~((arm == 1) & (orders == 0) & (g.random(2 * n) < drop))].reset_index(drop=True)


def history(n=50_000):
    """上一個 14 天，全部都是舊版。拿來算標準差。"""
    df = experiment(n, seed=1000)
    return df[df.arm == 0].drop(columns="arm").reset_index(drop=True)


N_REPORT = 50_000  # 種子是挑過的，要湊齊三種不同的難題
WORLDS = {"甲": dict(effect=0.036, seed=6), "乙": dict(effect=0.018, seed=8), "丙": dict(effect=0.045, harm=0.010, seed=4)}


def report(name):
    return experiment(N_REPORT, **WORLDS[name])


# ── 給檢查器用：不造人，直接抽「幾單的有幾人」，一秒做幾千次實驗 ─────────
_POP = _mu(np.random.default_rng(5), 200_000)


@functools.lru_cache(None)
def pmf(effect):
    k = np.arange(0, 41)
    grid = np.quantile(_POP, (np.arange(4000) + 0.5) / 4000)  # 4,000 個等分點代表整個母體
    p = stats.poisson.pmf(k, (grid * (1 + effect / _POP.mean()))[:, None]).mean(0)
    return k, p / p.sum()


def arms(n, reps, g, effect=0.0, harm=0.0, basket=1.0):
    """一組 n 人做 reps 次，回傳每個指標的 (總和, 平方和)，可以跨階段相加。"""
    k, p = pmf(effect)
    c = g.multinomial(n, p, reps).astype(float)
    m1 = 230 * basket * np.exp(SIGMA ** 2 / 2)                       # 每單金額的平均
    m2, m4 = m1 ** 2 * np.exp(SIGMA ** 2), m1 ** 4 * np.exp(6 * SIGMA ** 2)
    s = c @ k * m1 + g.normal(size=reps) * np.sqrt(c @ k ** 2 * (m2 - m1 ** 2))
    s2 = c @ k ** 2 * m2 + g.normal(size=reps) * np.sqrt(c @ k ** 4 * (m4 - m2 ** 2))
    t = g.binomial(n, BASE_TICKET + harm, reps).astype(float)
    return dict(orders=(c @ k, c @ k ** 2), ticket=(t, t), spend=(s, np.maximum(s2, s ** 2 / n)))
