"""小型壓測器。只打本機（與自己叢集裡的服務），速率與連線數有上限，避免把別人的服務或這台電腦打滿。

open    照固定時刻表送，遲到也記帳（回應時間從「該送的時刻」算起）
closed  固定幾個人，等到回覆才送下一個（wrk、ab 的預設形狀）

uv run python -m srelab.load --url http://127.0.0.1:9001/ --mode open --rate 100 --seconds 5
"""
import argparse
import http.client
import threading
import time
from urllib.parse import urlsplit

from .sim import pct

MAX_RATE, MAX_CONN = 1000, 64


class Result:
    def __init__(self):
        self.rows, self.lock, self.seconds = [], threading.Lock(), 0.0   # (狀態碼, 從該送的時刻算, 從真的送出算)

    def add(self, *row):
        with self.lock:
            self.rows.append(row)

    def summary(self):
        ok = [r for r in self.rows if r[0] == 200]
        ms = lambda xs, q: round(pct(xs, q) * 1000, 1)
        return {"sent": len(self.rows), "ok": len(ok), "rps": round(len(self.rows) / self.seconds, 1),
                "p50_ms": ms([r[1] for r in ok], 50), "p99_ms": ms([r[1] for r in ok], 99),
                "p99_from_send_ms": ms([r[2] for r in ok], 99)}


def run(url, mode="open", rate=100, seconds=3.0, conns=16, timeout=5.0):
    u = urlsplit(url)
    if u.hostname not in ("127.0.0.1", "::1") and "." in u.hostname:      # 沒有點的名稱：localhost 或叢集內的服務名
        raise SystemExit(f"拒絕：{u.hostname} 不是本機。這個壓測器只打你自己在本機或自己叢集裡啟動的服務。")
    if not 0 < rate <= MAX_RATE or not 0 < conns <= MAX_CONN:
        raise SystemExit(f"拒絕：rate 上限 {MAX_RATE}、conns 上限 {MAX_CONN}")
    res, lock, nxt, t0 = Result(), threading.Lock(), [0], time.perf_counter() + 0.05
    n = int(rate * seconds)

    def worker():
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
        while True:
            if mode == "open":
                with lock:
                    i, nxt[0] = nxt[0], nxt[0] + 1
                if i >= n:
                    break
                due = t0 + i / rate
                if (d := due - time.perf_counter()) > 0:
                    time.sleep(d)
            else:
                due = max(t0, time.perf_counter())
                if due - t0 >= seconds:
                    break
            sent = time.perf_counter()
            try:
                c.request("GET", u.path or "/")
                r = c.getresponse()
                r.read()
                code = r.status
            except OSError:
                c.close()
                code = 0
            end = time.perf_counter()
            res.add(code, end - due, end - sent)
        c.close()

    ts = [threading.Thread(target=worker, daemon=True) for _ in range(conns)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    res.seconds = time.perf_counter() - t0
    return res


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--url", required=True)
    p.add_argument("--mode", choices=("open", "closed"), default="open")
    p.add_argument("--rate", type=float, default=100)
    p.add_argument("--seconds", type=float, default=3)
    p.add_argument("--conns", type=int, default=16)
    a = p.parse_args()
    for k, v in run(a.url, a.mode, a.rate, a.seconds, a.conns).summary().items():
        print(f"{k:18}{v}")


if __name__ == "__main__":
    main()
