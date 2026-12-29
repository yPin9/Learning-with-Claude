"""假的 AI 供應商，會用七種方式出問題；比較兩種閘道，使用者最後看到什麼。

用法：uv run python -m ch44.degrade
全部在本機，沒有呼叫任何真實模型。時間縮成十分之一：這裡等 0.15 秒，正式環境是 1.5 秒。
"""
import http.client
import random
import threading
import time
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from ch02.text import pad

ANSWER = "這張票可以轉給朋友但是要在演出三天前完成每張限一次"
MODES = {"ok": "正常", "slow": "第一個字很慢", "stall": "說到一半停住", "trickle": "一個字一個字擠", "cut": "說到一半斷線", "limit": "限流 429", "down": "連不上"}
FIRST, GAP, TOTAL = 0.15, 0.15, 0.6                    # 第一個字、兩段之間、整段（秒，已縮成十分之一）
END = "[完]"                                           # 供應商說完了會送的結束標記


class Vendor:
    """逐段送出回答。模式由外面指定，也會數自己被叫了幾次。"""
    def __init__(self):
        self.mode, self.calls = "ok", 0
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.calls += 1
                m = outer.mode
                if m == "limit":
                    self.send_response(429)
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                parts = [ANSWER[i:i + 3] for i in range(0, len(ANSWER), 3)]
                try:
                    if m == "slow":
                        time.sleep(0.4)
                    for i, p in enumerate(parts):
                        if i == 3 and m == "cut":
                            return                     # 沒有錯誤碼，連線就這樣結束
                        if i == 3 and m == "stall":
                            time.sleep(0.8)
                        if m == "trickle":
                            time.sleep(0.1)
                        self.wfile.write((p + "\n").encode())
                        self.wfile.flush()
                    self.wfile.write((END + "\n").encode())
                except OSError:
                    pass                               # 呼叫的人先走了

        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def connect(self, timeout):
        port = 1 if self.mode == "down" else self.srv.server_port     # 1 號埠沒有人在聽
        return http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)


def naive(v):
    """常見的第一版：等到底，收到什麼就給什麼，出錯顯示「系統忙碌」，頁面都回 200。回傳 (看到什麼, 完整嗎, 花了多久)。"""
    t, c = time.monotonic(), v.connect(5)
    try:
        c.request("GET", "/")
        r = c.getresponse()
        text = r.read().decode().replace("\n", "") if r.status == 200 else ""
        return (text.replace(END, "") or "系統忙碌"), END in text, time.monotonic() - t
    except OSError:
        return "系統忙碌", False, time.monotonic() - t
    finally:
        c.close()


def ask(v):
    """三個時限加結束標記。成功回傳完整的字，否則拋出 TimeoutError／OSError／ValueError。"""
    t0, c, got = time.monotonic(), v.connect(FIRST), []
    try:
        c.request("GET", "/")
        r = c.getresponse()
        if r.status != 200:
            raise ValueError(str(r.status))
        while True:
            left = TOTAL - (time.monotonic() - t0)
            if left <= 0:
                raise TimeoutError("整段太久")
            r.fp.raw._sock.settimeout(min(left, GAP if got else FIRST))
            line = r.readline().decode().strip()
            if not line:
                raise ValueError("沒有結束標記")
            if line == END:
                return "".join(got)
            got.append(line)
    finally:
        c.close()


RULES = {"退票": "【固定內容】這一場的退票公告與截止日（讀自活動資料）", "轉讓": "【固定內容】這一場的轉讓規則（讀自活動資料）"}


def ladder(topic, primary, backup, staff=True):
    """一階一階往下。碰到錢的題目第一階就用固定內容，不問模型。回傳 (第幾階, 使用者看到什麼)。"""
    if topic == "退票":
        return "固定內容", RULES["退票"]
    for step, v in (("主要", primary), ("備用", backup)):
        try:
            return step, ask(v)
        except (OSError, ValueError, http.client.HTTPException):
            continue                                   # 不在原地重試，直接往下一階
    if topic in RULES:
        return "固定內容", RULES[topic]
    if staff:
        return "轉人工", "留下問題，客服上班後回覆（附預計時間）"
    return "隱藏", "不顯示泡泡，留客服信箱"


if __name__ == "__main__":
    a, b = Vendor(), Vendor()
    print("[第一版閘道] 對外一律回 200")
    for m, name in MODES.items():
        a.mode = m
        text, whole, sec = naive(a)
        wait = "超過 6 秒" if sec > TOTAL else "6 秒內"
        print(f"  {pad(name, 14)} 200  {pad(wait, 9)}  {text if len(text) < 12 else text[:9] + '……三天前……'}")
    print("\n[有時限、有階梯] 問「可以轉給朋友嗎」，備用正常")
    for m, name in MODES.items():
        a.mode, b.mode, a.calls, b.calls = m, "ok", 0, 0
        step, text = ladder("其他", a, b)
        print(f"  {pad(name, 14)} {pad(step, 8)}  主要 {a.calls} 次、備用 {b.calls} 次")
    print("\n[兩家都連不上] 看問什麼、客服在不在")
    a.mode = b.mode = "down"
    for topic, staff in (("退票", True), ("轉讓", True), ("其他", True), ("其他", False)):
        step, text = ladder(topic, a, b, staff)
        print(f"  問{topic}、{pad('客服' + ('在' if staff else '不在'), 8)}  {pad(step, 8)}  {text}")
    print("\n[一天的樣子] 100 題，主要供應商兩成的時間不正常，備用一成的時間連不上")
    rng, seen, n = random.Random(7), Counter(), 100
    for _ in range(n):
        a.mode = rng.choices(list(MODES), [80, 4, 3, 3, 4, 4, 2])[0]
        b.mode = rng.choices(["ok", "down"], [90, 10])[0]
        text, whole, sec = naive(a)
        step, _ = ladder("其他", a, b)
        for name, hit in (("第一版：回 200", True), ("第一版：有內容", text != "系統忙碌"), ("第一版：完整", whole),
                          ("第一版：完整，而且 6 秒內", whole and sec <= TOTAL),
                          ("階梯：完整，而且 6 秒內", step in ("主要", "備用")), ("階梯：完整，或明確轉人工", True)):
            seen[name] += hit
    for name, k in seen.items():
        print(f"  {pad(name, 26)} {k:3}")
    print("\n[限流時怎麼重試] 100 個人同時在問，供應商一直回 429")
    for name, tries, skip in (("原地重試，最多 4 次", 4, 0), ("不重試，直接下一階", 1, 0), ("連錯 5 次就先跳過", 1, 5)):
        a.mode, a.calls, fails = "limit", 0, 0
        for _ in range(100):
            if skip and fails >= skip:
                continue
            for _ in range(tries):
                try:
                    ask(a)
                except ValueError:
                    fails += 1
        print(f"  {pad(name, 20)} 打了供應商 {a.calls} 次")
    a.close()
    b.close()
