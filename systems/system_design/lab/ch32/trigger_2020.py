"""如果 2020 年就寫了觸發條件，它會在什麼時候響？
簡化：假設單筆時間、每件事件數、檔期形狀從 2020 年到現在都沒有變；件數只有 2024-09 以後的資料。"""
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

rate = case.importer_rate()


def peak(per_day): return case.per_second(case.EVENTS_PER_PARCEL, per_day * case.DAYS)[1]


print(f"匯入器每秒最多 {rate:.0f} 筆")
rows = [(name, f"{d:,}", f"{peak(d):.0f}", f"{peak(d) / rate:.0%}") for name, d in
        (("2019 年", 20_000), ("2024-09", case.MONTH_START // case.DAYS), ("2026-12", case.MONTH_NOW // case.DAYS))]
table(rows, ["時間", "一天件數", "檔期最忙每秒", "占用"], right=(1, 2, 3))
per = peak(1)
print("可以寫的觸發條件：")
for limit in (.5, .75, 1): print(f"  占用到 {limit:.0%} → 一天 {rate * limit / per:,.0f} 件")
