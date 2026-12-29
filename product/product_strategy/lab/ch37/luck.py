"""四位一樣好的業務，獎金會差多少？把 2026 年的 36 份合約隨機分給四個人，每人 9 份，重複很多次。"""
from incentives import deals, np, pct, table

d, old = deals(); y = d[d.start_month >= "2026-01"]; r = np.random.default_rng(37); N, REP = 20_000, 4
if len(y) % REP: raise SystemExit(f"{len(y)} 份分不成 {REP} 等份")
print(f"[能力完全一樣的 {REP} 個人] 2026 年 {len(y)} 份合約隨機分，每人 {len(y) // REP} 份"); rows = []
last = old[old.start_month >= "2025-01"]; k = len(last) // REP * REP      # 2025 年簽的，才看得到第 12 個月
for name, v in (("簽約額（2026 年 36 份）", y.sign.to_numpy()), (f"簽約額（2025 年，隨機 {k} 份）", last.sign.to_numpy()), (f"留下來的（同上）", last.kept.to_numpy()), ("份數，每份一樣多", np.ones(len(y)))):
    n = len(v) // REP * REP; x = np.array([r.permutation(v)[:n].reshape(REP, -1).sum(1) for _ in range(N)]); top, low = x.max(1), x.min(1)
    rows.append([name, f"{np.median(top / low):.1f} 倍", pct((top / low >= 2).mean(), 0)])
table(rows, ["獎金照什麼發", "最高的是最低的幾倍（中位數）", "差兩倍以上的機會"])
big = y.sign.nlargest(3); print(f"最大的 3 份占全部簽約額 {pct(big.sum() / y.sign.sum(), 0)}")
