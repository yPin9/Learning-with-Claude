"""六千份訂閱的曲線、分群的曲線，以及設限和人有關時的偏誤。"""
from common import at, churn, median, np, txt

M = [1, 3, 6, 12]
t, e, inv, truth = churn()
s, se = at(M, t, e)
print("[存活曲線] ●＝自己來的，○＝首月 1 元進來的")
grid = np.linspace(0, 17, 68)
print(txt.line({"●": at(grid, t[inv == 0], e[inv == 0])[0], "○": at(grid, t[inv == 1], e[inv == 1])[0]}, rows=9, cols=68, fmt="{:>5.2f}"))
print("       0 個月" + " " * 50 + "17 個月")
rows = [["全部", f"{len(t):,}", *(f"{v:.3f}" for v in s), f"{median(t, e):.1f}"]]
for k, name in ((0, "自己來的"), (1, "首月 1 元")):
    rows.append([name, f"{np.sum(inv == k):,}", *(f"{v:.3f}" for v in at(M, t[inv == k], e[inv == k])[0]), f"{median(t[inv == k], e[inv == k]):.1f}"])
w = [np.mean(inv == k) for k in (0, 1)]
mix = sum(w[k] * at(M, t[inv == k], e[inv == k])[0] for k in (0, 1))
rows += [["分群後照人數合併", "", *(f"{v:.3f}" for v in mix), ""], ["真值（全部）", "", *(f"{truth['survival'][m]:.3f}" for m in M), f"{truth['median']:.1f}"]]
print(txt.table(rows, ["", "人數", *(f"{m} 個月" for m in M), "中位數"]))

out, true = [], []
for k in range(300):
    t, e, inv, q = churn(seed=500 + k)
    s, se = at(M, t, e)
    mix = sum(np.mean(inv == g) * at(M, t[inv == g], e[inv == g])[0] for g in (0, 1))
    out.append([s, mix, se])
    true.append([q["survival"][m] for m in M])
out, mu = np.array(out), np.mean(true, 0)
print("[重做 300 次] 平均偏多少（95% 區間命中）")
print(txt.table([[n, *(f"{out[:, j, i].mean() - mu[i]:+.3f}（{100 * np.mean(np.abs(out[:, j, i] - mu[i]) < 1.96 * out[:, 2, i]):.0f}%）" for i in range(4))] for j, n in enumerate(("全部畫一條", "分群後照人數合併"))],
                ["", *(f"{m} 個月" for m in M)]))
