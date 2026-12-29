"""進階：每個人的風險比永遠是 2，藏著的體質差異會讓整體的風險比慢慢縮小。"""
from common import est, np, sim, txt

N, g, rows = 200_000, sim.rng(12), []
for sd in (0.0, 0.5, 1.0, 2.0):
    z, x = np.exp(sd * g.normal(size=N)), g.integers(0, 2, N)
    life = g.exponential(size=N) / (0.08 * z * 2.0 ** x)
    row = [f"{sd}", f"{np.exp(2 * 1.2816 * sd):.0f} 倍"]
    for lo, hi in ((0, 1), (3, 6), (12, 18)):
        k = life > lo
        rate = [np.sum((life <= hi) & k & (x == j)) / (np.minimum(life, hi) - lo)[k & (x == j)].sum() for j in (0, 1)]
        row.append(f"{rate[1] / rate[0]:.2f}")
    rows.append(row)
print("[隨機分組，每個人的風險都剛好變兩倍] 各時段還在場的人之間的風險比")
print(txt.table(rows, ["體質差異（對數標準差）", "最容易退的一成 ÷ 最不容易的一成", "0～1 個月", "3～6 個月", "12～18 個月"]))
