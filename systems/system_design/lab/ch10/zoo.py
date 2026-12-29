"""多養一種儲存，一年多少錢？人日全部是假設，寫出來是為了讓人反駁。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

#        每年人日：升級  備份與還原演練  監測與故障  權限與稽核  同步與對帳  教會別人
KINDS = {"物件儲存（代管）": (0, 1, 1, 2, 2, 1),
         "快取（代管）": (1, 0, 4, 1, 4, 2),
         "搜尋服務（自管 2 台）": (6, 3, 8, 2, 8, 4),
         "欄式分析庫（自管 1 台）": (4, 3, 5, 2, 8, 5)}
HOST = {"物件儲存（代管）": 0, "快取（代管）": costs.price("cache.8gb"), "搜尋服務（自管 2 台）": 2 * costs.price("app.server"), "欄式分析庫（自管 1 台）": costs.price("app.server")}


def yearly(kind, factor=1.0): return sum(KINDS[kind]) * factor * case.PERSON_DAY + HOST[kind] * 12


def main():
    q = case.TEAM_DAYS_PER_QUARTER * 4
    print(f"人日 NT${case.PERSON_DAY:,}；團隊一年排得進專案的約 {q} 人日")
    table([(k, sum(d), f"{sum(d) / q:.0%}", f"{HOST[k] * 12:,.0f}", f"{yearly(k):,.0f}", f"{yearly(k, .5):,.0f}～{yearly(k, 2):,.0f}") for k, d in KINDS.items()],
          ["多養一種", "人日／年", "占團隊", "主機／年", "合計 NT$／年", "人日猜錯一倍時"], right=range(1, 6))
    gb = case.parcels_kept() * case.EVENTS_PER_PARCEL * 1_200 / 1e9; db_, obj = gb * costs.price("db.storage"), gb * costs.price("object.standard")
    print(f"[搬走原始訊息] {gb:,.0f} GB；放資料庫每月 NT${db_:,.0f}，放物件儲存 NT${obj:,.0f}，一年省 NT${(db_ - obj) * 12:,.0f}")
    print(f"[如果照片放進資料庫] {case.parcels_kept() * case.PHOTO_KB / 1e6:,.0f} GB × {costs.price('db.storage'):.0f} ＝ 每月 NT${case.parcels_kept() * case.PHOTO_KB / 1e6 * costs.price('db.storage'):,.0f}；現在放物件儲存 NT${costs.bill('2026-12')['物件儲存']:,}")


if __name__ == "__main__": main()
