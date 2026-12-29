"""回頭看 16 個決定。--blind：先遮住結果，只看當時寫了什麼，替過程打分。"""
import re
import sys

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import table

D = costs.read("decisions.csv")
NUMBER = re.compile(r"[0-9〇一二兩三四五六七八九十]+ ?(年|個月|月|天|倍|%|成|秒)|雙十一")       # 預期裡有沒有可以對答案的東西


def judged(d): return bool(NUMBER.search(d["expected"]))


def verdicts(path="ch37/verdicts.csv"):
    import csv
    with open(path, encoding="utf-8", newline="") as f: v = {r["id"]: r for r in csv.DictReader(f)}
    missing = {d["id"] for d in D} ^ set(v)
    if missing: raise SystemExit(f"對不上：{sorted(missing)}")
    return v


def facts():
    print(f"決定 {len(D)} 個")
    for name, ok in (("有寫下來", lambda d: d["written_down"] == "1"), ("有檢查日", lambda d: d["check_by"]),
                     ("預期可以對答案（有時間、倍數或事件）", judged), ("三樣都有", lambda d: d["written_down"] == "1" and d["check_by"] and judged(d)),
                     ("結果欄是空的", lambda d: not d["actual"])):
        hit = [d["id"] for d in D if ok(d)]; print(f"  {name}：{len(hit)} 個（{'、'.join(hit)}）")


def grid():
    v = verdicts(); cell = {}
    for d in D: cell.setdefault((v[d["id"]]["process"], v[d["id"]]["result"]), []).append(d["id"])
    cols = ["達成", "一半", "沒達成", "沒出事", "沒量過", "到期未填"]
    table([[p] + ["、".join(cell.get((p, c), [])) or "－" for c in cols] for p in ("好", "說不準", "弱")], ["過程＼結果"] + cols)
    by = {}
    for r in v.values(): by.setdefault(r["next"], []).append(r["id"])
    for k, ids in by.items(): print(f"  {k}：{'、'.join(ids)}")


if __name__ == "__main__":
    if "--blind" in sys.argv:
        for d in D: print(f"{d['id']} {d['day']}｜{d['decision']}｜預期：{d['expected']}｜{d['cost_days']} 人日｜檢查日：{d['check_by'] or '沒有'}")
    else: facts(); print("作者的事後判斷（不是資料）："); grid()
