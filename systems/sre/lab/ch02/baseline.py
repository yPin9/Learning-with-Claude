"""現況：六個面向各引一筆資料。截止日是 2027-03-01。"""
from collections import Counter
from datetime import date

from srelab import slo, traffic as T
from srelab.data import rows

NOW = date(2027, 3, 1)


def goals():
    out = []
    for j, target in T.TARGET.items():
        ms = [r for r in rows("months") if r["journey"] == j]
        miss = [r["month"][5:].lstrip("0") for r in ms if slo.sli(int(r["total"]), int(r["bad"])) < target]
        out.append(f"{T.NAMES[j]} {len(miss)}/{len(ms)} 個月" + (f"（{'、'.join(miss)} 月）" if miss else ""))
    return "照暫定目標回頭算，沒達標的月：" + "；".join(out)


def alerts():
    p = [a for a in rows("alerts") if a["severity"] == "page"]
    acted = sum(a["outcome"] == "acted" for a in p)
    return f"八週叫醒人 {len(p)} 次，有人做了事的 {acted} 次（{acted / len(p):.1%}）"


def oncall():
    p = [a for a in rows("alerts") if a["severity"] == "page"]
    night = sum(int(a["time"][11:13]) in (23, 0, 1, 2, 3, 4, 5, 6) for a in p)
    who = Counter(a["oncall"] for a in p)
    return f"{len(who)} 人輪流，一次一週；23 點到 7 點之間叫了 {night} 次，值班那週平均每晚 {night / 56:.1f} 次"


def reviews():
    a = rows("actions")
    late = [x for x in a if not x["closed"]]
    over = [x for x in late if date.fromisoformat(x["due"]) < NOW]
    top, n = Counter(x["owner"] for x in late).most_common(1)[0]
    return f"{len(a)} 項行動項，{len(late)} 項未完成、其中 {len(over)} 項已過期；{n} 項在{top}手上"


def changes():
    c = [x for x in rows("changes") if x["kind"] in ("config", "flag")]
    code = [x for x in rows("changes") if x["kind"] == "code"]
    r = lambda xs: sum(x["reviewed"] == "yes" for x in xs)
    return f"十二週的程式變更 {r(code)}/{len(code)} 有人審查；設定與開關 {r(c)}/{len(c)}"


def recovery():
    b = rows("backups")
    ok = sum(bool(x["last_restore_test"]) for x in b)
    a = next(x for x in rows("actions") if x["action"] == "每季做一次還原演練")
    return f"{len(b)} 份備份，做過還原演練的 {ok} 份；「每季做一次還原演練」過期 {(NOW - date.fromisoformat(a['due'])).days} 天"


if __name__ == "__main__":
    print(f"[現況] {NOW}")
    for name, f in (("目標", goals), ("告警", alerts), ("值班", oncall), ("檢討", reviews), ("變更", changes), ("復原", recovery)):
        print(f"  {name}　{f()}")
