"""第一次把服務弄壞：訂單 → 座位兩層小服務，看使用者、健康檢查與指標各自怎麼說。"""
from srelab import load, metrics
from srelab.svc import get, service


def report(title, order, seat):
    r = load.run(order.url, "open", rate=40, seconds=2, conns=16).summary()
    health = [get(s.url + "/healthz")[0] for s in (order, seat)]
    print(f"[{title}]")
    wait = f"中位數約 {round(r['p50_ms'], -1):.0f} 毫秒" if r["ok"] else "沒有成功的請求，量不到等待時間"
    print(f"  使用者：40 次／秒，成功 {r['ok']}/{r['sent']}，{wait}")
    print(f"  健康檢查：訂單 {health[0]}、座位 {health[1]}")


with service("seat", workers=4, work_ms=20) as seat, \
        service("order", workers=8, work_ms=5, down=[seat.url], down_timeout=0.2) as order:
    report("正常", order, seat)
    get(seat.url + "/fault?extra_ms=60", method="POST")
    report("座位服務每筆慢 60 毫秒", order, seat)
    get(seat.url + "/fault?extra_ms=500", method="POST")
    report("座位服務每筆慢 500 毫秒", order, seat)
    m = metrics.parse(get(order.url + "/metrics")[1])
    codes = {dict(k)["code"]: int(v) for (n, k), v in m.items() if n == "http_requests_total"}
    print("[訂單服務自己的指標]")
    print(f"  http_requests_total：{'有' if codes.get('200') else '沒有'} 200、{'有' if codes.get('502') else '沒有'} 502；"
          f"共 {order.reg.series()} 條時間序列")
