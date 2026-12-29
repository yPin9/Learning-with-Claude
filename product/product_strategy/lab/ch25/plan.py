"""排程模擬的共用函式：人週在低／中／高之間抽，每個工作天把產能分給排在前面的項目。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data

START = np.datetime64("2027-01-04")
OFF = np.array(["2027-02-04", "2027-02-05", "2027-02-08", "2027-02-09", "2027-02-10", "2027-03-01", "2027-04-05", "2027-04-06", "2027-04-30"], "datetime64[D]")   # 春節、228 補假、清明前後、勞動節補假
PER_DAY = data.CAPACITY / 12 / 5          # 一季 78 人週 → 每個工作天 1.3 人週
LIMIT = 2.0                               # 一個項目一週最多塞進 2 人週（假設：大約四個人同時做，再多會互相等）
items = data.load("roadmap").set_index("item_id"); promises = data.load("commitments")
need = {r.commit_id: r.item_id.split(";") for r in promises.itertuples()}; due = dict(zip(promises.commit_id, promises.due))


def workday(d):
    """從 1 月 4 日起算，到 d（含當天）有幾個工作天。"""
    return int(np.busday_count(START, np.datetime64(d) + 1, holidays=OFF))


def date(n):
    """第 n 個工作天是哪一天。"""
    return str(np.busday_offset(START, int(np.ceil(n)) - 1, holidays=OFF))


def draw(ids, n=4000, seed=25, weeks=None):
    """每個項目抽 n 次人週（三角分布）。weeks 可以換掉某個項目的（低, 中, 高）。"""
    r = np.random.default_rng(seed); u = {i: r.random(n) for i in [*items.index, *(weeks or {})]}; out = {}
    for i in ids:
        a, m, b = (weeks or {}).get(i) or tuple(items.loc[i, ["weeks_low", "weeks_mid", "weeks_high"]].astype(float)); f = (m - a) / (b - a); x = u[i]
        out[i] = np.where(x < f, a + np.sqrt(x * (b - a) * (m - a)), b - np.sqrt((1 - x) * (b - a) * (b - m)))
    return out


def finish(order, w, reserve=0.0, limit=LIMIT, spread=False, days=260):
    """照 order 的先後每天分配產能，回傳每個項目第幾個工作天做完。spread=True 時，沒做完的項目平均分。"""
    left = np.array([w[i] for i in order]); done = np.full(left.shape, np.inf); cap = PER_DAY - reserve / 60
    for d in range(1, days + 1):
        pool = np.full(left.shape[1], cap)
        if spread: use = np.minimum(np.minimum(left, limit / 5), pool / np.maximum((left > 1e-9).sum(0), 1)); left = left - use
        else:
            for k in range(len(order)): use = np.minimum(np.minimum(left[k], limit / 5), pool); left[k] -= use; pool -= use
        new = (left <= 1e-9) & np.isinf(done); done[new] = d
        if not np.isinf(done).any(): break
    return dict(zip(order, done))


def ontime(fin, commits=None):
    """每筆承諾準時的機率，以及全部準時的機率。承諾要的項目全部做完才算。"""
    ok = {c: np.max([fin[i] for i in need[c]], axis=0) <= workday(due[c]) for c in (commits or need)}
    return {c: float(v.mean()) for c, v in ok.items()}, float(np.all(list(ok.values()), axis=0).mean())


BY_DUE = ["RM-03", "RM-02", "RM-01", "RM-13", "RM-09", "RM-14"]                                        # 照最早到期日排
