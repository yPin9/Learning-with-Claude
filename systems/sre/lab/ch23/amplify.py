"""放大：每一層的次數相乘。重試在小毛病時很划算，在全面失敗時很貴。"""
import random
from concurrent.futures import ProcessPoolExecutor

from srelab.onsale import Setup, run, table
from srelab.resilience import RetryBudget

LAYERS = (("開演：入口 3 次 × 訂單 3 次", 3, 2), ("SRE 書的例子：三層各 4 次", 4, 3), ("AWS 的例子：五層各 3 次", 3, 5))
CASES = {
    "兩層都重試": {},
    "兩層都重試，訂單服務 worker 加倍": dict(order_workers=400),
    "只有訂單服務重試": dict(edge_retries=0),
    "只有訂單服務重試，而且只多試一次": dict(edge_retries=0, seat_retries=1),
    "都不重試": dict(edge_retries=0, seat_retries=0),
}


def flaky(p, budget, n=200_000, tries=3):
    """下游每次以機率 p 失敗，最多試 tries 次。回傳 (最後成功的比例, 平均送幾次)。"""
    rng, b, good, sent = random.Random(23), RetryBudget(0.1, 10) if budget else None, 0, 0
    for _ in range(n):
        if b:
            b.on_request(0)
        for i in range(tries):
            sent += 1
            if rng.random() >= p:
                good += 1
                break
            if i + 1 < tries and b and not b.allow_retry(0):
                break
    return good / n, sent / n


def one(kw):
    t = table(run(Setup(minutes=5, **kw)))
    return t[4][1], t[4][2], t[4][3]


if __name__ == "__main__":
    print("[最壞情況] 一個使用者動作，最底層被打幾次")
    for name, tries, layers in LAYERS:
        print(f"  {' × '.join([str(tries)] * layers)} ＝ {tries ** layers:3}   {name}")
    print("[重試什麼時候划算] 最多試 3 次，每次失敗互不相關")
    print("  下游失敗率  不重試    重試：成功  打幾次    有 10% 預算：成功  打幾次")
    for p in (0.01, 0.05, 0.3, 0.6, 1.0):
        (a, x), (c, y) = flaky(p, False), flaky(p, True)
        print(f"  {p:10.0%}  {1 - p:6.0%}  {a:12.1%}  {x:6.2f}  {c:18.1%}  {y:6.2f}")
    print("[模擬的第 4 分鐘] 變慢早在 2:30 就結束了；座位服務每秒最多做 100 筆")
    print("  每秒訂單  每秒打到座位  放大  成功率")
    with ProcessPoolExecutor(2) as ex:
        for name, (orders, hits, ok) in zip(CASES, ex.map(one, CASES.values())):
            print(f"  {orders:8.0f}  {hits:12.0f}  {hits / orders:4.1f}  {ok:6.0%}   {name}")
