"""counter、gauge 與重啟：全部對真的小服務抓 /metrics，自己算。"""
import math
import threading
import time

from ch02.text import pad
from srelab import load, metrics
from srelab.svc import get, service


def scrape(s):
    """抓一次，回傳 (時刻, {(名稱, 標籤): 值})。抓不到就報錯，不當成 0。"""
    code, body = get(s.url + "/metrics", timeout=1)
    if code != 200:
        raise RuntimeError(f"抓不到指標（{code}）")
    return time.perf_counter(), metrics.parse(body)


def total(sample, name="http_requests_total"):
    """把同名、不同標籤的序列加起來。一條都沒有時回 nan：可能是還沒有人來，也可能是名字打錯。"""
    rows = [v for (n, _), v in sample[1].items() if n == name]
    return sum(rows) if rows else math.nan


def increase(values):
    """一串 counter 讀數的增加量。變小就當成重啟過：從 0 重新數。和 Prometheus 的規則相同。"""
    return sum(b - a if b >= a else b for a, b in zip(values, values[1:]))


def send(s, n):
    load.run(s.url, "open", rate=200, seconds=n / 200, conns=8)


def rate_demo():
    print("[counter] 抓兩次，相減，除以經過的秒數")
    with service("order", workers=8, work_ms=5) as s:
        send(s, 40)
        a = scrape(s)
        load.run(s.url, "open", rate=50, seconds=2, conns=8)
        b = scrape(s)
    d, sec = total(b) - total(a), b[0] - a[0]
    print(f"  第一次 {total(a):.0f}，第二次 {total(b):.0f}，相差 {d:.0f}，每秒約 {round(d / sec, -1):.0f} 筆")


def gauge_demo():
    print("[gauge] 兩次抓取中間，隊伍塞了一秒")
    with service("seat", workers=4, work_ms=20) as s:
        a, peak, on = scrape(s), 0, True

        def watch():
            nonlocal peak
            while on:
                peak = max(peak, s.waiting)
                time.sleep(0.001)

        t = threading.Thread(target=watch)
        t.start()
        load.run(s.url, "closed", seconds=1, conns=32)
        on = False
        t.join()
        b = scrape(s)
    slow = {dict(k)["le"]: v for (n, k), v in b[1].items() if n.endswith("_bucket")}
    print(f"  queue_waiting：第一次 {total(a, 'queue_waiting'):.0f}，第二次 {total(b, 'queue_waiting'):.0f}"
          f"；中間最高其實是 {peak}")
    print(f"  同一次抓取的 histogram：超過 0.1 秒的約占 {round(1 - slow['0.1'] / slow['+Inf'], 1):.0%}")


def restart_demo():
    print("[重啟] counter 會歸零")
    print("  " + pad("情況", 34) + "".join(pad(h, 12, True) for h in ("讀數", "直接相減", "認得歸零", "真正筆數")))
    for title, before, lost, after in (("重啟後 30 筆", 120, 0, 30), ("重啟前還有 25 筆沒被抓到", 120, 25, 30),
                                       ("重啟後很快超過原來的數字", 20, 0, 50)):
        with service("order", workers=8, work_ms=2) as s:
            send(s, before)
            x = total(scrape(s))
            if lost:
                send(s, lost)
        with service("order", workers=8, work_ms=2) as s:        # 同一個服務，新的程序：指標從 0 開始
            send(s, after)
            y = total(scrape(s))
        cells = (f"{x:.0f}→{y:.0f}", f"{y - x:+.0f}", f"{increase([x, y]):+.0f}", f"{lost + after}")
        print("  " + pad(title, 34) + "".join(pad(c, 12, True) for c in cells))


def missing_demo():
    with service("order") as s:
        code, body = get(s.url + "/metrics")
    n = sum(line.startswith("http_requests_total") for line in body.splitlines())
    print(f"[剛啟動，還沒有人來] http_requests_total 有 {n} 條序列：不是 0，是不存在")


if __name__ == "__main__":
    rate_demo()
    gauge_demo()
    restart_demo()
    missing_demo()
