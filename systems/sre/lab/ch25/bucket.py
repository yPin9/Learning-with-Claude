"""權杖桶：桶子多大、放在哪裡、替誰擋。前兩段是算的，第三段用 INC-25 的模型。"""
from ch02.text import pad
from srelab import onsale
from srelab.resilience import TokenBucket


def batch(burst, rate=10, size=50, every=10, seconds=300):
    """報表工具每 every 秒一次送 size 筆，平均每秒 5 筆，低於限額 10 筆。"""
    b, ok, worst = TokenBucket(rate, burst), 0, 0
    for t in range(0, seconds, every):
        passed = sum(b.allow(t + i * 0.001) for i in range(size))      # 50 筆在 0.05 秒內送完
        ok, worst = ok + passed, max(worst, passed)
    return ok / (size * seconds / every), worst


def spread(hosts, sticky, rate=30, send=25, seconds=60):
    """限額每秒 30 筆，平分給 hosts 台各自計算；sticky 表示這位客戶的連線都落在同一台。"""
    bs, n, ok = [TokenBucket(rate / hosts, rate / hosts) for _ in range(hosts)], send * seconds, 0
    for i in range(n):
        ok += bs[0 if sticky else i % hosts].allow(i / send)
    return ok / n


if __name__ == "__main__":
    print("[桶子多大] 平均每秒 5 筆，限額每秒 10 筆；每 10 秒一次送出 50 筆")
    print("  桶子  放行比例  下游一瞬間最多收到")
    for burst in (1, 10, 25, 50, 200):
        share, worst = batch(burst)
        print(f"  {burst:4}  {share:8.0%}  {worst:10} 筆")
    print("[限額分給 6 台各自算] 限額每秒 30 筆，客戶送每秒 25 筆")
    print(f"  平均落在 6 台：放行 {spread(6, False):.0%}")
    print(f"  全部黏在 1 台：放行 {spread(6, True):.0%}")
    print("[INC-25 的模型] 入口限流，其他設定照舊；座位服務每秒做得完 100 筆")
    print("  入口上限      第 4 分鐘：每秒進來  被擋掉  打到座位  放進來的成功率")
    for name, limit in (("沒有", None), ("每秒 80 筆", 80), ("每秒 40 筆", 40), ("每秒 10 筆", 10)):
        out = onsale.run(onsale.Setup(minutes=5, limit=limit))
        _, offered, hits, _ = onsale.table(out)[4]
        r = out["rec"].between(240, 300)
        let_in = min(offered, limit or offered)
        print(f"  {pad(name, 12)}{offered:16.0f}{offered - let_in:10.0f}{hits:10.0f}{r['good'] / 60 / let_in:14.0%}")
