"""每個月的退訂風險，以及「待越久越忠誠」是怎麼來的。"""
from common import churn, np, txt

t, e, _, _ = churn()
rows = []
for m in (0, 1, 2, 3, 5, 8, 11):
    n, d = np.sum(t > m), np.sum((t > m) & (t <= m + 1) & (e == 1))
    rows.append([f"第 {m + 1} 個月", f"{n:,}", f"{d}", f"{100 * d / n:.1f}%"])
print("[每個月的退訂風險] 撐到月初的人裡，這個月退了幾成")
print(txt.table(rows, ["", "月初還在", "這個月退", "比例"]))
stay, try_, rows = 0.70, 0.30, []
print("[兩種人，各自的風險永遠不變] 七成是老客每月退 4%，三成是試試看的人每月退 30%")
for m in range(1, 13):
    if m in (1, 2, 3, 6, 12):
        rows.append([f"第 {m} 個月", f"{100 * try_ / (stay + try_):.0f}%", f"{100 * (0.04 * stay + 0.30 * try_) / (stay + try_):.1f}%"])
    stay, try_ = stay * 0.96, try_ * 0.70
print(txt.table(rows, ["", "還在的人裡，試試看的占", "整體退訂率"]))
