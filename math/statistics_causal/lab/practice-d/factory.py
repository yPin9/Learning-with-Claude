"""兩份報表的資料工廠。做完練習再讀 _life 與 truth：真正的退訂時間、真正的遲到率都在那裡。

公司與數字都是虛構的。訂閱資料有兩種世界：
  steady  首月 1 元進來的人，從頭到尾風險都是 1.6 倍（和 world.card_churn 同一個機制）
  cliff   首月 1 元進來的人，只有第一個月（1 元到期前後）比較會退，撐過去之後和別人一樣
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

MONTHS, PEOPLE, LINE = 18, 6_000, 0.20                          # 看得到幾個月、幾份訂閱、店家合約寫的遲到上限
ACTIONS = {"App 內提醒": 300, "客服主管打電話": 3_000, "派人到店裡看": 8_000}  # 錯怪一家好店的代價（NT$）
MISS = 2_000                                                    # 漏掉一家超標的店，多放一個月的代價（NT$）
GRID = np.r_[0, np.geomspace(1e-4, 400, 4_000)]


def _hazard(t, invite, kind):
    """累積風險：前期單數是平均值的人，到第 t 個月為止累積了多少退訂風險。"""
    h = (t / 14.0) ** 0.80
    return h * np.where(invite == 1, 1.6, 1.0) if kind == "steady" else h + 0.22 * np.minimum(t, 1.0) * invite


def subscriptions(kind="cliff", seed=0, n=PEOPLE):
    """回傳 (df, 真正訂了幾個月)。df 的欄位和 Ch 25 的 card_churn 相同；第二個值現實中看不到。"""
    g = np.random.default_rng([61, seed])
    joined = g.uniform(0, MONTHS, n)
    invite = (g.random(n) < np.where(joined > MONTHS / 2, 0.65, 0.35)).astype(int)
    pre = g.poisson(np.exp(0.8 + 0.6 * g.normal(size=n)))
    need = g.exponential(size=n) / np.exp(-0.08 * pre)          # 這個人撐得住多少累積風險
    life = np.empty(n)
    for k in (0, 1):
        m = invite == k
        life[m] = np.interp(need[m], _hazard(GRID, k, kind), GRID)
    seen = np.minimum(life, MONTHS - joined)
    return pd.DataFrame(dict(user=np.arange(n), joined=joined.round(2), invite=invite, orders_pre=pre, months_seen=np.maximum(seen, 0.01),
                             cancelled=(life <= MONTHS - joined).astype(int))), life


def truth(kind):
    """兩個管道：第 12 個月還在的比例，和頭 12 個月平均訂幾個月。對前期單數的分布取平均。"""
    pre = np.random.default_rng(0).poisson(np.exp(0.8 + 0.6 * np.random.default_rng(1).normal(size=20_000)))
    t, w = np.linspace(0, 12, 241), np.exp(-0.08 * pre)
    out = {}
    for k in (0, 1):
        s = np.array([np.exp(-w * h).mean() for h in _hazard(t, k, kind)])
        out[k] = (s[-1], float(np.sum((s[1:] + s[:-1]) / 2 * np.diff(t))))
    return out


def shops(seed=0):
    """一個月的店家報表。回傳 (df, 真正的遲到率)。"""
    df, t = world.shops(seed=70_000 + seed)
    return df, t.hidden.p.to_numpy()


VISIBLE = dict(subscriptions=("cliff", 5), shops=3)             # 你手上那一份


def mine():
    """練習用的兩張表，不附答案。"""
    return subscriptions(*VISIBLE["subscriptions"])[0], shops(VISIBLE["shops"])[0]
