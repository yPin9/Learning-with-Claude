"""四個真的小服務：入口 → 訂單 → 座位、付款。訂單的「新版」遇到折扣碼會卡住再失敗。

和 INC-24 一樣是 6% 左右出錯；折扣碼這個細節是本章虛構的。run() 回傳全部的日誌（已轉成 dict）。
"""
import json
import os
import threading
import time

from srelab import load
from srelab.svc import Service, get

EVERY, STUCK = 16, 0.85                       # 每 16 筆有一筆帶折扣碼；查折扣碼等 0.85 秒後放棄


class Order(Service):
    """每 16 筆有一筆帶折扣碼，先問完座位，再卡在折扣碼，最後失敗。"""

    def __init__(self, *a, notes, **kw):
        super().__init__(*a, **kw)
        self.notes, self.n, self.count = notes, 0, threading.Lock()

    def _work(self, trace):
        with self.count:
            self.n += 1
            coupon = self.n % EVERY == 0
        note = self.notes[trace] = {"version": "2.31", "coupon": coupon}
        if not coupon:
            return super()._work(trace)
        with self.sem:
            time.sleep(self.work)
            get(self.down[0], 1, {"traceparent": f"00-{trace}-{os.urandom(8).hex()}-01"})
            time.sleep(STUCK)
        note["error"] = "coupon lookup timeout"
        return 500, "折扣碼查詢逾時\n"


class ForgetfulEdge(Service):
    """收到編號、自己也記了，往後呼叫時卻沒有帶上同一個。"""

    def _work(self, trace):
        return super()._work(os.urandom(16).hex())


def run(forget=False, n=320, rate=100):
    lines, notes = [], {}

    def log(line):
        row = json.loads(line)
        if row["service"] == "order":
            row |= notes.get(row["trace_id"], {})
        row["start"] = row["ts"] - row["ms"] / 1000              # 日誌在做完時才寫，往回推開始的時刻
        lines.append(row)

    seat = Service("seat", workers=16, work_ms=15, log=log).start()
    pay = Service("payment", workers=16, work_ms=30, log=log).start()
    order = Order("order", workers=64, work_ms=5, down=[seat.url, pay.url], log=log, notes=notes).start()
    edge = (ForgetfulEdge if forget else Service)("edge", workers=64, work_ms=1, down=[order.url], log=log).start()
    load.run(edge.url, "open", rate=rate, seconds=n / rate, conns=64)
    time.sleep(0.2)
    for s in (edge, order, pay, seat):
        s.stop()
    return lines
