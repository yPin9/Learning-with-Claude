"""切換那一刻要先想好的三件事。少一個可用區時剩下的應用主機夠不夠；同步待命的代價：每次提交多等一趟來回，熱點列的天花板跟著掉；不同步的代價：切換時少掉最後幾秒。"""
import sys

sys.path.insert(0, ".")
from ch01.options import API_MS, INDEX_FACTOR, PAGE_MS, api, api_e, views, views_e
from ch15.hotrow import HOLD, rate
from sdlab import case
from sdlab.stats import table

E = case.ELEPHANT; HOT = rate(E["parcels_per_month"], E["peak_day"])
TRIP = 2                                                 # 跨可用區同步提交多等 2 毫秒（假設，要自己量）


APP_MS = 13                                              # 應用程式自己每次花的毫秒數（Ch 7）


def half():
    """應用主機平分在兩個可用區，壞掉一區時還剩幾台、多忙。資料庫沒有排隊時的樂觀算法。"""
    rows = []
    for n, v, a in (("現在的檔期", views, api), ("加上大象", views + views_e, api + api_e)):
        for tag, f in (("沒有索引", 1), ("加了索引", INDEX_FACTOR)):
            need = (v * (APP_MS + PAGE_MS * f) + a * (APP_MS + API_MS * f)) / 1000
            rows.append((n, tag, f"{need:.1f}", *(f"{need / (k * case.WORKERS_PER_SERVER):.0%}" for k in (4, 2))))
    print("[少一個可用區] 應用主機要用幾個工作程序，占用多少"); table(rows, ["流量", "", "需要", "四台都在", "只剩兩台"], right=(2, 3, 4))


def main():
    half()
    print(f"[同步待命] 大象的每日統計那一列，檔期每秒要改 {HOT:.0f} 次")
    table([(n, f"{h} ms", f"{1000 / h:.0f}", f"{HOT / b / (1000 / h):.0%}") for n, h, b in
           (("現況，不同步", HOLD, 1), (f"現況，同步多等 {TRIP} ms", HOLD + TRIP, 1), ("拆 16 桶，同步", HOLD + TRIP, 16))], ["做法", "握鎖", "一列每秒最多", "占用"], right=(1, 2, 3))
    sec = lambda per: case.per_second(per)[1] + case.per_second(per, E["parcels_per_month"], E["peak_day"])[1]
    print(f"[不同步，切換時副本落後 1 秒] 檔期最忙一小時少掉約 {sec(case.EVENTS_PER_PARCEL):.0f} 筆事件、{sec(1):.0f} 張剛建立的包裹")


if __name__ == "__main__": main()
