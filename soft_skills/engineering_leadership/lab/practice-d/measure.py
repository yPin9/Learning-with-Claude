"""帳務隊的數字，每個都有編號：uv run python practice-d/measure.py [M07 ...]
你站在 2026-11-13 傍晚，那天之後才完成的事都不算。等待拆成四段（scenario/asks.csv）是虛構的人工標記。
"""
import csv
import sys
from datetime import datetime as D
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ch22")]
from ellab import data                                             # noqa: E402
from ellab.data import AI_DAY, between, hours                      # noqa: E402
from ellab.stats import bootstrap, median                          # noqa: E402

rows = lru_cache(None)(data.rows)
NOW, SINCE, UNTIL = D(2026, 11, 14), D(2026, 4, 27), D(2026, 10, 26)   # 含起不含迄；26 週那一段和 Ch 22 相同
BEGIN, HALF, Q3, LEFT = D(2025, 7, 1), D(2026, 1, 1), D(2026, 7, 1), D(2026, 8, 15)   # LEFT＝P26 最後一天的隔天
ME, PLAT = "帳務隊", "平台隊"
share = lambda q, ok: 100 * sum(map(ok, q)) / len(q)
days = lambda q: [(x["finished"] - x["started"]).days for x in q]
stuck = lambda x: x["blocked_days"] > 0


def done(team, a, b, plan=True):
    return [x for x in between(rows("work_items"), "finished", a, min(b, NOW)) if x["team"] == team and not (plan and x["type"] == "插單")]


def prs(team, a, b):
    return [x for x in between(rows("prs"), "deployed", a, min(b, NOW)) if x["team"] == team]


def deploys(team, a, b):
    return [x for x in between(rows("deploys"), "deployed", a, min(b, NOW)) if x["team"] == team]


def waited(mine, plat, a=BEGIN, b=UNTIL):
    """誰找誰，卡住的每一件等幾個工作天。期間和 Ch 22 相同。"""
    return [x["blocked_days"] for x in between(rows("work_items"), "finished", a, b) if stuck(x) and (x["team"] == ME) == mine and (x["waiting_on"] == PLAT) == plat]


@lru_cache(None)
def asks():
    """27 件等平台隊的工作，等待拆成：沒人回、來回補資料、排在後面、動手。四段相加要等於 blocked_days。"""
    hands = {r["item_id"]: (r["reason"], float(r["hands_on"])) for r in csv.DictReader(open(HERE.parent / "ch22/waits.csv", encoding="utf-8"))}
    real = {x["item_id"]: x for x in done(ME, SINCE, UNTIL) if x["waiting_on"] == PLAT}
    out = []
    for r in csv.DictReader(open(HERE / "scenario/asks.csv", encoding="utf-8")):
        why, h = hands[r["item_id"]]
        a = dict(id=r["item_id"], why=why, known=r["known_at_start"] == "1", silent=float(r["silent"]), back=float(r["back"]), queue=float(r["queue"]), hands=h, x=real[r["item_id"]])
        if abs(a["silent"] + a["back"] + a["queue"] + h - a["x"]["blocked_days"]) > .051:
            raise ValueError(f"{a['id']} 四段加起來不等於它卡住的天數")
        out.append(a)
    if {a["id"] for a in out} != set(real):
        raise ValueError("asks.csv 和資料對不上：27 件都要標")
    return out


@lru_cache(None)
def table():
    """[(段落, 編號, 說明, 值, 單位)]"""
    out, sec = [], None
    def add(name, value, unit): out.append((sec, f"M{len(out) + 1:02d}", name, round(float(value), 1), unit))
    sec = "有變慢嗎：帳務隊的計畫工作"
    spans = (("2025 下半年", BEGIN, HALF), ("2026 上半年", HALF, Q3), ("7/1～11/13", Q3, NOW))
    for n, a, b in spans: add(f"{n}，開始到完成（中位）", median(days(done(ME, a, b))), "天")
    for n, a, b in spans: add(f"{n}，被別隊卡過", share(done(ME, a, b), stuck), "%")
    sec = "時間去了哪裡：4/27～10/25，26 週"
    p = done(ME, SINCE, UNTIL); s, f = [x for x in p if stuck(x)], [x for x in p if not stuck(x)]
    add(f"卡過的 {len(s)} 件，開始到完成", median(days(s)), "天"); add(f"沒卡的 {len(f)} 件，開始到完成", median(days(f)), "天")
    add("卡過的，估計大小", median(x["est_days"] for x in s), "人日"); add("沒卡的，估計大小", median(x["est_days"] for x in f), "人日")
    c = prs(ME, SINCE, UNTIL)
    for n, a, b in (("寫", "first_commit", "opened"), ("等審查", "opened", "first_review"), ("等部署", "merged", "deployed")): add(f"{len(c)} 個變更，{n}（中位）", median(hours(x[a], x[b]) for x in c), "小時")
    sec = "27 件等平台隊的，等待拆成四段（虛構標記）"
    A = asks()
    for n, k in (("送出之後沒有人回", "silent"), ("來回補資料", "back"), ("看懂了，排在後面", "queue"), ("真正動手", "hands")): add(n, sum(a[k] for a in A), "天")
    add("開工那天就看得出要找平台隊", sum(a["known"] for a in A), "件"); add("每一件，多久才有人回（中位）", median(a["silent"] for a in A), "天")
    sec = "誰找誰，每件等多久（中位）：2025-07-01～2026-10-25"
    for n, m, t in (("帳務隊找平台隊", True, True), ("別隊找平台隊", False, True), ("帳務隊找其他隊", True, False), ("別隊找其他隊", False, False)):
        q = waited(m, t); add(f"{n}，{len(q)} 件", median(q), "天")
    sec = "大家說的其他原因"
    add("帳務隊插單占完成件數（26 週）", share(done(ME, SINCE, UNTIL, False), lambda x: x["type"] == "插單"), "%")
    add("平台隊插單占完成件數（26 週）", share(done(PLAT, SINCE, UNTIL, False), lambda x: x["type"] == "插單"), "%")
    k = (NOW - LEFT).days / 7
    add("P26 離職前 13 週，每週做完的計畫工作", len(done(ME, D(2026, 5, 16), LEFT)) / 13, "件"); add("P26 離職後 13 週，每週做完的計畫工作", len(done(ME, LEFT, NOW)) / k, "件")
    for n, a, b in (("AI 工具開通前（2025-07-01～2026-05-17）", BEGIN, AI_DAY), ("開通後（5/18～11/13）", AI_DAY, NOW)):
        q = done(ME, a, b); add(f"{n}，開始到完成", median(days(q)), "天"); add(f"{n}，被別隊卡過", share(q, stuck), "%")
    sec = "要護住的東西（26 週）"
    add("平台隊每週做完的計畫工作", len(done(PLAT, SINCE, UNTIL)) / 26, "件")
    d = deploys(ME, SINCE, UNTIL); add(f"帳務隊每週部署（共 {len(d)} 次）", len(d) / 26, "次"); add("帳務隊部署失敗", share(d, lambda x: x["failed"]), "%")
    return out


def values():
    return {code: v for _, code, _, v, _ in table()}


if __name__ == "__main__":
    want = sys.argv[1:]
    if bad := [w for w in want if w not in values()]:
        print(f"沒有這個編號：{'、'.join(bad)}"); sys.exit(2)
    cur = None
    for sec, code, name, v, unit in table():
        if want and code not in want: continue
        if sec != cur: print(f"[{sec}]"); cur = sec
        print(f"  {code}  {name}  {v:g} {unit}")
    if not want:
        a, b = days(done(ME, BEGIN, AI_DAY)), days(done(ME, AI_DAY, NOW))
        for n, q in (("M01", days(done(ME, BEGIN, HALF))), ("M02", days(done(ME, HALF, Q3))), ("M03", days(done(ME, Q3, NOW))), ("M28", a), ("M30", b)):
            lo, hi = bootstrap(q); print(f"  {n} 的 95% 區間 {lo:.0f}～{hi:.0f} 天（{len(q)} 件）")
