"""關機有禮貌的服務：多接幾秒新的、請老客人換連線、等手上的做完才走。放進容器裡用 python -c 跑。

參數：名稱 多接幾秒 每筆幾毫秒
"""
import signal
import sys
import threading
import time

from srelab.svc import Service

name, linger, work = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
s, busy, lock = Service(name, 8080, 32, work, host="0.0.0.0"), 0, threading.Lock()
Handler = s.http.RequestHandlerClass
plain_get, plain_end = Handler.do_GET, Handler.end_headers


def do_get(self):
    global busy
    with lock:
        busy += 1
    try:
        plain_get(self)
    finally:
        with lock:
            busy -= 1


def end_headers(self):
    if s.stopping:
        self.send_header("Connection", "close")        # 請對方下一筆改用新連線，就會連到別的 Pod
    plain_end(self)


Handler.do_GET, Handler.end_headers = do_get, end_headers
term = threading.Event()
signal.signal(signal.SIGTERM, lambda *_: term.set())
s.start()
term.wait()
s.stopping = True                                      # readyz 開始回 503
time.sleep(linger)                                     # 還沒收到消息的人，繼續服務
while busy:                                            # 手上的做完
    time.sleep(0.05)
s.stop()
