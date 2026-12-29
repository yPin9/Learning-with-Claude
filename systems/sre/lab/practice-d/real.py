"""把設定放到真的服務上（縮成三分之一）：座位服務慢 4 秒，之後還有沒有人買得到？

uv run python practice-d/real.py                二月的設定與參考解答，同時跑
uv run python practice-d/real.py <資料夾>       二月的設定與你的 plan.json
只起自己的本機服務。加 --raw 看原始數字。
"""
import json
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from ch02.text import pad                                             # noqa: E402
from srelab.resilience import RetryBudget                             # noqa: E402
from srelab.svc import Service, get                                   # noqa: E402

SMALL, WARM, SLOW, REST, WATCH, THINK = 3, 2, 4, 4, 4, 0.5            # 縮小幾倍；各階段幾秒；兩步之間想幾秒
RATE = {"order": 14 / SMALL, "map": 13 / SMALL, "report": 5 / SMALL}


class Retry:
    """一層呼叫方：逾時、次數、預算。多執行緒，所以預算要上鎖。"""

    def __init__(self, timeout, tries, ratio):
        self.timeout, self.tries, self.lock = timeout, tries, threading.Lock()
        self.budget = RetryBudget(ratio, 20 / SMALL) if ratio else None

    def call(self, url):
        with self.lock:
            if self.budget:
                self.budget.on_request(0)
        for n in range(self.tries):
            if n:
                with self.lock:
                    if self.budget and not self.budget.allow_retry(0):
                        return False
            if get(url, self.timeout)[0] == 200:
                return True
        return False


class Tier(Service):
    """路徑就是等級：/pay、/order、/map、/report。每一級各有自己的隊伍門檻。"""

    def __init__(self, name, limits=None, nxt=None, **kw):
        super().__init__(name, **kw)
        self.limits, self.nxt, self.kind = limits, nxt, threading.local()

    def handle(self, path, traceparent=None):
        self.kind.now = path
        return super().handle(path, traceparent)

    def _work(self, trace):
        kind = self.kind.now
        if self.limits and self.waiting >= self.limits[kind[1:]]:
            return 503, "先讓給更接近完成的人\n"
        if not self.nxt:
            return super()._work(trace)
        with self.sem:                                                # 等下游的時候，worker 一直被占住
            return (200, "ok\n") if self.nxt[0].call(self.nxt[1] + kind) else (502, "下游失敗\n")


def trial(s):
    """回傳：故障結束 REST 秒之後，開始買的人有多少買到；座位服務那時還排著幾筆。"""
    n = max(1, round(s["seat_machines"] * 1.25 / SMALL))
    limits = {k: max(1, round(v / SMALL)) if v else 0 for k, v in s["shed"].items()} if s["shed"] else None
    queue = 5000 if s["seat_queue"] is None else max(1, round(s["seat_queue"] / SMALL))
    seat = Tier("seat", limits, workers=n, work_ms=1000 * n / (s["seat_machines"] * 12.5 / SMALL), queue=queue)
    out, lock, stop = [], threading.Lock(), WARM + SLOW + REST + WATCH
    with seat:
        order = Tier("order", nxt=(Retry(s["order_timeout"], s["order_tries"], s["retry_budget"]), seat.url), workers=200 // SMALL)
        with order:
            edge = Retry(s["edge_timeout"], s["edge_tries"], s["retry_budget"])

            def buyer(at):
                ok = edge.call(f"{order.url}/order")
                for _ in range(2):
                    if ok:
                        time.sleep(THINK)
                        ok = edge.call(f"{order.url}/pay")
                with lock:
                    out.append((at, ok))

            def stream(kind):
                k = 0
                while (at := k / RATE[kind]) < stop:
                    time.sleep(max(0, began + at - time.perf_counter()))
                    if kind == "order":
                        threading.Thread(target=buyer, args=(at,), daemon=True).start()
                    elif not (kind == "report" and s["report_off"]):
                        threading.Thread(target=edge.call, args=(f"{order.url}/{kind}",), daemon=True).start()
                    k += 1
            began = time.perf_counter()
            ts = [threading.Thread(target=stream, args=(k,), daemon=True) for k in RATE]
            for t in ts:
                t.start()
            time.sleep(WARM)
            get(f"{seat.url}/fault?extra_ms={3000 * seat.work:.0f}", method="POST")       # 變成四倍慢
            time.sleep(SLOW)
            get(f"{seat.url}/fault?extra_ms=0", method="POST")
            for t in ts:
                t.join()
            left = seat.waiting
            time.sleep(1.5)                                                                # 等最後一批買完
    done = [ok for at, ok in out if at >= WARM + SLOW + REST]
    n = int(stop * RATE["order"]) + 1                                                      # 還沒得到答案的人算沒買到
    want = sum(WARM + SLOW + REST <= k / RATE["order"] < stop for k in range(n))
    return sum(done) / want, left


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--raw"]
    now = json.loads((HERE / "now.json").read_text(encoding="utf-8"))
    mine = Path(args[0]) if args else HERE / "solution"
    if set(change := json.loads((mine / "plan.json").read_text(encoding="utf-8"))["change"]) & {"breaker", "door", "drop_expired", "backoff"}:
        print("提醒：這支程式沒有做斷路器、候位室、丟過期與退避，那幾項會被忽略")
    label = "參考解答" if not args else mine.name
    got = {}
    both = [threading.Thread(target=lambda k=k, s=s: got.update({k: trial(s)})) for k, s in
            {"二月的設定": now, label: {**now, **change}}.items()]
    for t in both:
        t.start()
    for t in both:
        t.join()
    print(f"[真的服務，縮成三分之一] 座位服務慢 {SLOW} 秒、恢復 {REST} 秒之後，才開始買的人")
    for k in ("二月的設定", label):
        rate, left = got[k]
        word = "幾乎都買到" if rate >= 0.85 else "幾乎都買不到" if rate <= 0.15 else "只有一部分買到"
        print("  " + pad(k, 14) + (f"{rate:.0%}，還排著 {left} 筆" if "--raw" in sys.argv else
                                   f"{word}；座位服務還排著{'一百筆以上' if left >= 100 else '不到十筆' if left < 10 else '幾十筆'}"))
