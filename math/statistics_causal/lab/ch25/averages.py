"""三種把「還沒退的人」處理掉的算法，和真正的答案。"""
from common import at, churn, median, np, txt

t, e, _, truth = churn()
life = truth.hidden.life.to_numpy()
print(f"[資料] {len(t):,} 份訂閱，已退訂 {100 * e.mean():.0f}%，還在訂 {100 - 100 * e.mean():.0f}%")
print(txt.table([[f"#{i}", f"{t[i]:.1f}", "退了" if e[i] else "還在", f"{life[i]:.1f}"] for i in range(5)], ["訂閱", "看到幾個月", "狀態", "真正會訂多久（封著）"]))
rows = [["只算已退訂的人", f"{t[e == 1].mean():.1f}", f"{np.median(t[e == 1]):.1f}"], ["把今天當成退訂日", f"{t.mean():.1f}", f"{np.median(t):.1f}"],
        ["存活曲線", "—", f"{median(t, e):.1f}"], ["真正的答案", f"{life.mean():.1f}", f"{np.median(life):.1f}"]]
print("[訂了幾個月]")
print(txt.table(rows, ["算法", "平均", "中位數"]))
print(f"[滿 12 個月還在] 還在訂的 ÷ 全部 {100 * (1 - e.mean()):.0f}%、看到滿 12 個月的 ÷ 全部 {100 * np.mean(t >= 12):.0f}%、存活曲線 {100 * at([12], t, e)[0][0]:.0f}%、真值 {100 * truth['survival'][12]:.0f}%")
