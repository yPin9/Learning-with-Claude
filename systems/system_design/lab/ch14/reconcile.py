"""每天的對帳：物流商附的總數對我們資料庫裡的。故意弄壞六種，看哪一層抓得到；對帳自己沒跑也要變紅。"""
import sys
from datetime import date, datetime

sys.path.insert(0, ".")
from sdlab import db
from sdlab.doc import Report
from sdlab.stats import table

DAY = date(2026, 12, 18)


def side(con, day=DAY):
    """某天的代收貨款 {單號: 金額}，依簽收時間切日。"""
    return dict(con.execute("""SELECT p.tracking_no, p.cod_amount FROM events e JOIN parcels p ON p.id = e.parcel_id
        WHERE e.status = 'delivered' AND p.cod_amount > 0 AND date(e.occurred_at) = ?""", (day.isoformat(),)))


def compare(theirs, ours, day=DAY, quiet=False):
    """逐層比：有沒有資料、筆數、金額、逐筆。回傳 (Report, 差異清單)。"""
    r = Report(f"{day} 代收貨款對帳"); diff = []
    if theirs is None: r.need(False, "物流商的對帳檔沒有到，不能當成零筆"); return r, diff
    r.need(theirs and ours, f"有一邊是空的（對方 {len(theirs)} 筆、我們 {len(ours)} 筆）")
    r.need(len(theirs) == len(ours), f"筆數：對方 {len(theirs)}，我們 {len(ours)}")
    a, b = sum(theirs.values()), sum(ours.values()); r.need(a == b, f"金額：對方 {a:,}，我們 {b:,}，差 {b - a:+,}")
    for no in sorted(theirs.keys() | ours.keys()):
        if theirs.get(no) != ours.get(no): diff.append((no, theirs.get(no), ours.get(no)))
    r.need(not diff, f"逐筆：{len(diff)} 筆不同")
    return r, diff


def watchdog(last_run, now, hours=26):
    """對帳的對帳：太久沒有跑完就變紅。從來沒跑過也算。"""
    r = Report("對帳有沒有跑")
    r.need(last_run is not None and (now - last_run).total_seconds() <= hours * 3600, "從來沒有跑過" if last_run is None else f"上次跑完是 {last_run:%m-%d %H:%M}，超過 {hours} 小時")
    return r


def breaks(good):
    k = sorted(good); lost = {x: good[x] for x in k[3:]}; one = dict(good); one[k[0]] += 10
    two = dict(one); two[k[1]] -= 10; swap = dict(good); swap[k[2] + "X"] = swap.pop(k[2])
    return {"沒有弄壞": good, "弄掉 3 筆": lost, "一筆多 10 元": one, "一筆多 10、一筆少 10": two, "單號記錯一筆": swap, "我們這邊是空的": {}, "對方的檔案沒到": None}


if __name__ == "__main__":
    ours = side(db.build()); rows = []
    for name, x in breaks(ours).items():
        r, diff = compare(None, ours) if x is None else compare(ours, x); text = " ".join(r.bad)
        rows.append((name, *("✗" if w in text else "－" if r.checked == 1 else "" for w in ("筆數：", "金額：", "逐筆：")), "紅" if r.bad else "綠"))
    print(f"[{DAY}：{len(ours)} 筆、NT${sum(ours.values()):,}] ✗＝這一層發現了"); table(rows, ["弄壞什麼", "筆數", "金額", "逐筆", "結果"])
    r, diff = compare(ours, breaks(ours)["弄掉 3 筆"]); print("[弄掉 3 筆的差異清單]"); r.finish()
    for no, a, b in diff: print(f"  {no}：對方 {a:,}，我們 {'沒有這筆' if b is None else f'{b:,}'}")
    now = datetime(2026, 12, 19, 8, 30); print("[對帳自己沒有跑]"); codes = [watchdog(t, now).finish() for t in (datetime(2026, 12, 19, 4), datetime(2026, 12, 17, 4), None)]
    caught = sum(row[-1] == "紅" for row in rows[1:]); print(f"該變紅的 {len(rows) - 1} 種，抓到 {caught} 種")
    sys.exit(caught != len(rows) - 1 or rows[0][-1] != "綠" or codes != [0, 1, 1])
