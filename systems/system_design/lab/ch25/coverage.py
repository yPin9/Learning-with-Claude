"""影子要跑多久：很少出現的規則，在這段時間裡至少出現一次的機率。假設每天各自獨立。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

WINDOWS = [("7 天", 7), ("14 天", 14), ("28 天", 28), ("90 天", 90), (f"重播 {case.RETENTION_MONTHS} 個月", case.RETENTION_MONTHS * 30)]
RULES = [("每天", 1), ("平均每週一次", 1 / 7), ("平均每月一次", 1 / 30), ("平均每季一次", 1 / 91), ("平均每年一次", 1 / 365)]
table([(n, *(f"{1 - (1 - p) ** d:.0%}" for _, d in WINDOWS)) for n, p in RULES], ["這條規則多常用到", *(n for n, _ in WINDOWS)], right=range(1, 6))
share = {r["carrier"]: float(r["share"]) for r in costs.read("carriers.csv")}["山羌物流"]
day = case.PARCELS_PER_MONTH / case.DAYS * case.EVENTS_PER_PARCEL * share
print(f"[14 天零差異說明什麼] 山羌一天 {day:,.0f} 筆，兩週 {day * 14 / 1e4:,.0f} 萬筆都一樣；每年一次的規則仍有 {(1 - 1 / 365) ** 14:.0%} 的機會一次都沒遇到")
