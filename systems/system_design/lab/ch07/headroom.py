"""每一種資源還能撐幾個月。成長率是假設（每月 3%、5%、8%）；大象 2027-04 加入，自己的量也跟著同一個成長率長。
簡化：每個月都用「如果這個月辦檔期」的最忙一小時來算；資料庫的占用上限訂 75%（見 Ch 1、Ch 6）。"""
import math
import sys

sys.path.insert(0, ".")
from ch01.options import API_MS, INDEX_FACTOR, PAGE_MS
from sdlab import case
from sdlab.stats import table

E, LIMIT, HORIZON = case.ELEPHANT, .75, 60
RATES = (1.03, 1.05, 1.08)
JOINS = 3                                                # 2027-01 是第 0 個月，04 月是第 3 個月
RAW_BYTES = 1_200                                        # 沒人讀過的物流商原始訊息


def peak(per_parcel, ours, theirs):
    """最忙一小時每秒幾次。ours、theirs 是每月件數。"""
    return case.per_second(per_parcel, ours)[1] + (case.per_second(per_parcel, theirs, E["peak_day"])[1] if theirs else 0)


def db_slots(ours, theirs, factor=INDEX_FACTOR, cap=math.inf):
    """主庫平均要用幾個位置：查詢頁＋API＋寫事件。cap 是匯入器每秒上限，它擋住了一部分寫入。"""
    api = (ours * case.PEAK_DAY + theirs * E["peak_day"]) / case.DAYS * case.API_CALLS_PER_PARCEL / 86_400
    return (peak(case.VIEWS_PER_PARCEL, ours, theirs) * PAGE_MS * factor + api * API_MS * factor + min(cap, peak(case.EVENTS_PER_PARCEL, ours, theirs)) * case.IMPORT_DB_MS) / 1000


def hot_gb(ours, theirs, raw): return (ours + theirs) * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES - (0 if raw else RAW_BYTES)) / 1e9


def months(use, limit, growth, elephant):
    """第一個用量超過上限的月份；60 個月內都沒有就回傳 None。"""
    for m in range(HORIZON + 1):
        if use(case.PARCELS_PER_MONTH * growth ** m, E["parcels_per_month"] * growth ** (m - JOINS) if elephant and m >= JOINS else 0) > limit: return m
    return None


def show(m): return "已經超過" if m == 0 else f">{HORIZON}" if m is None else str(m)


CASES = [("主庫 16 位置，現況", lambda a, b: db_slots(a, b, 1, case.importer_rate()), 16 * LIMIT),
         ("主庫 16 位置，加索引", db_slots, 16 * LIMIT), ("主庫 32 位置，加索引", db_slots, 32 * LIMIT), ("主庫 64 位置，加索引", db_slots, 64 * LIMIT),
         ("匯入器 ×1", lambda a, b: peak(case.EVENTS_PER_PARCEL, a, b), case.importer_rate()), ("匯入器 ×4", lambda a, b: peak(case.EVENTS_PER_PARCEL, a, b), case.importer_rate() * 4),
         ("30 天熱資料進 64 GB 記憶體，現況", lambda a, b: hot_gb(a, b, True), 64), ("同上，原始訊息移走", lambda a, b: hot_gb(a, b, False), 64)]


def seesaw():
    now = case.PARCELS_PER_MONTH, 0; both = case.PARCELS_PER_MONTH, E["parcels_per_month"]
    rows = [(n, *(f"{db_slots(*p, cap=c):.1f}" for p in (now, both))) for n, c in (("匯入器每秒 105 筆（Ch 1 的算法）", case.importer_rate()), ("匯入器不再是瓶頸", math.inf))]
    print("[修好一個，換下一個] 加索引後，主庫平均要用幾個位置（有 16 個，75% 是 12.0 個）"); table(rows, ["", "現在", "加上大象"], right=(1, 2))


def doubling():
    rows = [(f"每月 {(g - 1):.0%}", f"{g ** 12:.1f} 倍", f"{math.log(2) / math.log(g):.0f}") for g in RATES]
    print("[加倍一次買到多久]"); table(rows, ["成長", "一年後", "容量加倍撐幾個月"], right=(1, 2))


def restore(mb_per_s=200):
    row = case.ROW_BYTES + case.INDEX_BYTES; rows = [(n, f"{gb:,.0f}", f"{gb * 1000 / mb_per_s / 60:.0f}") for n, gb in (("現況", case.db_gb()), ("原始訊息移走", case.db_gb() * (row - RAW_BYTES) / row))]
    print(f"[還原要多久] 假設每秒還原 {mb_per_s} MB"); table(rows, ["", "GB", "分鐘"], right=(1, 2))


if __name__ == "__main__":
    print("[還有幾個月] 從 2027-01 起算，碰到上限的月數")
    table([(n, *(show(months(u, lim, g, e)) for e in (False, True) for g in RATES)) for n, u, lim in CASES],
          ["資源", "自己 3%", "5%", "8%", "加大象 3%", "5%", "8%"], right=range(1, 7))
    seesaw(); doubling(); restore()
