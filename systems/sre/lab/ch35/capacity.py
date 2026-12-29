"""雙活：平常兩邊都在用，壞掉一邊時另一邊要全部接下。用開演的座位服務算台數，再看流量長大之後會怎樣。"""
from math import ceil

from ch02.text import pad

PEAK, PER = 66, 12.5                                # 開賣尖峰每秒幾筆、一台座位服務每秒幾筆（Ch 27 的假設）
UP = 0.999                                          # 假設：一個站點的可用率
QUERIES, RTT = 15, 0.035                            # 假設：一筆訂單問資料庫幾次、兩個區域之間來回幾秒


if __name__ == "__main__":
    print(f"[每個站點最多能用到幾成] 尖峰每秒 {PEAK} 筆，座位服務一台 {PER} 筆，用到滿")
    for n in (1, 2, 3, 4):
        each = ceil(PEAK / PER / max(n - 1, 1))
        print("  " + pad(f"{n} 個站點", 12) + pad(f"每邊 {each} 台，共 {each * n} 台", 24) + ("壞了就沒有" if n == 1 else f"平常最多用到 {(n - 1) / n:.0%}"))
    print("[流量慢慢長大] 兩個站點，現在各用 40%，每月多 2%，沒有加機器")
    use, month = 0.40, 0
    while use <= 0.5:
        use, month = use * 1.02, month + 1
    print(f"  第 {month} 個月起，一邊接不下全部（各用 {use:.0%}）")
    print("[這時候的可用率] 一個站點 " + f"{UP:.1%}")
    both = 1 - (1 - UP) ** 2
    for name, a in (("只有一個站點", UP), ("兩個，任一個都接得下", both), ("兩個，但兩個都要活著才夠", UP ** 2)):
        print("  " + pad(name, 28) + pad(f"{a:.4%}", 12) + f"一年約 {(1 - a) * 365 * 24 * 60:,.1f} 分鐘")
    print(f"[資料庫在另一個區域] 一筆訂單問 {QUERIES} 次，每次來回 {RTT * 1000:.0f} 毫秒 → 多等 {QUERIES * RTT:.2f} 秒")
