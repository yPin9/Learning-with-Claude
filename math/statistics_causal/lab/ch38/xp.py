"""迷你實驗平台：定義 → 指派 → 檢查 → 分析 → 登記。每一步都是純函式，同樣的輸入得到同樣的輸出。"""
import hashlib
import json
import sys
from pathlib import Path
from typing import NamedTuple

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401


# ── 1 定義：全公司只有這一份 ──────────────────────────────────
class Metric(NamedTuple):
    num: str            # 分子欄位
    den: str | None     # 分母欄位；None 代表「每人」
    unit: str           # 報表上的單位
    version: int        # 改定義就加一，舊實驗維持舊版


METRICS = {
    "每人單數": Metric("orders", None, "單", 1),
    "結帳成功率": Metric("orders", "sessions", "百分點", 2),
}


class Plan(NamedTuple):
    key: str            # 實驗代號，也是分桶的鹽
    metric: str
    looks: tuple        # 哪幾天可以看主指標；最後一個是結束日
    worth: float        # 打平點
    guess: float        # 提案人事前猜的效果


# ── 2 指派：同一個人永遠同一組，不同實驗互不相干 ──────────────
def salt(key):
    return key


def assign(key, users):
    s = salt(key)
    return np.array([hashlib.sha256(f"{s}:{u}".encode()).digest()[0] & 1 for u in users])


# ── 3 檢查：不通過就不給看結果 ────────────────────────────────
def dedupe(rows):
    """同一個人只留第一列。"""
    keep = np.zeros(len(rows["user"]), bool)
    keep[np.unique(rows["user"], return_index=True)[1]] = True
    return {k: v[keep] for k, v in rows.items()}


def srm_ok(arm):
    return est.srm(np.bincount(arm, minlength=2)) >= 0.0005


def loss_ok(served, users):
    """分到組的人裡，有幾成沒出現在紀錄裡？兩組要差不多。served 是伺服器端記下的分派名單。"""
    arm, kept = served["arm"], np.isin(served["user"], users)
    gone, n = np.bincount(arm[~kept], minlength=2), np.bincount(arm, minlength=2)
    return gone.sum() == 0 or est.diff_prop(gone[0], n[0], gone[1], n[1]).p >= 0.0005


# ── 4 分析 ────────────────────────────────────────────────────
def per_user(rows, m, pre=""):
    """把指標變成一人一個數字。比率先線性化（Ch 12），平均差就約等於比率差。"""
    y = rows[m.num + pre].astype(float)
    if m.den is None:
        return y
    d = rows[m.den + pre].astype(float)
    return 100 * (y - y.sum() / d.sum() * d) / d.mean()


def covariate(rows, m):
    """CUPED 的 X：同一個指標的前期值，分派之前就固定了（Ch 14）。"""
    return per_user(rows, m, "_pre")


def cuped(y, x):
    return y - np.cov(y, x)[0, 1] / x.var(ddof=1) * (x - x.mean())


def stderr(left, y, arm):
    return np.sqrt(left[arm == 0].var(ddof=1) / (arm == 0).sum() + left[arm == 1].var(ddof=1) / (arm == 1).sum())


def compare(rows, m):
    y, arm = per_user(rows, m), rows["arm"]
    left = cuped(y, covariate(rows, m))
    return left[arm == 1].mean() - left[arm == 0].mean(), stderr(left, y, arm)


def bounds(info):
    """中途看幾次、門檻多高，由計畫的 looks 決定（Ch 15 的 alpha 花費）。"""
    return est.gs_bounds(info, shape="spend")


class Result(NamedTuple):
    state: str          # "擋下"、"有差"、"看不出來"
    why: str
    day: int
    gap: float
    se: float
    p: float


def analyze(rows, plan, served, cut=None):
    """原始紀錄 ＋ 計畫 ＋ 分派名單 → 結果。沒過檢查時，數字一律是 NaN。"""
    m, rows = METRICS[plan.metric], dedupe(rows)
    n = np.bincount(rows["arm"], minlength=2)
    for ok, why in ((srm_ok(rows["arm"]), "人數不像一半一半"), (loss_ok(served, rows["user"]), "兩組流失的比例不同")):
        if not ok:
            return Result("擋下", f"{why}（{n[0]:,} 比 {n[1]:,}）", plan.looks[-1], *[np.nan] * 3)
    seen = [rows["day"] <= d for d in plan.looks]
    cut = bounds([s.mean() for s in seen]) if cut is None else cut
    for d, s, c in zip(plan.looks, seen, cut):
        gap, se = compare({k: v[s] for k, v in rows.items()}, m)
        if abs(gap / se) >= c:
            break
    hit = abs(gap / se) >= c
    return Result("有差" if hit else "看不出來", f"|z| {abs(gap / se):.2f}，門檻 {c:.2f}", d, gap, se, 2 * est.stats.norm.sf(abs(gap / se)))


# ── 5 登記：贏的輸的都寫 ──────────────────────────────────────
def record(plan, r, rows):
    code = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:8]
    body = dict(key=plan.key, metric=f"{plan.metric} v{METRICS[plan.metric].version}", guess=plan.guess, worth=plan.worth,
                looks=plan.looks, code=code, people=int(len(np.unique(rows["user"]))), rows=int(len(rows["user"])), state=r.state, why=r.why,
                stop_day=int(r.day), gap=None if np.isnan(r.gap) else round(float(r.gap), 3), se=None if np.isnan(r.se) else round(float(r.se), 3))
    return json.dumps(body, ensure_ascii=False)
