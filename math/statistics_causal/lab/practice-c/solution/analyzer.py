"""參考解答。順序照 Ch 16 的驗屍：先確認這是一張乾淨的表，再看它有沒有照計畫做，最後才打開主指標。"""
import functools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from factory import est  # noqa: E402

LEVEL = 0.95            # 你回傳的區間，自稱幾成
STRICT = 0.001          # 資料品質的警報門檻：每個實驗都要過，所以要嚴
BLOCK_GOOD = 0.08       # 承諾：一份乾淨、值得的報告（factory.KINDS["乾淨，而且值得"]），有多少機會被我擋下來


@functools.lru_cache(None)
def bars(looks):
    """登記要看幾次，就把門檻攤給這幾次（Ch 15 的 alpha 花費）。"""
    return est.gs_bounds(np.array(looks) / looks[-1], 1 - LEVEL, "spend")


def effect(people, metric):
    """新版 − 舊版。每人單數扣掉前期單數（CUPED）；成功率以人為單位算標準誤。"""
    if metric == "每人單數":
        return est.cuped(people.orders, people.orders_pre, people.arm)[0]
    a, b = (people[people.arm == i] for i in (0, 1))
    return est.diff_ratio(a.orders, a.sessions, b.orders, b.sessions)


def place(lo, hi, line):
    """整段在線的上面 1、下面 −1、跨過去 0。"""
    return 1 if lo > line else -1 if hi < line else 0


def analyze(df, plan):
    why, out = [], dict(est=None, lo=None, hi=None)
    say = lambda verdict, *more: out | dict(verdict=verdict, why=why + list(more))

    # 一、這張表乾淨嗎
    people = df.drop_duplicates("user")
    if len(people) < len(df):
        why.append("紀錄重複")                       # 去重之後可以繼續，但要寫出來
    a, b = (people[people.arm == i] for i in (0, 1))
    if est.srm([len(a), len(b)]) < STRICT:
        return say("不可簽", "人數不符")
    if est.diff(a.orders_pre, b.orders_pre).p < STRICT:
        return say("不可簽", "前期不平衡")

    # 二、照計畫做的嗎
    looks, looked = plan["looks"], plan["looked"]
    if looked[-1] < looks[-1] and not set(looked) <= set(looks):
        return say("資料不夠", "沒照計畫看")
    if plan["segment"] and plan["segment"] not in plan["planned_segments"]:
        return say("資料不夠", "臨時分群")
    z = bars(looks)[looks.index(looked[-1])] if looked[-1] in looks else est.stats.norm.ppf(0.5 + LEVEL / 2)
    if plan["segment"]:
        col, value = plan["segment"]
        people = people[people[col] == value]
        a, b = (people[people.arm == i] for i in (0, 1))

    # 三、主指標對打平點，護欄對容忍幅度
    e = effect(people, plan["metric"])
    out |= dict(est=e.est, lo=e.est - z * e.se, hi=e.est + z * e.se)
    t = est.diff_prop(a.ticket.sum(), len(a), b.ticket.sum(), len(b), LEVEL)
    win, guard = place(out["lo"], out["hi"], plan["breakeven"]), -place(t.lo, t.hi, plan["guard"])
    if min(win, guard) < 0:
        return say("不可簽", *["低於打平點"] * (win < 0), *["護欄"] * (guard < 0))
    if min(win, guard) == 0:
        return say("資料不夠", "看不清楚")
    return say("可簽")
