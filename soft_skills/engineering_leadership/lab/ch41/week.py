"""把一週的時間，對到某個規模的 CTO 職責。用法：week.py [weeks.csv]

duties.csv 是作者整理的，不是標準：2 你親自負責、1 參與、0 交出去。
門檻也是作者訂的：親自負責至少 4 小時、參與至少 1 小時、交出去的不超過 1 小時。
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OTHER = "其他"


def load(path=None, duties=None):
    d = {r["duty"]: {int(k): int(v) for k, v in r.items() if k != "duty"} for r in csv.DictReader(open(duties or HERE / "duties.csv", encoding="utf-8"))}
    w = {}
    for r in csv.DictReader(open(path or HERE / "weeks.csv", encoding="utf-8")):
        if r["duty"] not in d and r["duty"] != OTHER: raise ValueError(f"不認得的職責：{r['duty']}")
        if r["duty"] in w.setdefault(r["who"], {}): raise ValueError(f"{r['who']} 的「{r['duty']}」寫了兩次")
        w[r["who"]][r["duty"]] = float(r["hours"])
    for who, h in w.items():
        if miss := [k for k in d if k not in h]: raise ValueError(f"{who} 沒有填：{'、'.join(miss)}（沒有做就寫 0）")
        if not 20 <= sum(h.values()) <= 80: raise ValueError(f"{who} 一週 {sum(h.values()):g} 小時，請檢查")
    return d, w


def gaps(d, hours, size):
    if size not in next(iter(d.values())): raise ValueError(f"沒有 {size} 人這一欄")
    low = [(k, hours[k]) for k in d if hours[k] < {2: 4, 1: 1, 0: 0}[d[k][size]]]
    keep = [(k, hours[k]) for k in d if d[k][size] == 0 and hours[k] > 1]
    return low, keep


if __name__ == "__main__":
    try:
        d, w = load(sys.argv[1] if len(sys.argv) > 1 else None)
    except ValueError as e:
        sys.exit(f"✗ {e}")
    say = lambda x: "、".join(f"{k} {h:g}" for k, h in x) or "無"
    for who, h in w.items():
        print(f"[{who}] 一週 {sum(h.values()):g} 小時，其中說不出歸哪類的 {h.get(OTHER, 0):g}")
        for size in (5, 30, 100, 300, 1000):
            low, keep = gaps(d, h, size)
            print(f"  放在 {size:>4} 人的公司｜{len(low) + len(keep)} 處不合｜太少：{say(low)}｜該交出去：{say(keep)}")
