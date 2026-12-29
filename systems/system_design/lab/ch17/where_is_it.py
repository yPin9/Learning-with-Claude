"""資料地圖：每個存放處都要有期限、刪法、負責人；店家離開時算得出最後一份哪天消失。缺一格就失敗。
exit_start＝合約終止後第幾天開始刪；exit_extra＝開始之後還要幾天才真的沒有，或寫「例外」。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab.doc import Report
from sdlab.stats import table

LIMIT = 30                                         # E6：合約終止後三十日內


def load(path):
    with open(path, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


def check(rows, name, known=()):
    """known：從別處知道一定存有個資的地方（例如 Ch 30 的資料流圖），地圖上沒有就是漏畫。"""
    r = Report(name)
    for x in rows:
        for col, word in (("keep_days", "沒說留多久"), ("how", "沒說怎麼刪"), ("owner", "沒有負責人")): r.need(x[col].strip(), f"{x['place']}：{word}")
        r.need(x["exit_start"].strip() and x["exit_extra"].strip(), f"{x['place']}：店家離開時怎麼辦，沒寫")
        if x["exit_extra"] == "例外": r.need(x["exit_note"].strip(), f"{x['place']}：例外沒有寫理由")
    for k in known: r.need(any(k in x["place"] for x in rows), f"地圖上沒有「{k}」，但它存有個資")
    return r


def leave(rows, skip=()):
    out = [(x["place"], int(x["exit_start"]) + int(x["exit_extra"])) for x in rows if x["exit_extra"] != "例外" and x["place"] not in skip]
    return sorted(out, key=lambda a: -a[1])


def ch30(): return [n["node"] for n in load("ch30/nodes_next.csv") if n["keeps_pii"]]


def teeth(good):
    import copy
    def change(i, **kw): r = copy.deepcopy(good); r[i].update(kw); return r
    cases = {"照片的負責人離職，欄位空了": change(next(i for i, x in enumerate(good) if x["place"] == "簽收照片"), owner=""), "新增一個存放處，只寫了名字": good + [{**dict.fromkeys(good[0], ""), "place": "數據團隊的分析副本"}],
             "把通知供應商從地圖上拿掉": [x for x in good if x["place"] != "通知供應商"], "例外沒有理由": change(2, exit_note=""), "地圖是空的": []}
    red = sum(bool(r.bad) or not r.checked for r in (check(rows, n, ch30() if rows else ()) for n, rows in cases.items()))
    print(f"[弄壞它] {len(cases)} 種，變紅 {red} 種"); return red == len(cases)


if __name__ == "__main__":
    print("[現在]"); a = check(load("ch17/map_now.csv"), "資料地圖，現況").finish()
    print("[設計後]"); good = load("ch17/map_next.csv"); b = check(good, "資料地圖，設計後", ch30()).finish()
    print(f"[店家離開後，每一份第幾天消失] E6 要求 {LIMIT} 天"); table([(p, d, "" if d <= LIMIT else f"超過 {d - LIMIT} 天") for p, d in leave(good)], ["存放處", "第幾天", ""], right=(1,))
    rot = next(int(x["exit_extra"]) for x in good if x["place"] == "資料庫備份"); print(f"  就算終止當天就全部刪完，最後一份含有資料的備份也要第 {rot} 天才輪替掉")
    print("  不刪的例外：" + "；".join(f"{x['place']}（{x['exit_note']}）" for x in good if x["exit_extra"] == "例外"))
    ok = teeth(good); sys.exit(not (a == 1 and b == 0 and ok))
