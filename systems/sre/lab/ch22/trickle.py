"""「逾時 0.3 秒」為什麼等了 2 秒：很多函式庫的逾時管的是「多久沒有新資料」，不是「總共多久」。"""
import http.client
import socket
import threading
import time


def dripping():
    """每 0.2 秒吐一個位元組，總共 10 個。"""
    s = socket.create_server(("127.0.0.1", 0))

    def serve():
        for _ in range(2):
            c, _ = s.accept()
            c.recv(4096)
            try:
                c.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 10\r\n\r\n")
                for _ in range(10):
                    time.sleep(0.2)
                    c.sendall(b".")
            except OSError:
                pass
            c.close()
    threading.Thread(target=serve, daemon=True).start()
    return s


def near(t0):
    """取到最近的 0.5 秒：實測每次差一點。"""
    return f"{round((time.perf_counter() - t0) * 2) / 2:g}"


def fetch(port, idle, total=None):
    t0 = time.perf_counter()
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=idle)
    try:
        c.request("GET", "/")
        r, got = c.getresponse(), b""
        while chunk := r.read1(64):
            got += chunk
            if total and time.perf_counter() - t0 > total:
                return f"約 {near(t0)} 秒後放棄，沒有收完"
        return f"約 {near(t0)} 秒後完成，收到 {len(got)} 個位元組，沒有觸發逾時"
    finally:
        c.close()


with dripping() as s:
    port = s.getsockname()[1]
    print("[慢慢滴的下游] 每 0.2 秒回一個位元組，共 10 個")
    print(f"  timeout=0.3                ：{fetch(port, 0.3)}")
    print(f"  timeout=0.3，另外計時 0.5 秒：{fetch(port, 0.3, total=0.5)}")
