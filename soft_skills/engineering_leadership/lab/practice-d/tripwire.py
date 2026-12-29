"""停損條件的誤停與漏停：
  uv run python practice-d/tripwire.py                                          # 有哪些指標可以用、示範
  uv run python practice-d/tripwire.py 指標 第8週 '>' 36 剩下 50                 # 主指標：有效的話剩下幾成（%）
  uv run python practice-d/tripwire.py 平台隊做完的計畫工作 第8週 '<' 14          # 護欄：不用寫剩下
做法：把 4/27～10/25 的 26 週當成籤筒，抽出 N 週拼成一段假的試行期，重複 4,000 次。
主指標　誤停＝其實有效（剩下你寫的比例）卻被叫停；漏停＝其實沒有用卻繼續。
護　欄　誤停＝什麼都沒變卻被叫停；漏停＝真的變差（幅度見 WORSE）卻繼續。
假設：每一週彼此獨立、試行期和過去一樣忙。年底、連假、換人都不在裡面。
"""
import re
import sys
from datetime import timedelta
from functools import lru_cache

import numpy as np

from measure import ME, PLAT, SINCE, UNTIL, asks, deploys, done, hours, prs, rows

WEEKS = [(SINCE + timedelta(weeks=i), SINCE + timedelta(weeks=i + 1)) for i in range((UNTIL - SINCE).days // 7)]
N = 4000
one = lambda q: [1.0] * len(q)
# 名稱: (單位, 每週的值, 怎麼加總, 往哪邊是壞)
MAIN = {
    "第一次有人回": ("天", lambda a, b: [x["silent"] for x in asks() if a <= x["x"]["finished"] < b], "中位", ">"),
    "等平台隊的總天數": ("天", lambda a, b: [x["x"]["blocked_days"] for x in asks() if a <= x["x"]["finished"] < b], "總和", ">"),
    "每件等平台隊幾天": ("天", lambda a, b: [x["x"]["blocked_days"] for x in asks() if a <= x["x"]["finished"] < b], "中位", ">"),
    "計畫工作開始到完成": ("天", lambda a, b: [(x["finished"] - x["started"]).days for x in done(ME, a, b)], "中位", ">"),
    "帳務隊等部署": ("小時", lambda a, b: [hours(x["merged"], x["deployed"]) for x in prs(ME, a, b)], "中位", ">"),
}
GUARD = {
    "平台隊做完的計畫工作": ("件", lambda a, b: one(done(PLAT, a, b)), "總和", "<"),
    "平台隊接到的插單": ("件", lambda a, b: one([x for x in done(PLAT, a, b, False) if x["type"] == "插單"]), "總和", ">"),
    "帳務隊部署失敗": ("次", lambda a, b: one([x for x in deploys(ME, a, b) if x["failed"]]), "總和", ">"),
    "別隊等平台隊的天數": ("天", lambda a, b: [x["blocked_days"] for x in rows("work_items") if x["finished"] and a <= x["finished"] < b and x["team"] not in (ME, PLAT) and x["waiting_on"] == PLAT], "總和", ">"),
}
WORSE = {"平台隊做完的計畫工作": .7, "平台隊接到的插單": 1.5, "帳務隊部署失敗": 2.0, "別隊等平台隊的天數": 2.0}
ALL = {**MAIN, **GUARD}


@lru_cache(None)
def bag(name):
    return [ALL[name][1](a, b) for a, b in WEEKS]


@lru_cache(None)
def totals(name, weeks, factor):
    """抽 N 次、每次 weeks 週，算那段期間的指標。factor＝和現在比變成幾倍。沒有任何一件的那幾次回傳 nan。"""
    pick = np.random.default_rng(22).integers(0, len(WEEKS), (N, 12))[:, :weeks]      # 同一組籤，多條規則才能合起來看
    q, how = bag(name), ALL[name][2]
    if how == "總和":
        s = np.array([sum(w) for w in q])[pick].sum(1)
        if name in GUARD and set(sum(q, [])) == {1.0} and factor != 1:                   # 件數：少的用篩、多的用加，不能出現半件
            r = np.random.default_rng(23)
            return r.binomial(s.astype(int), factor) if factor < 1 else s + r.poisson(s * (factor - 1))
        return s * factor
    out = np.full(N, np.nan)
    for i, row in enumerate(pick):
        if v := [x for j in row for x in q[j]]: out[i] = np.median(v) * factor
    return out


@lru_cache(None)
def fires(name, when, op, limit, factor):
    """when：8＝第 8 週結束看一次；0＝八週裡每週各看那一週，任一週超過就停。回傳 N 個真假。"""
    hit = lambda v: (v > limit) if op == ">" else (v < limit)
    if when: return hit(totals(name, when, factor))
    pick = np.random.default_rng(22).integers(0, len(WEEKS), (N, 12))[:, :8]
    agg = np.array([(sum(w) if ALL[name][2] == "總和" else float(np.median(w)) if w else np.nan) for w in bag(name)]) * factor
    return hit(agg[pick]).any(1)


def errors(name, when, op, limit, left=None):
    """(誤停, 漏停)，0～1。left＝主指標有效時剩下的比例。"""
    good, bad = (left, 1.0) if name in MAIN else (1.0, WORSE[name])
    return float(fires(name, when, op, limit, good).mean()), float(1 - fires(name, when, op, limit, bad).mean())


def together(rules, left):
    """幾條一起掛著，一切順利時至少一條叫停的機會。rules＝[(名稱, 週, 方向, 門檻)]"""
    v = np.zeros(N, bool)
    for name, when, op, limit in rules: v |= fires(name, when, op, limit, left if name in MAIN else 1.0)
    return float(v.mean())


def demo():
    print("[可以用的指標] 現在 8 週大約是多少（10～90 百分位）")
    for name, (unit, _, how, op) in ALL.items():
        t = totals(name, 8, 1.0); lo, mid, hi = np.nanpercentile(t, [10, 50, 90])
        tail = f"變差＝{WORSE[name]:g} 倍" if name in GUARD else "主指標"
        print(f"  {name}（{how}）  {mid:.1f} {unit}（{lo:.1f}～{hi:.1f}）｜{tail}")
    print("[同一個指標，什麼時候看] 等平台隊的總天數，有效的話剩下 50%，門檻＝平常的四分之三")
    for w in (2, 4, 6, 8, 12):
        lim = round(np.mean(totals("等平台隊的總天數", w, 1.0)) * .75)
        a, b = errors("等平台隊的總天數", w, ">", lim, .5); print(f"  第 {w:2d} 週，> {lim:2d} 天   誤停 {a:.0%}   漏停 {b:.0%}")
    a, b = errors("等平台隊的總天數", 0, ">", 6, .5); print(f"  任一週 > 6 天就停   誤停 {a:.0%}   漏停 {b:.0%}")
    print("[同樣第 8 週，換一個指標] 有效的話都剩下 50%，門檻＝平常的四分之三")
    for name in MAIN:
        lim = round(float(np.nanmean(totals(name, 8, 1.0))) * .75, 1); a, b = errors(name, 8, ">", lim, .5); print(f"  {name}，> {lim:g} {MAIN[name][0]}   誤停 {a:.0%}   漏停 {b:.0%}")
    print("[但是改變通常只碰到其中一段] 計畫工作開始到完成，有效的話只剩下 85%")
    a, b = errors("計畫工作開始到完成", 8, ">", 9.5, .85); print(f"  第 8 週，> 9.5 天   誤停 {a:.0%}   漏停 {b:.0%}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: demo(); sys.exit(0)
    ok = len(a) in (4, 6) and a[0] in ALL and re.fullmatch(r"任一週|第\s*([1-9]|1[0-2])\s*週", a[1]) and a[2] in "<>" and re.fullmatch(r"\d+(\.\d+)?", a[3])
    if not ok or (a[0] in MAIN) != (len(a) == 6) or (len(a) == 6 and not (a[4] == "剩下" and a[5].isdigit() and 0 < int(a[5]) < 100)):
        print(__doc__); print("指標：" + "、".join(ALL)); sys.exit(2)
    when = 0 if a[1] == "任一週" else int(re.search(r"\d+", a[1])[0])
    x, y = errors(a[0], when, a[2], float(a[3]), int(a[5]) / 100 if len(a) == 6 else None)
    print(f"{a[0]}｜{a[1]}｜{a[2]} {a[3]}｜誤停 {x:.0%}｜漏停 {y:.0%}")
