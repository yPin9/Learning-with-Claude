"""九的對照表：同一個目標，用時間算、用請求算、放在開賣那一刻算，寬鬆程度差很多。"""
from statistics import median

from ch02.text import pad
from srelab.data import rows

TARGETS = {"99%": 0.99, "99.5%": 0.995, "99.9%": 0.999, "99.95%": 0.9995, "99.99%": 0.9999, "99.999%": 0.99999}
MONTH, YEAR = 28 * 24 * 3600, 365 * 24 * 3600


def span(sec):
    if sec < 60:
        return f"{sec:.1f} 秒" if sec < 10 else f"{sec:.0f} 秒"
    if sec < 3600:
        return f"{sec / 60:.1f} 分"
    if sec < 86400:
        return f"{sec / 3600:.1f} 小時"
    return f"{sec / 86400:.1f} 天"


def seen_by_user(service, network):
    """使用者要同時通過兩關才算成功（假設兩邊的故障互不相關）。"""
    return service * network


if __name__ == "__main__":
    orders = median(int(r["total"]) for r in rows("months") if r["journey"] == "checkout")
    first = int(rows("inc25/metrics")[0]["offered"])                    # 開賣第一分鐘送進來的訂單
    print(f"[九的對照表] 訂單旅程一個月約 {orders:,.0f} 次送出；開賣第一分鐘 {first:,} 次")
    head = ("目標", "28 天可停", "一年可停", "28 天可失敗幾次", "開賣時全停可撐")
    print("  " + pad(head[0], 9) + "".join(pad(h, 16, True) for h in head[1:]))
    for name, t in TARGETS.items():
        allow = orders * (1 - t)
        print("  " + pad(name, 9) + "".join(
            pad(c, 16, True) for c in (span(MONTH * (1 - t)), span(YEAR * (1 - t)), f"{allow:,.0f}", span(allow / first * 60))))
    print("[使用者感覺得到嗎] 服務的可用率 × 使用者自己的網路 99.5%")
    prev = None
    for name, t in TARGETS.items():
        s = seen_by_user(t, 0.995)
        gain = "" if prev is None else f"　比上一列少 {(s - prev) * 10000:4.1f} 次失敗／每萬次"
        print(f"  {pad(name, 9)}→ {s:.3%}{gain}")
        prev = s
