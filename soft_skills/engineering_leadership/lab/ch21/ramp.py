"""新人到職後送出的變更，和同一隊、同一段時間的老同事比。變更數不是能力。"""
import random
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import between, hours, people, rows
from ellab.stats import median

END = datetime(2026, 12, 29)        # 只看到寫這一章的那一天
MONTH = timedelta(days=28)
PRS = [p for p in rows("prs") if p["opened"] < END]


def seen(p):
    """到 END 為止已經有人看過。還沒人看的不算進等待，所以等待會稍微偏短。"""
    return p["first_review"] is not None and p["first_review"] < END


def newcomers():
    return sorted((p for p in people(ic=True) if p["hired"] >= datetime(2026, 1, 1)), key=lambda p: p["hired"])


def veterans(new, a, b):
    """同一隊、比新人早來至少半年、整段期間都在職的非主管（宗翰 7/1 起是主管，扣掉）。"""
    out = [p for p in people(team=new["team"], ic=True) if p["hired"] <= new["hired"] - timedelta(days=182)
           and (p["left"] is None or p["left"] >= b) and not (p["person_id"] == "P05" and b > datetime(2026, 7, 1))]
    if not out:
        raise ValueError(f"{new['person_id']} 沒有可以比較的老同事")
    return out


def count(pid, a, b):
    return sum(p["author"] == pid for p in between(PRS, "opened", a, b))


def month(new, k):
    """到職後第 k 個 28 天：新人送出的變更數、老同事的中位數、最少與最多；期間沒走完回傳 None。"""
    a = new["hired"] + MONTH * k
    b = a + MONTH
    if b > END:
        return None
    v = [count(x["person_id"], a, b) for x in veterans(new, a, b)]
    return count(new["person_id"], a, b), median(v), min(v), max(v)


def first_wait(items):
    w = [hours(p["opened"], p["first_review"]) for p in items if seen(p)]
    return (median(w), len(w)) if w else (None, 0)


def luck(items, rest, runs=20000, seed=21):
    """把新人和隊友的等待混在一起重抽同樣件數，中位數至少這麼長的比例。"""
    w = [hours(p["opened"], p["first_review"]) for p in items if seen(p)]
    pool = w + [hours(p["opened"], p["first_review"]) for p in rest if seen(p)]
    r = random.Random(seed)
    return sum(median(r.sample(pool, len(w))) >= median(w) for _ in range(runs)) / runs


if __name__ == "__main__":
    print("[每 28 天送出的變更] 新人（同隊老同事的中位數，最少～最多）")
    ratio = {0: [], 1: [], 2: []}
    for n in newcomers():
        cells = []
        for k in range(3):
            m = month(n, k)
            cells.append("還沒走完" if m is None else f"{m[0]:2d}（{m[1]:.0f}，{m[2]}～{m[3]}）")
            if m:
                ratio[k].append((m[0], m[1]))
        print(f"  {n['person_id']} {n['team']} {n['level']} {n['hired']:%m-%d}｜" + "｜".join(cells))
    for k, v in ratio.items():
        print(f"  第 {k + 1} 個月：{len(v)} 位新人共 {sum(a for a, _ in v)} 個，老同事的水準是 {sum(b for _, b in v):.0f} 個")
    print("[派車隊兩位新人，到 12-28]")
    for pid in ("P40", "P42"):
        n = next(x for x in newcomers() if x["person_id"] == pid)
        mine = [p for p in PRS if p["author"] == pid]
        rev = [p for p in PRS if p["reviewer"] == pid and seen(p)]
        rest = [p for p in between(PRS, "opened", n["hired"], END) if p["team"] == "派車隊" and p["author"] not in ("P40", "P42")]
        w, k = first_wait(mine)
        w2, k2 = first_wait(rest)
        print(f"  {pid} 送出 {len(mine)} 個，第一個在 {min(p['opened'] for p in mine):%m-%d}；等第一次審查 {w:.0f} 小時（{k} 個），同期隊上其他人 {w2:.0f} 小時（{k2} 個）")
        print(f"      誰審的：" + "、".join(f"{a} {b}" for a, b in Counter(p["reviewer"] for p in mine if seen(p)).most_common()) + f"；自己審了 {len(rev)} 個，第一個在 {min(p['first_review'] for p in rev):%m-%d}")
        if w > w2:
            print(f"      如果新人和別人沒有差別，抽到等這麼久的機會是 {luck(mine, rest):.1%}")
