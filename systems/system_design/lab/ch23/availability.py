"""E8 只寫「服務可用率 99.9%」。同一個十一月、五種說得通的算法，各算一次；再各加上預定維護。
簡化：API 沒有單獨記錄耗時，用查詢頁的 latency.csv 代替；11/12 的 19、20 點用尖峰那組，其餘時間用平日那組。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs
from sdlab.stats import table

GOAL, FIX = .999, 30                                     # 99.9%；每月一次 30 分鐘的預定維護（假設），排在凌晨 3 點
QUERY = {"INC-03", "INC-08", "INC-10"}                   # 沿用 Ch 3 的判斷：這三件讓查詢變慢或打不開
BUSY = {("2026-11-12", 19), ("2026-11-12", 20)}
REFUSED = .02                                            # 尖峰被拒的比例，取自 Ch 1 的模型，不是量到的
INC = costs.read("incidents.csv"); API = {(r["day"], int(r["hour"])): int(r["api_calls"]) for r in costs.read("hourly.csv")}
LAT = [{k: v if k == "period" else float(v) for k, v in r.items()} for r in costs.read("latency.csv")]
DAYS = dict(zip(range(1, 13), (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)))


def slow(period, factor=1.0, limit=1000):
    """超過 limit 毫秒的比例。factor：資料庫執行時間剩幾成（加索引之後）。"""
    t = [r["app_ms"] + factor * r["db_ms"] + r["queue_ms"] for r in LAT if r["period"] == period]
    return sum(x > limit for x in t) / len(t)


def by_minutes(ids, month, extra=0):
    down = sum(int(r["minutes"]) for r in INC if int(r["day"][5:7]) == month and (ids is None or r["id"] in ids))
    return 1 - (down + extra) / (DAYS[month] * 1440)


def by_year(ids, extra=0): return 1 - (sum(int(r["minutes"]) for r in INC if r["id"] in ids) + 12 * extra) / (365 * 1440)


def by_requests(count_slow, extra=0):
    bad = 0.0
    for k, n in API.items():
        share = (REFUSED if k in BUSY else 0) + (slow("peak" if k in BUSY else "weekday") if count_slow else 0)
        if k == ("2026-11-18", 3): share += (1 - share) * extra / 60
        bad += n * min(1, share)
    return 1 - bad / sum(API.values())


def main():
    def months(ids): return f"{sum(by_minutes(ids, m) < GOAL for m in DAYS)} 個月"
    rows = [("A 任何事故都算，照分鐘", by_minutes(None, 11), by_minutes(None, 11, FIX), months(None)),
            ("B 只算查詢受影響的，照分鐘", by_minutes(QUERY, 11), by_minutes(QUERY, 11, FIX), months(QUERY)),
            ("C 同 B，但整年合起來算", by_year(QUERY), by_year(QUERY, FIX), "—"),
            ("D 照請求，只有回錯誤才算失敗", by_requests(False), by_requests(False, FIX), "只有 11 月的資料"),
            ("E 照請求，超過 1 秒也算失敗（QS4）", by_requests(True), by_requests(True, FIX), "每個月，見下")]
    word = lambda a: f"{a:.3%} {'過' if a >= GOAL else '沒過'}"
    print("[E8 的五種算法] 2026-11，目標 99.9%；C 是全年")
    table([(n, word(a), word(b), m) for n, a, b, m in rows], ["算法", "照事故紀錄", "每月再加 30 分鐘維護", "全年沒過"])
    left = .001 * 30 * 1440; print(f"[一個月的額度] 30 天的 0.1% ＝ {left:.1f} 分鐘；一次 {FIX} 分鐘的維護用掉 {FIX / left:.0%}")
    print("[沒有事故的平日，超過 1 秒的比例] 5,000 筆")
    table([(n, f"{slow('weekday', f):.2%}", f"{slow('weekday', f) / .001:.1f} 倍") for n, f in (("現況", 1), ("加索引，執行時間剩六成", .6), ("加索引，執行時間剩四成", .4))],
          ["", "超過 1 秒", "額度的幾倍"], right=(1, 2))


if __name__ == "__main__": main()
