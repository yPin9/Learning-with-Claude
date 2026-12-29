"""真的 HTTP 服務：隊伍上限 500 和 8，同樣超載五成，使用者各看到什麼。

毫秒級的實測每次不同，所以印出來的比例取到最近的 10%。加 --raw 看原始數字。
"""
import sys
import time

from srelab import load, metrics
from srelab.svc import get, service

RAW = "--raw" in sys.argv


def scrape(s):
    return metrics.parse(get(s.url + "/metrics")[1])


def one(queue):
    with service("seat", workers=4, work_ms=50, queue=queue) as s:     # 4 ÷ 0.05 = 每秒最多 80 筆
        r = load.run(s.url, "open", rate=120, seconds=5, conns=64, timeout=0.6)
        t0 = time.perf_counter()
        while scrape(s)["queue_waiting", ()] and time.perf_counter() - t0 < 20:
            time.sleep(0.05)
        clear = time.perf_counter() - t0
        done = int(scrape(s).get(("http_requests_total", (("code", "200"),)), 0))
    n = len(r.rows)
    ok, gave_up, refused = (sum(c == want for c, _, _ in r.rows) for want in (200, 0, 503))
    assert n and ok + gave_up + refused == n, "有請求沒有被歸類"
    return n, ok, gave_up, refused, done, clear


near = lambda a, b: f" {a}/{b}" if RAW else f"約 {round(a / b, 1):.0%}"
print("[真的服務] 每秒最多 80 筆，送每秒 120 筆、共 5 秒；對方等 0.6 秒就離開")
for q in (500, 8):
    n, ok, gave_up, refused, done, clear = one(q)
    print(f"  隊伍上限 {q}")
    print(f"    使用者：成功{near(ok, n)}、等到放棄{near(gave_up, n)}、立刻被拒絕{near(refused, n)}")
    print(f"    服務：做完的工作裡，沒有人在等的{near(done - ok, done)}；"
          f"流量停止時，隊伍{'還要 1 秒以上才清空' if clear > 1 else '已經是空的' if clear < 0.2 else '還沒清空'}"
          + (f"（{clear:.1f} 秒）" if RAW else ""))
