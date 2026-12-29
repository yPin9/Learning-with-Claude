"""準時保證的資料工廠。交件之前不要讀：真正的效果、上線的理由、資料壞在哪裡都寫在這裡。

公司、機制、數字都是虛構的。make(seed) 回傳（五份資料, 封著的答案）。
"""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab.truth import Truth  # noqa: E402

REGIONS, WEEKS, START, FIRST, SHOPS, USERS = 40, 40, 28, 12, 4_200, 60_000
MARGIN, COUPON, FIXED, ACTIVE = 60, 50, 600_000, 600_000   # 每單毛利、每張券、全台每四週固定費用、活躍使用者
BADGE = 0.42                                               # 上線的區裡，原本就有幾成的單落在有資格的店
MOVE, NEW, LATE = 0.22, 0.10, 0.080                        # 啟用後：其他店的單有幾成搬過來、多出幾成新單、有保證的店遲到率
FADE = np.r_[np.ones(4), np.linspace(1, .35, 9)[1:], np.full(40, .35)]   # 新鮮感：頭四週全效，第 12 週起剩 35%
expit = lambda v: 1 / (1 + np.exp(-v))  # noqa: E731


def _regions(g, lift):
    """40 區 × 40 週。長得快的區外送員追不上，所以遲到；最近特別糟的時候，單也跟著掉。"""
    hot = g.normal(size=REGIONS)                                                      # 這一區長得多快
    slope = 0.35 + 0.75 * hot + g.normal(0, 0.15, REGIONS)
    e = np.zeros((REGIONS, WEEKS))                                                    # 一時的壞運氣：道路施工、大店同時辦活動
    e[:, 0] = g.normal(0, 3.2, REGIONS)
    for t in range(1, WEEKS):
        e[:, t] = 0.82 * e[:, t - 1] + g.normal(0, 3.2 * np.sqrt(1 - 0.82 ** 2), REGIONS)
    late = 12.5 + 1.6 * hot[:, None] + e + g.normal(0, 0.7, (REGIONS, WEEKS))
    pick = np.argsort(-late[:, START - 4:START].mean(1))[:FIRST]                      # 最近四週遲到最嚴重的 12 區先上
    on = np.zeros(REGIONS, bool)
    on[pick] = True
    t = np.arange(WEEKS)
    live = on[:, None] & (t >= START)
    effect = lift * np.where(t >= START, FADE[np.clip(t - START, 0, None)], 0)
    y = 520 + 42 * g.normal(size=REGIONS)[:, None] + slope[:, None] * t + np.cumsum(g.normal(0, 1.2, WEEKS)) - 1.7 * e + effect * live + g.normal(0, 6.0, (REGIONS, WEEKS))
    r, w = np.meshgrid(np.arange(1, REGIONS + 1), t, indexing="ij")
    df = pd.DataFrame(dict(region=r.ravel(), week=w.ravel(), first=np.repeat(on, WEEKS).astype(int), live=live.ravel().astype(int),
                           late=late.clip(1).round(1).ravel(), y=y.round(1).ravel()))
    return df, on, float(effect[START:].mean())


def _people(g, on):
    """已經上線的 12 區裡抽六萬人，擲銅板決定送不送「準時保證上線了，點這裡啟用」的通知。"""
    n = USERS
    want = g.normal(size=n)                                                           # 多想點外送，沒有欄位
    lam = 2.1 * np.exp(0.95 * want - 0.45)
    pre = g.poisson(lam)
    old_app = g.random(n) < 0.10                                                      # App 太舊，沒有啟用按鈕
    push_off = g.random(n) < expit(-2.55 - 0.75 * want)                               # 關掉推播的人本來就點得少
    u = g.random(n)
    a0 = (u < expit(-2.75 + 0.85 * want)) & ~old_app                                  # 沒通知也會自己啟用
    a1 = (u < expit(-0.60 + 0.55 * want)) & ~old_app & ~push_off | a0                 # 收到通知才啟用
    sent = g.permutation(np.r_[np.zeros(n // 2, int), np.ones(n // 2, int)])
    here, away = g.poisson(BADGE * lam), g.poisson((1 - BADGE) * lam)
    moved, new = g.binomial(away, MOVE), g.poisson(NEW * lam)
    act = np.where(sent == 1, a1, a0)
    badge, other = here + act * (moved + new), away - act * moved
    coupons = g.binomial(badge, LATE) * act
    region = g.choice(np.flatnonzero(on) + 1, n)
    user = 100_001 + g.permutation(n)
    roster = pd.DataFrame(dict(user=user, region=region, sent=sent, push=(~push_off).astype(int), old_app=old_app.astype(int), orders_pre=pre))
    usage = pd.DataFrame(dict(user=user, activated=act.astype(int), orders_badge=badge, orders_other=other, coupons=coupons))
    # 成長團隊整理好的那一份：收不到推播的人只從通知組刪掉；重送的紀錄（多半是用好幾台裝置的重度使用者）又多算一列
    keep = ~(push_off & (sent == 1))
    twice = keep & (sent == 1) & (g.random(n) < np.clip(0.046 * lam, 0, .5))
    rows = np.sort(np.r_[np.flatnonzero(keep), np.flatnonzero(twice)])
    letters = roster.iloc[rows][["user", "region", "sent", "orders_pre"]].assign(activated=act[rows].astype(int), orders=(badge + other)[rows])
    # 系統匯出的使用紀錄也有重送：全部組別都有 2%
    again = np.sort(np.r_[np.arange(n), np.flatnonzero(g.random(n) < 0.02)])
    comp, tot1, tot0 = a1 & ~a0, NEW * lam, lam
    cost = lambda m: float((LATE * (BADGE * lam + (1 - BADGE) * lam * MOVE + NEW * lam))[m].mean())  # noqa: E731
    share = lambda m: float(m.mean())                                                 # noqa: E731
    t = dict(complier=float(tot1[comp].mean()), always=float(tot1[a0].mean()), comp_share=share(comp), always_share=share(a0),
             coupons_c=cost(comp), coupons_a=cost(a0), itt=float((tot1 * comp).mean()),
             gain_badge=float((((1 - BADGE) * MOVE + NEW) * lam)[comp].mean()), base=float(tot0.mean()),
             flow=[float((lam * k).mean()) for k in (a0, comp)])
    return letters.reset_index(drop=True), roster.sort_values("user").reset_index(drop=True), usage.iloc[again].sort_values("user").reset_index(drop=True), t


def _shops(g, on, act):
    """4,200 家店。act：已上線的區裡，啟用的人占全部訂單需求的幾成。"""
    region = 1 + np.arange(SHOPS) % REGIONS
    size = np.exp(g.normal(np.log(480), 0.7, SHOPS))                                  # 前八週的單數
    p = np.clip(g.beta(4.2, 27, SHOPS) + 0.012 * on[region - 1], 0.005, 0.6)
    n8 = g.poisson(size).clip(60)
    late_pre = 100 * g.binomial(n8, p) / n8
    live = on[region - 1]
    badge = live & (late_pre < 10)
    up, down = 1 + act * ((1 - BADGE) * MOVE + NEW) / BADGE, 1 - act * MOVE           # 有標章的店多幾成、沒標章的店被搬走幾成
    drift = np.exp(g.normal(0, 0.11, SHOPS) + 0.0015 * (late_pre - 12))
    base = n8 / 2 * drift
    orders = g.poisson(base * np.where(live, np.where(badge, up, down), 1.0))
    df = pd.DataFrame(dict(shop=np.arange(1, SHOPS + 1), region=region, live=live.astype(int), late_pre=late_pre.round(2), badge=badge.astype(int),
                           orders_pre=(n8 / 2).round(0).astype(int), orders=orders))
    return df, 100 * (up / down - 1), 100 * (up - 1), 100 * (down - 1)


def _build(seed):
    g = [np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(3)]
    # 先量使用者，再把同一套效果放進區與店：一個啟用的人多點的單，三份資料裡是同一件事
    probe = _people(np.random.default_rng(1), np.ones(REGIONS, bool))[3]
    notified = 1 / 6                                                                  # 12 區約 18 萬人，三萬人收到通知
    lift = 250 * (probe["always_share"] * probe["always"] + notified * probe["comp_share"] * probe["complier"])
    regions, on, region = _regions(g[0], lift)
    letters, roster, usage, t = _people(g[1], on)
    act = (probe["flow"][0] + notified * probe["flow"][1]) / probe["base"]
    shops, jump, gain, loss = _shops(g[2], on, act)
    truth = Truth("準時保證", hidden=t, complier=t["complier"], notified=t["itt"], shop_gap=jump, region=region)
    t |= dict(shop_gain=gain, shop_loss=loss, late_effect=0.0, region_first4=lift)
    return dict(regions=regions, shops=shops, letters=letters, roster=roster, usage=usage), truth


@lru_cache(64)
def make(seed=0):
    return _build(seed)
