"""同一段時間，從四個地方量成功率。入口 → 訂單 → 座位，三個真的 HTTP 服務。

使用者（壓測器）等 0.3 秒就放棄。每種情況送 80 次。
"""
import time

from ch02.text import pad
from srelab import load, metrics, slo
from srelab.svc import get, service

SENT, RATE = 80, 40


def scrape(s):
    """抓一次 /metrics，回傳 (成功, 全部)。抓不到回 None：沒有資料和 0 是兩回事。"""
    code, body = get(s.url + "/metrics", timeout=1)
    if code != 200:
        return None
    rows = {dict(k)["code"]: v for (n, k), v in metrics.parse(body).items() if n == "http_requests_total"}
    return rows.get("200", 0), sum(rows.values())


def delta(a, b):
    """兩次抓取之間的 (成功, 全部)。"""
    return None if a is None or b is None else (b[0] - a[0], b[1] - a[1])


def show(d):
    if d is None:
        return "沒有資料"
    try:
        return f"{slo.sli(d[1], d[1] - d[0]):.0%}"
    except ValueError:                                    # 0 個事件：slo.sli 會報錯，不會回 100%
        return "沒有事件"


def naive(d):
    """很多儀表板的寫法：沒有錯誤就是 100%。"""
    good, total = d or (0, 0)
    return f"{1 - (total - good) / max(total, 1):.0%}"


def measure(title, edge, order):
    a = [scrape(s) for s in (order, edge)]
    r = load.run(edge.url, "open", rate=RATE, seconds=SENT / RATE, conns=32, timeout=0.3).summary()
    time.sleep(0.6)                                       # 使用者放棄之後，後面可能還在做；等它們做完再抓第二次
    b = [scrape(s) for s in (order, edge)]
    health = get(order.url + "/healthz", timeout=1)[0]
    d = [delta(x, y) for x, y in zip(a, b)]
    user = (r["ok"], r["sent"])
    cells = ("正常" if health == 200 else "連不上", show(d[0]), show(d[1]), show(user))
    print("  " + pad(title, 30) + "".join(pad(c, 12, True) for c in cells))
    return d[0]


def main():
    print(f"[同一段時間，四個量測點] 每種情況 {SENT} 次請求")
    print("  " + pad("情況", 30) + "".join(pad(h, 12, True) for h in ("健康檢查", "訂單服務", "入口", "使用者")))
    seat = service("seat", workers=8, work_ms=10).start()
    order = service("order", workers=32, work_ms=5, down=[seat.url], down_timeout=1).start()
    edge = service("edge", workers=64, work_ms=1, down=[order.url], down_timeout=2).start()
    measure("正常", edge, order)
    get(seat.url + "/fault?error=0.1", method="POST")
    measure("座位服務一成出錯", edge, order)
    get(seat.url + "/fault?error=0", method="POST")
    get(order.url + "/fault?extra_ms=400", method="POST")
    measure("訂單慢 400 毫秒", edge, order)
    get(order.url + "/fault?extra_ms=0", method="POST")
    order.stop()
    gone = measure("訂單服務整個停掉", edge, order)
    order = service("order", workers=32, work_ms=5, down=[seat.url], down_timeout=1).start()
    edge.stop()
    idle = measure("入口停掉，後面都正常", edge, order)
    print("[最後兩列的「訂單服務」那一格，換成常見的寫法 1 − 錯誤 ÷ max(全部, 1)]")
    print(f"  訂單服務整個停掉 → {naive(gone)}　　入口停掉 → {naive(idle)}")
    order.stop()
    seat.stop()


if __name__ == "__main__":
    main()
