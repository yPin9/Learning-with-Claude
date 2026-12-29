"""大象拿最新狀態的五種問法：每天問幾次、其中多少次是白問、最多晚多久。
量來自 case.py；「平均在途 1.5 天」「檔期五倍」是附件與 Ch 11 的假設。"""
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import human, table

E = case.ELEPHANT
PER_DAY = E["parcels_per_month"] / case.DAYS
IN_TRANSIT = PER_DAY * 1.5
EVENTS = PER_DAY * case.EVENTS_PER_PARCEL                      # 一天真的發生幾件新鮮事
PEAK_EVENTS = EVENTS * E["peak_day"] * case.PEAK_HOUR_SHARE / 3_600
PAGE = 500                                                     # 變更清單一頁幾筆
BATCH = 100                                                    # 批次查詢一次幾件


def asks(every_min): return IN_TRANSIT * 1_440 / every_min     # 逐件問：每天問幾「件」


def feed(every_min):
    """變更清單：每次至少問一頁，有多的再翻。回傳一天的請求數（平日，用平均估，是下限）。"""
    polls = 1_440 / every_min; return polls * max(1, EVENTS / polls / PAGE)


def main():
    print(f"[大象的量] 在途 {human(IN_TRANSIT)} 件；一天 {human(EVENTS)} 筆新事件，檔期最忙一小時每秒 {PEAK_EVENTS:.0f} 筆")
    rows = []
    for name, req, items, late in (
            ("逐件問，每小時", asks(60), asks(60), "60 分"), ("逐件問，每 5 分鐘", asks(5), asks(5), "5 分"),
            (f"批次 {BATCH} 件，每 5 分鐘", asks(5) / BATCH, asks(5), "5 分"),
            ("變更清單，每 1 分鐘", feed(1), EVENTS, "1 分"), ("推送，一筆一次", EVENTS, EVENTS, "幾秒")):
        rows.append((name, human(req), f"{req / 86_400:,.1f}" if req > 86_400 else f"{req / 86_400:.2f}", human(items), f"{max(0, 1 - EVENTS / items):.0%}", late))
    table(rows, ["問法", "請求／天", "每秒", "查出幾件／天", "至少白查", "問法本身多晚"], right=range(1, 6))
    n = PEAK_EVENTS * 60
    print(f"[檔期最忙一小時] 變更清單每分鐘要拿 {n:,.0f} 筆＝翻 {n / PAGE:.0f} 頁；推送每秒 {PEAK_EVENTS:.0f} 個請求打到大象的伺服器")


if __name__ == "__main__": main()
