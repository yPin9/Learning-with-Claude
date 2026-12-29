"""練習手冊用的小服務：候位室＋座位服務的隊伍，停在 INC-25 那天 12:41 的樣子。只聽 127.0.0.1。

GET  /status                成功率、隊伍、放行。每看一次，模擬時間前進 30 秒
GET  /queue                 隊伍裡有幾筆、其中幾筆已經扣款
POST /release?percent=10    候位室放行幾 %（minus=90 是「再減 90」，給你看它為什麼危險）
POST /queue/clear           清空座位服務的隊伍
"""
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

PEAK, CAN_DO, LATE = 60, 100, 800      # 每秒 60 位新客人；每秒做得完 100 筆；隊伍超過 800 筆，做完時對方已經逾時
AMPLIFY = 9                            # 大家逾時就重試，一筆變九筆


class Shop:
    def __init__(self, change="", queue=312_000):
        self.release, self.queue, self.change = 100, queue, change
        self.paid = 37 if change == "paid" else 0
        self.can_do = 3 if change == "seat-broken" else CAN_DO

    def tick(self, seconds=30):
        for _ in range(seconds):
            new = PEAK * self.release / 100 * (AMPLIFY if self.queue > LATE else 1)
            self.queue = max(0, self.queue + new - self.can_do)

    def ok(self):
        return 0 if self.queue > LATE else 100

    def get(self, path):
        if path == "/status":
            self.tick()
            return 200, f"release={self.release} success={self.ok()} queue={self.queue:.0f}"
        if path == "/queue":
            return 200, f"queue={self.queue:.0f} paid={self.paid}"
        return 404, "沒有這個位址"

    def post(self, path, q):
        if path == "/release":
            want = q.get("ratio" if self.change == "renamed" else "percent")     # 改名之後，舊的參數被安靜地忽略
            if want:
                self.release = int(float(want[0]) * (100 if self.change == "renamed" else 1))
            if "minus" in q:                                                         # 相對的寫法，送兩次就壞
                self.release = max(0, self.release - int(q["minus"][0]))
            return 200, "ok"
        if path == ("/seat/queue/clear" if self.change == "moved" else "/queue/clear"):
            self.queue = self.paid = 0
            return 200, "ok"
        return 404, "沒有這個位址"


@contextmanager
def serve(change=""):
    shop, lock = Shop(change), threading.Lock()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _do(self, f):
            with lock:
                code, body = f()
            b = (body + "\n").encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            self._do(lambda: shop.get(urlsplit(self.path).path))

        def do_POST(self):
            u = urlsplit(self.path)
            self._do(lambda: shop.post(u.path, parse_qs(u.query)))

    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{srv.server_port}", shop
    finally:
        srv.shutdown()
        srv.server_close()
