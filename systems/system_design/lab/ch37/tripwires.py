"""三種觸發條件放回 2026-11 的逐時資料：各在什麼時候響、來不來得及、平常吵不吵。
簡化：一小時內平均到達；件數從 2024-09 到 2026-12 直線成長，更早用同一條線往回推。"""
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, ".")
from sdlab import case, costs, queueing
from sdlab.stats import table

RATE = case.importer_rate(); SALE = {f"2026-11-{d}" for d in range(11, 16)}      # 檔期與餘波
HIT = datetime(2026, 11, 12, 20)                                                # INC-10 最忙的一小時
LEAD = 42                                                                       # 假設：從決定到改好上線要六週
rows = [(datetime.fromisoformat(r["day"]) + timedelta(hours=int(r["hour"])), int(r["events"])) for r in costs.read("hourly.csv")]
wait = [b / (RATE * 60) for b in queueing.backlog([n for _, n in rows], RATE * 3_600)]     # 每小時結束時最後一筆還要等幾分鐘


def fires(name, hits):
    """hits：響的時間。回傳一列結果。"""
    if not hits: return name, "沒響", "－", "－", "0"
    first = hits[0]; days = (HIT - first).total_seconds() / 86_400
    quiet = len({h.date() for h in hits if h.date().isoformat() not in SALE})
    lead = f"早 {days:.0f} 天" if days >= 1 else f"早 {days * 24:.0f} 小時" if days > 0 else "同時" if not days else f"晚 {-days * 24:.0f} 小時"
    return name, first.strftime("%m-%d %H:%M"), lead, "可以" if days >= LEAD else "來不及", str(quiet)


def crossing(limit):
    """平日最忙一小時 × 檔期倍數 超過能力的 limit 時，是哪個月。"""
    per = case.per_second(case.EVENTS_PER_PARCEL, case.DAYS)[1]                 # 一天一件時，檔期最忙每秒幾筆
    need = RATE * limit / per * case.DAYS                                       # 每月幾件
    month = (need - case.MONTH_START) / ((case.MONTH_NOW - case.MONTH_START) / 27)
    m = 2024 * 12 + 8 + int(month // 1); return need / case.DAYS, date(m // 12, m % 12 + 1, 1)


if __name__ == "__main__":
    busy = lambda x: [t + timedelta(hours=1) for t, n in rows if n / 3_600 / RATE > x]            # 這一小時過完才知道
    out = [fires("延遲超過 60 分鐘", [t + timedelta(hours=1) for (t, _), w in zip(rows, wait) if w > 60]),
           fires("這一小時占用超過 75%", busy(.75)), fires("這一小時占用超過 60%", busy(.60))]
    table(out, ["觸發條件", "第一次響", "比最忙的一小時", "來得及改嗎（六週）", "檔期以外響了幾天"], right=(4,))
    size, when = crossing(.75)
    print(f"把平日換算成檔期，占用超過 75%：一天 {size / 1e4:.1f} 萬件，約 {when:%Y-%m}（往回推），比 INC-10 早 {(HIT.date() - when).days // 30} 個月")
