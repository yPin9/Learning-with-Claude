"""放進叢集裡跑：8 條連線一直沿用，合計每 gap 秒送一筆。每行：時刻 狀態碼（0＝連線斷掉或逾時）"""
import http.client
import sys
import threading
import time
from urllib.parse import urlsplit

gap, url, conns, lock = float(sys.argv[1]), urlsplit(sys.argv[2]), 8, threading.Lock()


def worker(i):
    c, n = http.client.HTTPConnection(url.hostname, 80, timeout=2), 0
    while True:
        due = t0 + (i + n * conns) * gap
        n += 1
        time.sleep(max(0, due - time.time()))
        t = time.time()
        try:
            c.request("GET", "/")
            r = c.getresponse()
            r.read()
            code = r.status
        except (OSError, http.client.HTTPException):
            c.close()
            code = 0
        with lock:
            print(f"{t:.2f}", code, flush=True)


t0 = time.time()
for i in range(conns):
    threading.Thread(target=worker, args=(i,), daemon=True).start()
threading.Event().wait()
