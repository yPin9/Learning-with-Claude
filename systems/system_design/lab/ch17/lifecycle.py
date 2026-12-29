"""留幾個月，要多少空間和錢。單價在 data/prices.csv（虛構）；件數照 28 個月直線成長的實際累積。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

P = costs.price
STEP = (case.MONTH_NOW - case.MONTH_START) / (case.RETENTION_MONTHS - 1)
BY_MONTH = [case.MONTH_START + STEP * i for i in range(case.RETENTION_MONTHS)]     # 2024-09 到 2026-12，每月件數
RAW = 1_200                                                                       # 每筆事件裡的原始訊息
RESTORE_MB = 200                                                                  # 還原速度，同 Ch 7 的假設


def parcels(months, history=BY_MONTH): return sum(history[-months:])


def gb(n, raw): return n * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES - (0 if raw else RAW)) / 1e9


def policies():
    print("[資料庫留幾個月] 只看現在的量，不含大象"); rows = []
    for name, m, raw in (("現在：不刪，含原始訊息", 28, True), ("24 個月，含原始訊息", 24, True), ("不刪，原始訊息搬走", 28, False), ("24 個月，原始訊息搬走", 24, False), ("12 個月，原始訊息搬走", 12, False)):
        g = gb(parcels(m), raw); rows.append((name, f"{g:,.0f}", f"{g * P('db.storage'):,.0f}", f"{g * 1000 / RESTORE_MB / 60:.0f}"))
    table(rows, ["做法", "GB", "每月 NT$", "還原要幾分"], right=(1, 2, 3))


def growth():
    """一年後與兩年後：不刪會一直長；有期限就跟著每月件數走。"""
    print("[時間往後走] 原始訊息已搬走，照原來的直線成長，不含大象"); rows = []
    for later in (0, 12, 24):
        h = BY_MONTH + [case.MONTH_NOW + STEP * i for i in range(1, later + 1)]
        rows.append((f"{later} 個月後", *(f"{gb(parcels(m or len(h), h), False):,.0f}" for m in (None, 24, 12))))
    table(rows, ["", "不刪 GB", "24 個月 GB", "12 個月 GB"], right=(1, 2, 3))


def photos():
    size = lambda n: n * case.PHOTO_KB / 1e6
    all_, half, year = size(parcels(28)), size(parcels(6)), size(parcels(12)); look = size(case.PARCELS_PER_MONTH) * .001    # 每月調閱封存照片：千分之一個月的量（假設）
    std, arc, get = P("object.standard"), P("object.archive"), P("object.retrieve"); print("[簽收照片] 每月 NT$，封存的調閱量是假設")
    table([("現在：全部放標準層，不刪", f"{all_:,.0f}", f"{all_ * std:,.0f}"), ("半年後放封存，不刪", f"{all_:,.0f}", f"{half * std + (all_ - half) * arc + look * get:,.0f}"),
           ("半年後放封存，一年刪掉", f"{year:,.0f}", f"{half * std + (year - half) * arc + look * get:,.0f}"), ("半年就刪掉", f"{half:,.0f}", f"{half * std:,.0f}")], ["做法", "GB", "每月 NT$"], right=(1, 2))


def names():
    """姓名電話留幾天：蓋得住幾成的客服單，要抱著幾個人的資料。"""
    with open("ch17/ticket_age.csv", encoding="utf-8") as f: t = [(int(r["to_day"]), int(r["tickets"])) for r in csv.DictReader(f)]
    n = sum(x for _, x in t); day = case.PARCELS_PER_MONTH / case.DAYS; rows = []
    print(f"[姓名電話留幾天] 客服單 {n} 張的合成樣本，問到的包裹已經結案多久")
    for d in (30, 60, 90, 180, 365):
        miss = sum(x for to, x in t if to > d); rows.append((f"{d} 天", f"{1 - miss / n:.1%}", miss, f"{day * d / 1e4:,.0f} 萬"))
    rows.append(("現在：不刪", "100.0%", 0, f"{case.parcels_kept() / 1e4:,.0f} 萬")); table(rows, ["結案後留", "蓋得住", "蓋不住幾張", "手上有幾件的個資"], right=(1, 2, 3))


def leaving():
    """大象用滿 24 個月後離開，一筆一筆刪要多久。每秒刪幾筆是假設，刪太快會擠到線上。"""
    e = case.ELEPHANT["parcels_per_month"] * 24 * case.EVENTS_PER_PARCEL; print(f"[大象兩年後離開] 事件 {e / 1e8:.2f} 億筆，交錯在 24 個月份裡")
    table([(f"{r:,}", f"{e / r / 3600:,.0f}", f"{e / r / 3600 / 6:,.0f}") for r in (1_000, 3_000, 10_000)], ["每秒刪幾筆", "要幾小時", "每晚跑 6 小時要幾晚"], right=(0, 1, 2))
    g = parcels(24) * case.EVENTS_PER_PARCEL * RAW / 1e9; print(f"  原始訊息 24 個月約 {g:,.0f} GB，逐檔讀出、拿掉一家店再寫回，每秒 {RESTORE_MB} MB 要 {g * 2000 / RESTORE_MB / 3600:.1f} 小時")


if __name__ == "__main__": policies(); growth(); photos(); names(); leaving()
