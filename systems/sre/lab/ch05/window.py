"""時間窗：曆月會在一號歸零，滾動窗不會。再把開賣時段拆出來單獨看。

二月用 traffic 的資料；三月是假設：每天重複二月最後一週同一個星期幾的量，而且沒有新事故。
"""
from datetime import datetime, timedelta

from ch02.text import pad
from srelab import slo, traffic as T
from srelab.data import rows

J, TARGET, DAY = "checkout", T.TARGET["checkout"], 1440
ONSALE_TARGET = 0.99                  # 本章提議的開賣第一小時目標


def days():
    total, bad = T.load(J)
    d = [(sum(total[i:i + DAY]), sum(bad[i:i + DAY])) for i in range(0, T.MINUTES, DAY)]
    return d + [d[21 + i % 7] for i in range(28)]                 # 三月：接著 3/1（週一）往後推


def used(part):
    n, b = map(sum, zip(*part))
    return slo.used(n, b, TARGET)


def hours():
    """(開賣第一小時的清單, 其餘時間的 total 與 bad)。"""
    total, bad = T.load(J)
    first, inside = [], set()
    for stamp, _, _ in T.ONSALES:
        a = T.minute(stamp)
        first.append((stamp, sum(total[a:a + 60]), sum(bad[a:a + 60])))
        inside |= set(range(a, a + 60))
    rest = [m for m in range(T.MINUTES) if m not in inside]
    return first, sum(total[m] for m in rest), sum(bad[m] for m in rest)


if __name__ == "__main__":
    d = days()
    print("[同一場事故，兩種時間窗] 送出訂單的預算用掉幾倍（每天結束時）")
    print("  " + pad("日期", 8) + pad("曆月", 10, True) + pad("滾動 28 天", 14, True))
    for stamp in ("2027-02-18", "2027-02-19", "2027-02-28", "2027-03-01", "2027-03-18", "2027-03-19", "2027-03-20"):
        t = datetime.strptime(stamp, "%Y-%m-%d")
        i = (t - T.START).days
        month = d[:i + 1] if t.month == 2 else d[28:i + 1]
        print("  " + pad(f"{t.month}/{t.day}", 8) + pad(f"{used(month):.2f}", 10, True)
              + pad(f"{used(d[max(0, i - 27):i + 1]):.2f}", 14, True))
    print("[把開賣第一小時拆出來]")
    first, n, b = hours()
    for stamp, t, x in first:
        s = slo.sli(t, x)
        print(f"  {stamp[5:10]} 開賣　{t:7,} 次送出　SLI {s:6.2%}　{'達到' if s >= ONSALE_TARGET else '沒有達到'} {ONSALE_TARGET:.0%}")
    print(f"  其餘時間　　{n:7,} 次送出　SLI {slo.sli(n, b):6.2%}　預算用掉 {slo.used(n, b, TARGET):.0%}")
    end = datetime.strptime("2027-02-19", "%Y-%m-%d") + timedelta(days=28)
    print(f"  混在一起時，{end.month}/{end.day} 之前不管做什麼，滾動窗都會是紅的")
    # 開賣的 SEV1：INC-07、13、25
    fails = [r["start"][:7] for r in rows("incidents") if r["severity"] == "SEV1" and r["trigger"] == "capacity" and r["journey"] == J]
    print(f"[如果寫成「一季最多一場沒達到」] 去年約 60 場開賣，倒了 {len(fails)} 場")
    seen = []
    for y, q in ((2026, 1), (2026, 2), (2026, 3), (2026, 4), (2027, 1)):
        n = sum(f in [f"{y}-{m:02}" for m in range(3 * q - 2, 3 * q + 1)] for f in fails)
        seen.append(f"{y} Q{q} {n} 場")
    print(f"  {'、'.join(seen)} → 每一季都合格")
    assert all(s.endswith((" 0 場", " 1 場")) for s in seen)
