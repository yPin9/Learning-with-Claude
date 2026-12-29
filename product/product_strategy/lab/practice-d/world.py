"""練習 D 的世界：1 月 18 日重排時的產能、項目、承諾，以及算日期用的模擬。check.py 與 schedule.py 共用。"""
import csv, re, sys
from datetime import date
from functools import lru_cache
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ch25")]
import numpy as np
import plan as ch25                       # 沿用 Ch 25 的抽樣、假日與「一個項目一週最多 2 人週」
from pslib import data

TODAY, END = date(2027, 1, 18), date(2027, 3, 26)   # 重排的那一天、一季 12 週的最後一天
EACH = data.CAPACITY / 13                 # 一位工程師一季 6 人週
CAP = round(data.CAPACITY - EACH * 1 - EACH * 2)     # 離職一位、徵才兩位還沒轉過來 → 60
GONE = round(CAP * 2 / 12)                # 前兩週已經做掉的
CARE = ["RM-07", "RM-11", "RM-15"]        # 維運：整季平均做，不排先後
FIRST = {"RM-01b": date(2027, 3, 9)}      # 最早哪一天能開工
MOVE_FROM = date(2027, 2, 15)             # 徵才的客戶清單 2/12 才盤點完，轉人最早是下一個工作天
BETS = {"B1": ["RM-04"], "B2": ["RM-01", "RM-01a"], "B3": [], "B4": ["RM-05", "RM-06"], "B5": ["RM-07"], "B6": ["RM-09"], "B7": ["RM-10", "RM-16"], "B8": ["RM-12"], "B9": []}
PEOPLE = "若寧|柏彥|佩珊|家瑋|曉蓉|子晴|冠宇|宜庭|你"


@lru_cache
def items():
    """item_id → (名稱, (低, 中, 高), 已經做掉的)。"""
    out = {r.Index: (r.title, (float(r.weeks_low), float(r.weeks_mid), float(r.weeks_high)), 0.0) for r in ch25.items.itertuples()}
    for r in csv.DictReader((HERE / "data" / "items.csv").open(encoding="utf-8")):
        i = r["item_id"]
        if i in out: out[i] = (*out[i][:2], float(r["done"]))
        else: out[i] = (r["title"], tuple(float(r[f"weeks_{k}"]) for k in ("low", "mid", "high")), float(r["done"]))
    return out


@lru_cache
def commits():
    """八筆承諾：Ch 25 的七筆，加上 changes.csv 改掉或新增的。C-07 的薪資串接只是加分，不算必要。"""
    out = {r.commit_id: dict(form=r.form, need=r.item_id.split(";"), due=date.fromisoformat(r.due), mrr=int(r.mrr_at_risk), penalty=r.penalty, who=r.who_promised, what=r.promised) for r in ch25.promises.itertuples()}
    for r in csv.DictReader((HERE / "data" / "changes.csv").open(encoding="utf-8")):
        out[r["commit_id"]] = dict(form=r["form"], need=r["need"].split(";"), due=date.fromisoformat(r["due"]), mrr=int(r["mrr_at_risk"]), penalty=r["penalty"], who=r["who_promised"], what=r["promised"])
    out["C-07"]["need"] = ["RM-14"]
    return out


def moved(n, day):
    """徵才 n 位工程師從 day 起轉過來，到 3/26 多出幾人週：剩幾個日曆週（含當週）× n × 50%。"""
    return n * max(0, (END - day).days + day.weekday() + 3) // 7 * .5


def days(d):
    """從 1/18 起算，到 d（含）有幾個工作天。"""
    return int(np.busday_count(np.datetime64(TODAY), np.datetime64(d) + 1, holidays=ch25.OFF))


def day(n):
    return str(np.busday_offset(np.datetime64(TODAY), max(0, int(np.ceil(n)) - 1), holidays=ch25.OFF)) if np.isfinite(n) else "排不到"


def simulate(order, extra=None, move=None, stretch=1.0, n=4000):
    """照 order 的先後做，回傳每個項目第幾個工作天做完（n 次抽樣）。extra：自訂項目 {id: (低, 中, 高)}；move：(幾位, 日期)。"""
    info = items(); extra = extra or {}; own = {i: info[i][1] for i in order if i in info and i not in ch25.items.index}
    w = ch25.draw(order, n=n, weeks={**{k: v[1] for k, v in info.items() if k not in ch25.items.index}, **extra}) if order else {}
    care = sum(info[i][1][1] - info[i][2] for i in order if i in CARE) * stretch
    todo = [i for i in order if i not in CARE]; left = {i: np.maximum(w[i] * stretch - (info[i][2] if i in info else 0), 0) for i in todo}; done = {i: np.full(n, np.inf) for i in todo}
    first = {i: days(FIRST[i]) for i in todo if i in FIRST}; start = days(move[1]) if move else 10**6
    for d in range(1, 200):
        pool = np.full(n, CAP / 60 - (care / 50 if d <= 50 else 0) + (move[0] * .1 if d >= start else 0))
        for i in todo:
            if d < first.get(i, 0) or (i == "RM-01b" and "RM-01a" in done and np.isinf(done["RM-01a"]).all()): continue
            use = np.minimum(np.minimum(left[i], ch25.LIMIT / 5), pool); left[i] = left[i] - use; pool = pool - use
            done[i][(left[i] <= 1e-9) & np.isinf(done[i])] = d
        if all(np.isfinite(x).all() for x in done.values()): break
    return done


def chance(done, ids, d):
    """ids 全部在 d（含）以前做完的機率；有一個沒排就是 0。"""
    if not ids or any(i not in done for i in ids): return 0.0
    return float((np.max([done[i] for i in ids], axis=0) <= days(d)).mean())
