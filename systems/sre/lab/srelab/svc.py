"""可注入故障的小服務：固定數量的 worker、有上限的隊伍、可接下游，附 /metrics。

GET  /            做事（可呼叫下游），成功 200；隊伍滿 503；注入的錯誤 500；下游失敗 502
GET  /healthz     活著就 200（--boot 期間 503）   GET /readyz   啟動中、關機中或被標成不接客時 503
GET  /metrics     Prometheus 文字格式
POST /fault?extra_ms=300&error=0.2&ready=0   注入延遲、錯誤比例、不接客；沒給的欄位不變
POST /fault?burn_ms=50&mem_mb=200            每個請求燒 CPU 毫秒數、常駐多占的記憶體（給 Kubernetes 的章節）

程式內：with service("order", workers=4, work_ms=20) as s: ... s.url
命令列：uv run python -m srelab.svc --name order --port 0 --workers 4 --work-ms 20 --down http://127.0.0.1:9001
"""
import argparse
import http.client
import json
import os
import random
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from .metrics import Registry


def get(url, timeout=5.0, headers=None, method="GET"):
    """回傳 (狀態碼, 內容)。連不上或逾時回 (0, 原因)。"""
    u = urlsplit(url)
    c = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
    try:
        c.request(method, (u.path or "/") + (f"?{u.query}" if u.query else ""), headers=headers or {})
        r = c.getresponse()
        return r.status, r.read().decode()
    except OSError as e:
        return 0, type(e).__name__
    finally:
        c.close()


class _Server(ThreadingHTTPServer):
    daemon_threads, request_queue_size, allow_reuse_address = True, 256, True

    def handle_error(self, request, client_address):
        pass                                           # 呼叫方逾時離開是常態，不印堆疊


class Service:
    def __init__(self, name, port=0, workers=4, work_ms=20, queue=64, down=(), down_timeout=2.0,
                 down_retries=0, log=None, host="127.0.0.1", boot=0.0):
        self.name, self.work, self.queue, self.down = name, work_ms / 1000, queue, list(down)
        self.down_timeout, self.down_retries, self.log = down_timeout, down_retries, log
        self.fault = {"extra_ms": 0.0, "error": 0.0, "ready": 1.0, "burn_ms": 0.0, "mem_mb": 0.0}
        self.booted, self.ballast = time.monotonic() + boot, b""
        self.sem, self.lock, self.waiting, self.stopping = threading.Semaphore(workers), threading.Lock(), 0, False
        self.rng = random.Random(name)
        r = self.reg = Registry()
        self.m_req = r.counter("http_requests_total", "處理過的請求")
        self.m_lat = r.histogram("http_request_duration_seconds", "從收到到回覆的秒數")
        self.m_wait = r.gauge("queue_waiting", "正在等 worker 的請求")
        self.m_down = r.counter("downstream_requests_total", "呼叫下游的次數，含重試")
        self.m_wait.set(0)
        outer = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            disable_nagle_algorithm = True

            def log_message(self, *a):
                pass

            def _send(self, code, body, ctype="text/plain; charset=utf-8"):
                b = body.encode()
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                path = urlsplit(self.path).path
                up = time.monotonic() >= outer.booted
                if path == "/healthz":
                    return self._send(200 if up else 503, "ok\n" if up else "booting\n")
                if path == "/readyz":
                    ready = up and outer.fault["ready"] and not outer.stopping
                    return self._send(200 if ready else 503, "ready\n" if ready else "not ready\n")
                if path == "/metrics":
                    return self._send(200, outer.reg.expose(), "text/plain; version=0.0.4; charset=utf-8")
                self._send(*outer.handle(path, self.headers.get("traceparent")))

            def do_POST(self):
                u = urlsplit(self.path)
                if u.path != "/fault":
                    return self._send(404, "只有 /fault 收 POST\n")
                new = {k: float(v[0]) for k, v in parse_qs(u.query).items()}
                if bad := set(new) - set(outer.fault):
                    return self._send(400, f"不認得的欄位 {sorted(bad)}\n")
                outer.fault.update(new)
                if "mem_mb" in new:
                    outer.ballast = b"\x01" * int(new["mem_mb"] * 2**20)      # 寫入非零值，記憶體才真的被占用
                self._send(200, json.dumps(outer.fault) + "\n")

        self.http = _Server((host, port), H)
        self.port = self.http.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}"

    def handle(self, path, traceparent=None):
        t0 = time.perf_counter()
        trace = (traceparent or "").split("-")[1] if (traceparent or "").count("-") == 3 else os.urandom(16).hex()
        code, body = self._work(trace)
        dt = time.perf_counter() - t0
        self.m_req.inc(code=code)
        self.m_lat.observe(dt)
        if self.log:
            self.log(json.dumps({"ts": round(time.time(), 3), "service": self.name, "path": path, "code": code,
                                 "ms": round(dt * 1000, 1), "trace_id": trace}, ensure_ascii=False))
        return code, body

    def _work(self, trace):
        with self.lock:
            if self.waiting >= self.queue:
                return 503, "隊伍滿了\n"
            self.waiting += 1
            self.m_wait.set(self.waiting)
        self.sem.acquire()
        with self.lock:
            self.waiting -= 1
            self.m_wait.set(self.waiting)
        try:
            time.sleep(self.work + self.fault["extra_ms"] / 1000)
            end = time.thread_time() + self.fault["burn_ms"] / 1000
            while time.thread_time() < end:
                pass
            if self.rng.random() < self.fault["error"]:
                return 500, "注入的錯誤\n"
            for url in self.down:
                for _ in range(1 + self.down_retries):
                    code, _ = get(url, self.down_timeout, {"traceparent": f"00-{trace}-{os.urandom(8).hex()}-01"})
                    self.m_down.inc(code=code)
                    if code == 200:
                        break
                else:
                    return 502, "下游失敗\n"
            return 200, f"{self.name} ok\n"
        finally:
            self.sem.release()

    def start(self):
        threading.Thread(target=self.http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def stop(self):
        self.stopping = True
        self.http.shutdown()
        self.http.server_close()

    __enter__ = start

    def __exit__(self, *a):
        self.stop()


service = Service


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--name", default="svc")
    p.add_argument("--host", default="127.0.0.1", help="容器裡才改成 0.0.0.0")
    for a, t, d in (("--port", int, 0), ("--workers", int, 4), ("--work-ms", float, 20), ("--queue", int, 64),
                    ("--down-timeout", float, 2.0), ("--down-retries", int, 0), ("--drain", float, 0.0),
                    ("--boot", float, 0.0)):
        p.add_argument(a, type=t, default=d)
    p.add_argument("--down", action="append", default=[])
    p.add_argument("--log", action="store_true")
    a = p.parse_args()
    s = Service(a.name, a.port, a.workers, a.work_ms, a.queue, a.down, a.down_timeout, a.down_retries,
                (lambda line: print(line, flush=True)) if a.log else None, a.host, a.boot).start()
    print(json.dumps({"service": a.name, "url": s.url, "pid": os.getpid()}), file=sys.stderr, flush=True)
    done = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    signal.signal(signal.SIGINT, lambda *_: done.set())
    done.wait()
    s.stopping = True                                  # 先讓 readyz 失敗，再等 drain 秒才真的停
    time.sleep(a.drain)
    s.stop()


if __name__ == "__main__":
    main()
