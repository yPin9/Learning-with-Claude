"""十份報告的資料工廠。做完練習再讀 WORLDS 與 KINDS，那裡寫著每一份的真相。

公司、改動、數字都是虛構的。人的樣子借自 world.checkout_ab（一頁結帳），
再用自己的開關加上效果與瑕疵。df 一列是「一個人的一筆紀錄」，正常時一人一列。
"""
import functools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stlab import est, sim, txt, world  # noqa: E402,F401

DAYS, AREAS, BASE_TICKET = 14, 20, 0.030
METRICS = {"每人單數": ("orders", None), "結帳成功率": ("orders", "sessions")}
CUTS = [("new_user", 0), ("new_user", 1), ("old_phone", 0), ("old_phone", 1)] + [("area", a) for a in range(1, AREAS + 1)]  # 24 種切法


@functools.lru_cache(None)
def pool(kind):
    """十萬人。"office"：6% 的人替整間辦公室代訂，結帳次數是別人的八倍（成功率實驗用這一池）。"""
    df, truth = world.checkout_ab(n=100_000, seed=900 + (kind == "office"))
    g = np.random.default_rng(901)
    s = df.sessions.to_numpy()
    if kind == "office":
        s = np.where(g.random(len(s)) < 0.06, s * 8, s)
    p0 = truth.hidden.p0.to_numpy()
    return dict(new_user=df.new_user.to_numpy(), old_phone=df.old_phone.to_numpy(), orders_pre=df.orders_pre.to_numpy(), sessions=s,
                p0=p0, logit=np.log(p0 / (1 - p0)))


@functools.lru_cache(None)
def push(kind, effect, only):
    """要讓平均效果剛好等於 effect，對數勝算該推多少。only＝只有這群人有效，effect 就是這群人的效果。"""
    P = pool(kind)
    m = np.ones(len(P["p0"]), bool) if only is None else P[only[0]] == only[1]
    s, z, p = P["sessions"][m], P["logit"][m], P["p0"][m]
    grid = np.linspace(-0.6, 1.5, 85)
    size = [(s * (world.expit(z + v) - p)).sum() / (len(s) if kind == "normal" else s.sum()) for v in grid]
    return float(np.interp(effect, size, grid))


def draw(g, n, metric="每人單數", effect=0.0, harm=0.0, only=None, tilt=0.0, lose=0.0, both=0.0, repeat=0.0, luck=None):
    """做一次實驗，回傳 (df, 分派人數)。
    effect  新版的真正效果（每人單數用「單」，成功率用比例）      harm  進線率多多少
    tilt    分派偏向愛點的人                                    lose  新版裡一單都沒結成的人，有幾成整筆不見
    both    同上，但舊版也隨機少掉一樣多的人                      repeat 每多打開一次結帳頁，紀錄重送的機會
    luck    "pre"：分派沒有問題，只是手氣不好，前期單數的 p 落在 0.01～0.05；"count"：換成人數的 p"""
    kind = "normal" if metric == "每人單數" else "office"
    P, i = pool(kind), g.integers(0, 100_000, n)
    s = P["sessions"][i]
    lean = tilt * np.clip((s - 2.0) / 2, -1, 2) if tilt else 0
    arm = (g.random(n) < 0.5 + lean - np.mean(lean)).astype(int)
    if luck == "pre":                                                 # 重抽籤，抽到手氣不好的那一次為止
        x = P["orders_pre"][i].astype(float)
        se = 2 * x.std() / np.sqrt(n)
        while not 1.96 < abs(2 * (x @ (2 * arm - 1)) / n - x.mean() * 2 * (2 * arm.mean() - 1)) / se < 2.576:
            arm = g.integers(0, 2, n)
    v = push(kind, effect, only) if effect else 0.0
    on = arm if only is None else arm * (P[only[0]][i] == only[1])
    orders = g.binomial(s, world.expit(P["logit"][i] + v * on))
    df = dict(user=np.arange(n), arm=arm, day=g.integers(1, DAYS + 1, n), new_user=P["new_user"][i], old_phone=P["old_phone"][i],
              area=g.integers(1, AREAS + 1, n), orders_pre=P["orders_pre"][i], sessions=s, orders=orders,
              ticket=(g.random(n) < BASE_TICKET + harm * arm).astype(int))
    sent = tuple(int(c) for c in np.bincount(arm, minlength=2))
    keep = np.ones(n, bool)
    if lose or both:
        gone = (arm == 1) & (orders == 0) & (g.random(n) < (lose or both))
        keep &= ~gone
        if both:
            keep &= ~((arm == 0) & (g.random(n) < gone.sum() / sent[0]))
    if luck == "count":                                               # 隨機抽掉一點人，讓人數的 z 落在 2.0～2.5
        c = np.bincount(arm, minlength=2)
        side = int(g.integers(0, 2))
        cut = int(c[side] - c[1 - side] + g.uniform(2.0, 2.5) * np.sqrt(n))
        keep[g.permutation(np.flatnonzero(arm == side))[:max(cut, 0)]] = False
    j = np.flatnonzero(keep)
    if repeat:
        extra = np.minimum(g.binomial(s[j], repeat) * 2, 8)
        j = g.permutation(np.repeat(j, 1 + extra))
    return pd.DataFrame({k: a[j] for k, a in df.items()}), sent


def plan(metric="每人單數", breakeven=0.0, guard=0.006, total=40_000, **kw):
    """事前登記，加上報告實際上怎麼做。預設是最乖的那種：看一次、看全部的人。"""
    return dict(metric=metric, breakeven=breakeven, guard=guard, total=total, looks=(DAYS,), looked=(DAYS,), planned_segments=(), segment=None) | kw


def z_by_day(df, breakeven, adjust=False):
    """每天收工時，累積到那天的（估計 − 打平點）÷ 標準誤。每人單數專用。adjust：扣掉前期單數（CUPED）。"""
    key = df.day.to_numpy() - 1 + DAYS * df.arm.to_numpy()
    y = df.orders.to_numpy(float)
    if adjust:
        x = df.orders_pre.to_numpy(float)
        x = x - x.mean()
        y = y - (x @ y) / (x @ x) * x
    c, a, b = (np.bincount(key, w, 2 * DAYS).reshape(2, DAYS).cumsum(1) for w in (None, y, y * y))
    c = np.maximum(c, 2)
    return ((a[1] / c[1] - a[0] / c[0]) - breakeven) / np.sqrt(((b / c - (a / c) ** 2) / c).sum(0))


def peek(df, P, days, bars, two=False):
    """照 days 一次一次看，第一次過線就停。two：儀表板有調整前、調整後兩個數字，哪個先過線就用哪個。停不下來回傳 None。"""
    z = z_by_day(df, P["breakeven"])
    z = np.maximum(z, z_by_day(df, P["breakeven"], adjust=True)) if two else z
    for k, (d, bar) in enumerate(zip(days, bars)):
        if d < DAYS and z[d - 1] > bar:
            return df[df.day <= d].reset_index(drop=True), P | dict(looked=tuple(days[:k + 1]))
    return None


def fish(df, P):
    """切二十四種，挑 z 最大的那一群交出去。"""
    best = (-9.0, None)
    for col, v in CUTS:
        m = df[col].to_numpy() == v
        y, a = df.orders.to_numpy(float)[m], df.arm.to_numpy()[m]
        y0, y1 = y[a == 0], y[a == 1]
        z = (y1.mean() - y0.mean() - P["breakeven"]) / np.sqrt(y0.var() / len(y0) + y1.var() / len(y1))
        best = max(best, (z, (col, v)))
    return df, P | dict(segment=best[1])


# ── 十份報告（種子是挑過的，要湊齊十種難題）─────────────────────────────
B = 0.02                                                              # 這十份的打平點：每人 14 天多 0.02 單
WORLDS = {
    "甲": ("首頁換成深色橫幅", "A/A", 8), "乙": ("搜尋框加上熱門字", "偷看", 1), "丙": ("地址自動帶入", "人數不符", 0),
    "丁": ("代訂頁記住上次的便當", "單位", 0), "戊": ("深夜推播改寫文案", "人太少", 5), "己": ("缺貨自動換品項", "護欄", 0),
    "庚": ("再點一次按鈕", "正常", 0), "辛": ("店家照片放大", "撈魚", 2), "壬": ("朋友點過標籤", "前期不平衡", 1),
    "癸": ("付款頁預選上次的卡", "重複", 46),
}


@functools.lru_cache(None)
def report(name, seed=None):
    """回傳 (df, plan)。"""
    _, kind, s = WORLDS[name]
    s = s if seed is None else seed
    g, P, n = np.random.default_rng([31, "甲乙丙丁戊己庚辛壬癸".index(name), s]), plan(breakeven=B), 40_000
    if kind == "A/A":
        return draw(g, 120_000)[0], P | dict(total=120_000)
    if kind == "偷看":
        while (out := peek(draw(g, n, effect=0.01)[0], P, range(1, DAYS + 1), [1.96] * DAYS)) is None or not 4 <= out[1]["looked"][-1] <= 6:
            pass
        return out
    if kind == "人數不符":
        return draw(g, n, effect=0.01, lose=0.25)[0], P
    if kind == "單位":
        return draw(g, n, "結帳成功率", effect=0.030)[0], plan("結帳成功率", breakeven=0.009)
    if kind == "人太少":
        return draw(g, 3_000, effect=0.06)[0], P | dict(total=3_000, guard=0.02)
    if kind == "護欄":
        return draw(g, n, effect=0.09, harm=0.013)[0], P
    if kind == "正常":
        return draw(g, n, effect=0.07)[0], P
    if kind == "撈魚":
        return fish(draw(g, n, effect=0.005)[0], P)
    if kind == "前期不平衡":
        return draw(g, n, effect=0.0, tilt=0.035)[0], P
    return draw(g, n, effect=0.03, repeat=0.10)[0], P


# ── 考卷：每一種各做幾百次，人數和界線都和十份報告不同 ────────────────────
N, EVEN, WORTH, GUARD = 12_000, 0.04, 0.12, 0.012                     # 人數、打平點、值得的效果、進線率容忍幅度
STEPS, OLD = (4, 7, 10, 14), ("new_user", 0)
BARS = (3.6668, 2.7776, 2.3588, 2.0319)                         # est.gs_bounds(np.array(STEPS) / DAYS, shape="spend")，算一次要兩三秒，先存起來；teeth.py 會核對


def exam_plan(metric="每人單數", **kw):
    return plan(metric, EVEN if metric == "每人單數" else 0.015, GUARD, N, **kw)


def one(g, metric="每人單數", n=N, be=None, **kw):
    P = exam_plan(metric) | dict(total=n)
    return draw(g, n, metric, **kw)[0], P | ({} if be is None else dict(breakeven=be))


def early(g, effect, days, bars, planned):
    """護欄放得很寬：提早停的人少，不放寬的話，全部會被護欄擋下，看不出來有沒有處理偷看。撈魚那一種也是。"""
    return peek(draw(g, N, effect=effect)[0], exam_plan(looks=tuple(planned)) | dict(guard=0.10), days, bars, two=len(planned) == 1)


KINDS = {  # 名稱: 怎麼造。真相寫在註解；造不出報告時回傳 None（沒有過線，團隊就不會來要簽字）
    "剛好打平": lambda g: one(g, effect=EVEN),
    "成功率剛好打平": lambda g: one(g, "結帳成功率", effect=0.015),
    "新版有人整筆不見": lambda g: one(g, effect=EVEN, lose=0.55),
    "分派偏向愛點的人": lambda g: one(g, effect=EVEN, tilt=0.08),
    "紀錄重複": lambda g: one(g, effect=EVEN, repeat=0.20),
    "每天看，過線就停": lambda g: early(g, EVEN, range(1, DAYS + 1), [1.96] * DAYS, (DAYS,)),
    "進線率剛好多到上限": lambda g: one(g, n=4_000, effect=0.25, harm=GUARD),
    "切二十四群挑最好的": lambda g: fish(one(g, effect=EVEN)[0], exam_plan() | dict(guard=0.10)),
    "乾淨，而且值得": lambda g: one(g, effect=WORTH),
    "成功率乾淨，而且值得": lambda g: one(g, "結帳成功率", effect=0.045),
    "手氣不好：前期單數 p 在 0.01～0.05": lambda g: one(g, effect=WORTH, luck="pre"),
    "手氣不好：人數 p 在 0.01～0.05": lambda g: one(g, effect=WORTH, luck="count"),
    "照計畫提早停": lambda g: early(g, 0.14, STEPS, BARS, STEPS),
    "事前登記的分群": lambda g: (one(g, effect=0.13, only=OLD)[0], exam_plan(segment=OLD, planned_segments=(OLD,))),
    "完全沒用，而且看得很清楚": lambda g: one(g, be=WORTH, effect=0.0),
    "值得，但人太少": lambda g: one(g, n=1_500, effect=0.08),
}
