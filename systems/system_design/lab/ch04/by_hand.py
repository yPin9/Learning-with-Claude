"""紙上的整數算法，和精確算法差多少？"""
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

DAY = 100_000                                     # 一天 86,400 秒，紙上當成 10 萬
p = case.PARCELS_PER_MONTH; views, events = case.VIEWS_PER_PARCEL, case.EVENTS_PER_PARCEL
requests = p * (events + views + case.API_CALLS_PER_PARCEL)
rows = [("事件，平日平均", 200_000 * 8 / DAY, case.per_second(events)[0], "筆/秒"),
        ("事件，檔期最忙一小時", 200_000 * 8 / DAY * 4 * 4, case.per_second(events)[1], "筆/秒"),
        ("資料庫每月新增", 50e6 * 2_000 / 1e9, p * events * (case.ROW_BYTES + case.INDEX_BYTES) / 1e9, "GB"),
        ("照片每月新增", 6e6 * 500e3 / 1e12, p * case.PHOTO_KB * 1e3 / 1e12, "TB"),
        ("查詢頁每月流量", 30e6 * 1e6 / 1e12, p * views * case.PAGE_KB * 1e3 / 1e12, "TB"),
        ("除錯日誌每月寫入", 100e6 * 100e3 / 1e12, requests * case.LOG_KB * 1e3 / 1e12, "TB")]
table([(n, f"{a:,.1f}", f"{b:,.1f}", u, f"{a / b:.2f} 倍") for n, a, b, u in rows], ["", "紙上", "精確", "單位", "紙上÷精確"], right=(1, 2, 4))
worst = max(max(a / b, b / a) for _, a, b, _ in rows)
print(f"最大誤差 {worst:.2f} 倍")
sys.exit(0 if worst < 2 else 1)
