"""同一個二月，兩份都正確的報告。"""
from srelab import slo, traffic as T

total, bad = T.load("checkout")
down = sum(1 for n, b in zip(total, bad) if n >= 5 and b / n > 0.5)
print("[用時間算] 一分鐘內超過一半的訂單失敗，就算停機一分鐘")
print(f"  2 月停機 {down} 分鐘 ÷ {T.MINUTES:,} 分鐘 → 可用率 {1 - down / T.MINUTES:.2%}")
n, b = sum(total), sum(bad)
print("[用請求算] 成功的訂單 ÷ 送出的訂單")
print(f"  {n - b:,} ÷ {n:,} → 成功率 {slo.sli(n, b):.1%}")
print("[三條旅程的錯誤預算] 28 天")
print("  旅程      目標    實際     容許失敗   實際失敗   用掉")
for j, target in T.TARGET.items():
    n, b = map(sum, T.load(j))
    print(f"  {T.NAMES[j]:　<4}  {target:.1%}  {slo.sli(n, b):.2%}  {slo.budget(n, target):9,.0f}  {b:9,}  {slo.used(n, b, target):6.0%}")
i = T.minute("2027-02-19 12:01")
part = sum(bad[i:i + 47])
print(f"[誰花的] 訂單的 {sum(bad):,} 筆失敗裡，{part / sum(bad):.1%} 來自 2/19 那 47 分鐘")
