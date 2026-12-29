"""重演 INC-25：觸發因素只有 90 秒，四種處理各有什麼結果。"""
from concurrent.futures import ProcessPoolExecutor

from srelab.onsale import Setup, run, table

CASES = {
    "什麼都不做": {},
    "第 5 分鐘把訂單服務加到兩倍": dict(order_scale=(300, 2.0)),
    "第 5 分鐘重啟訂單服務": dict(order_restarts=(300,)),
    "第 5 分鐘清空座位服務的隊伍": dict(restarts=(300,)),
    "事先就不重試": dict(edge_retries=0, seat_retries=0),
}
SHOW = (0, 1, 2, 3, 4, 5, 6, 7, 9)


def one(item):
    name, kw = item
    return name, table(run(Setup(minutes=10, **kw)))


if __name__ == "__main__":
    print("[每分鐘的訂單成功率] 座位服務在 1:00～2:30 變慢，之後就恢復正常")
    print("  分鐘 " + "".join(f"{m:6}" for m in SHOW))
    with ProcessPoolExecutor(3) as ex:
        done = list(ex.map(one, CASES.items()))
    for name, rows in done:
        print("       " + "".join(f"{rows[m][3]:6.0%}" for m in SHOW) + f"   {name}")
    print("[每一筆訂單，座位服務被打幾次] 第 4 分鐘與第 7 分鐘")
    for name, rows in done:
        print(f"  {rows[4][2] / rows[4][1]:4.1f} 倍 → {rows[7][2] / rows[7][1]:4.1f} 倍   {name}")
