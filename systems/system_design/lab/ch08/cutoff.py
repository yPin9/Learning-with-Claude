"""代收貨款的「前一天」：用簽收發生的時間切，還是用我們收到的時間切？再看半夜幾點產生報表。
資料是縮小版 SQLite 現況庫（20,000 件，約正式環境一天量的十分之一，攤在 25 天）。"""
import sys
from collections import defaultdict
from datetime import datetime, timedelta

sys.path.insert(0, ".")
from sdlab import db
from sdlab.stats import table

SQL = """SELECT e.occurred_at, e.received_at, p.cod_amount, p.carrier, p.tracking_no FROM events e JOIN parcels p ON p.id = e.parcel_id
         WHERE e.status = 'delivered' AND p.cod_amount > 0"""
at = datetime.fromisoformat


def load(con): return [(at(o), at(r), amt, db.CARRIERS[c], no) for o, r, amt, c, no in con.execute(SQL)]


def by_day(rows, key):
    out = defaultdict(lambda: [0, 0])
    for r in rows: d = out[key(r).date()]; d[0] += 1; d[1] += r[2]
    return out


def compare(rows, days):
    truth, got = by_day(rows, lambda r: r[0]), by_day(rows, lambda r: r[1])
    moved = [r for r in rows if r[0].date() != r[1].date() and r[0].date() in days]
    print(f"[兩個時鐘] {len(days)} 天，代收貨款 {sum(truth[d][0] for d in days):,} 筆、NT${sum(truth[d][1] for d in days):,}")
    wrong = [d for d in days if truth[d] != got[d]]
    print(f"  發生與收到不在同一天：{len(moved)} 筆、NT${sum(r[2] for r in moved):,}；金額對不上的有 {len(wrong)} 天")
    big = max(days, key=lambda d: abs(truth[d][1] - got[d][1]))
    table([(n, f"{x[big][0]}", f"{x[big][1]:,}") for n, x in (("依發生時間", truth), ("依收到時間", got))], [f"差最多的一天 {big}", "筆數", "NT$"], right=(1, 2))
    late = [r for r in moved if r[0].hour == 23]; print(f"  跨日的 {len(moved)} 筆裡，{len(late)} 筆（{len(late) / len(moved):.0%}）是晚上 11 點以後簽收的")


def run_at(rows, days):
    print("[改成依發生時間切，報表隔天幾點跑一次？]"); out = []
    for label, h in (("00:05", 5 / 60), ("00:30", .5), ("01:00", 1), ("02:00", 2), ("08:00", 8)):
        miss = [r for r in rows if r[0].date() in days and r[1] > datetime.combine(r[0].date(), datetime.min.time()) + timedelta(days=1, hours=h)]
        out.append((label, len(miss), f"{sum(r[2] for r in miss):,}", len({r[0].date() for r in miss})))
    table(out, ["產生時間", "永遠沒算到的筆數", "NT$", "出錯的天數"], right=(1, 2, 3))


def report(con, day, now, delay_carrier=None, hours=10):
    """08:00 的報表：每家物流商都收到過隔天的資料才算收齊，沒收齊的列出「已出門配送、還沒看到簽收」的件。回傳 (列, 這些件, 當天已知簽收的件)。"""
    start = datetime.combine(day, datetime.min.time()); end = start + timedelta(days=1)
    seen = lambda c, r: r if c != delay_carrier or r < start + timedelta(hours=18) else max(r, end + timedelta(hours=hours))
    q = """SELECT p.id, p.carrier, p.cod_amount, e.status, e.occurred_at, e.received_at FROM events e JOIN parcels p ON p.id = e.parcel_id
           WHERE e.received_at < ? AND p.id IN (SELECT parcel_id FROM events WHERE occurred_at >= ?)"""
    last, out, done = {}, defaultdict(set), defaultdict(dict)
    for pid, c, amt, st, o, r in con.execute(q, (now.isoformat(" "), (start - timedelta(days=2)).isoformat(" "))):
        c, o, r = db.CARRIERS[c], at(o), at(r); r = seen(c, r)
        if r > now: continue
        last[c] = max(last.get(c, r), r)
        if amt and st == "out_for_delivery" and o < end: out[c].add(pid)
        if amt and st == "delivered": done[c][pid] = (o, amt)
    rows, pending, known = [], set(), set()
    for c in db.CARRIERS:
        paid = [a for o, a in done[c].values() if start <= o < end]; full = last.get(c, start) >= end
        wait = set() if full else out[c] - done[c].keys(); pending |= wait
        known |= {p for p, (o, _) in done[c].items() if start <= o < end}
        rows.append((c, len(paid), f"{sum(paid):,}", "收齊" if full else f"資料只到 {last[c]:%m-%d %H:%M}，在外面 {len(wait)} 筆"))
    return rows, pending, known


def main():
    con = db.build(); rows = load(con); all_days = sorted({r[0].date() for r in rows}); days = set(all_days[3:23])
    compare(rows, sorted(days)); run_at(rows, days)
    day = sorted(days)[10]; now = datetime.combine(day, datetime.min.time()) + timedelta(days=1, hours=8)
    truth = None
    for title, c in (("全部準時", None), ("山羌的晚間檔案晚了 10 小時", "山羌物流")):
        r, pending, known = report(con, day, now, c); print(f"[{day} 的報表，隔天 08:00 產生：{title}]"); table(r, ["物流商", "筆數", "NT$", "狀態"], right=(1, 2))
        late = [x[0] for x in r if x[3] != "收齊"]; print(f"  結論：{'可以匯款' if not late else '、'.join(late) + '還沒收齊，先不要匯；其餘可以匯款'}")
        if truth is None: truth = known
        else: lost = truth - known; print(f"  對答案：真正漏掉 {len(lost)} 筆，報表說在外面 {len(pending)} 筆，兩邊都有的 {len(lost & pending)} 筆")


if __name__ == "__main__": main()
