"""真的服務：付安卡住時，跟付款無關的「查訂單」會不會一起倒（INC-03 的縮小版）。

訂單服務 8 個 worker 同時接兩種請求：/pay 會呼叫付安，/orders 不會。
比例取到最近的 5%，每次執行會略有不同。加 --raw 看原始數字。
"""
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from srelab import load
from srelab.svc import Service, get, service

RAW, WORKERS, PAY = "--raw" in sys.argv, 8, 5


class Order(Service):
    """只有 /pay 會呼叫下游。"""
    here = threading.local()

    def handle(self, path, traceparent=None):
        self.here.path = path
        return super().handle(path, traceparent)

    @property
    def down(self):
        return self._down if getattr(self.here, "path", "") == "/pay" else []

    @down.setter
    def down(self, urls):
        self._down = urls


def one(down_timeout):
    with service("fuan", workers=200, work_ms=50, queue=500) as fuan, \
            Order("order", workers=WORKERS, work_ms=10, queue=200, down=[fuan.url], down_timeout=down_timeout) as order:
        get(fuan.url + "/fault?extra_ms=20000", method="POST")        # 付安幾乎不回應
        with ThreadPoolExecutor(2) as ex:
            pay = ex.submit(load.run, order.url + "/pay", rate=PAY, seconds=6, conns=32, timeout=4)
            view = ex.submit(load.run, order.url + "/orders", rate=20, seconds=6, conns=32, timeout=1)
            pay.result()
            rows = view.result().rows
    return sum(r[0] == 200 for r in rows), len(rows)


if __name__ == "__main__":
    print(f"[真的服務] 付安卡住。每秒 {PAY} 筆付款、20 筆查訂單，共用 {WORKERS} 個 worker")
    print("  等付安幾秒  付款要占住幾個 worker  查訂單成功")
    waits = (0.5, 1, 3, 10)
    with ThreadPoolExecutor(4) as ex:
        for t, (good, n) in zip(waits, ex.map(one, waits)):
            assert n, "沒有送出任何請求"
            share = f"{good}/{n}" if RAW else "幾乎全部" if good > 0.95 * n else f"約 {round(good / n * 20) * 5}%"
            need = PAY * t
            print(f"  {t:>7g} 秒  {need:>13g}{'（超過 8）' if need > WORKERS else '　　　　　'}  {share}")
