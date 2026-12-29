"""命中率由流量決定：同一組 TTL，四種流量。再看查詢頁把 TTL 拉長會換到什麼、賠掉什麼。"""
import sys

sys.path.insert(0, ".")
from ch11 import traffic
from sdlab import case, cachesim
from sdlab.stats import mean, table

TTL = (5, 60, 300, 1_800, 86_400)
name = lambda s: f"{s} 秒" if s < 120 else f"{s // 60} 分" if s < 7200 else f"{s // 3600} 小時"


def main():
    page = traffic.pages(); shop = traffic.shops(case.per_second(5)[0], 6 * 3_600); poll = traffic.polling()
    rows = []
    for title, tr in (("收件人看包裹", page), ("頁首的店家名稱與設定", shop), ("店家程式每小時輪詢", poll)):
        rows.append((title, f"{len(tr):,}", f"{len({k for _, k in tr}):,}", *(f"{cachesim.simulate(tr, None, ttl=s).hit_ratio:.0%}" for s in TTL)))
    print("[命中率] 容量不限，只看存活時間（TTL）")
    table(rows, ["流量", "請求", "不同的東西", *(name(s) for s in TTL)], right=range(1, 8))
    print(f"查詢頁永不過期也只有 {cachesim.simulate(page, None).hit_ratio:.0%}：每件的第一次一定不命中")
    print("五個種子的 60 秒命中率：" + "、".join(f"{cachesim.simulate(traffic.pages(6_000, s), None, ttl=60).hit_ratio:.1%}" for s in range(1, 6)))
    up = traffic.updates(page); rows = []
    for s in (60, 300, 600, 1_800, 7_200):
        st = cachesim.simulate(page, None, ttl=s, updates=up); rows.append((name(s), f"{st.hit_ratio:.0%}", f"{st.stale / st.total:.2%}", f"{st.stale / st.total * case.PARCELS_PER_MONTH / 30 * 5:,.0f}", name(s)))
    print("[查詢頁拉長 TTL]"); table(rows, ["TTL", "命中率", "看到舊狀態的請求", "換成每天幾次", "最舊可以多舊"], right=range(1, 5))

    day = case.ELEPHANT["parcels_per_month"] / 30; calls = day * 1.5 * 24
    print(f"[大象如果每小時輪詢] 每天 {day:,.0f} 件 × 平均在途 1.5 天 × 24 次 ＝ 一天 {calls:,.0f} 次，每秒 {calls / 86_400:.0f} 次；原本估的是一天 {day * case.API_CALLS_PER_PARCEL:,.0f} 次")


if __name__ == "__main__": main()
