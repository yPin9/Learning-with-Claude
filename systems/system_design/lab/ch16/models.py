"""獨立到什麼程度，一個月多少錢？單價是 prices.csv 的虛構數字；人日是假設。"""
import csv
import sys

sys.path.insert(0, ".")
from ch07.headroom import db_slots
from sdlab import case, costs
from sdlab.stats import pct, table

P, E = case.PARCELS_PER_MONTH, case.ELEPHANT["parcels_per_month"]
DB, APP = costs.price("db.16vcpu"), costs.price("app.server")
#         主機與儲存（月）  每月多幾人日  一次性人日
OPTIONS = {"A 全部共用，不設額度": (0, 0, 0),
           "B 共用，加每家上限與額度": (0, .5, 5),
           "C 再給大象專用的工作程序": (0, .5, 7),
           "D 大象獨立一個資料庫（主＋副本）": (2 * DB, 3, 25),
           "E 大象獨立整套（再加兩台應用主機）": (2 * DB + 2 * APP, 5, 35)}


def main():
    with open("data/tenants.csv", encoding="utf-8") as f: rows = list(csv.DictReader(f))
    fee = pct([int(r["monthly_fee"]) for r in rows], 50); slot = DB / case.DB_SLOTS
    print(f"[每家一套划算嗎] 中位數的店月費 NT${fee:,}；資料庫一個位置一個月 NT${slot:,.0f}")
    both, ours, ele = db_slots(P, E), db_slots(P, 0), db_slots(0, E)
    print(f"[兩套各要留空檔] 主庫位置：合在一起 {both:.1f}／16（{both / 16:.0%}）；分開是現有店家 {ours:.1f}／16（{ours / 16:.0%}）與大象 {ele:.1f}／16（{ele / 16:.0%}）")
    print("[大象的五種做法] 人日是假設，每人日 NT$8,000")
    table([(n, f"{h:,.0f}", f"{d:g}", f"{h + d * case.PERSON_DAY:,.0f}", f"{once:g}") for n, (h, d, once) in OPTIONS.items()], ["做法", "主機／月", "人日／月", "合計／月", "一次性人日"], right=range(1, 5))
    n = 300; print(f"[靠審查清單] 假設一年新增 {n} 條 SQL，每條漏寫又沒被看出來的機會 0.2%：一年至少漏一條的機率 {1 - .998 ** n:.0%}")


if __name__ == "__main__": main()
