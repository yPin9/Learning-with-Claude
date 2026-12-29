"""不朽時間：揪團點餐的時間由亂數決定，對退訂完全沒有影響。"""
from common import NEVER, at, churn, cox_two, est, np, show, sim, txt

t, e, _, _ = churn()
start = sim.rng(25).exponential(6, len(t))                # 本來會在第幾個月第一次揪團
used = start < t                                          # 還沒退（或還沒被截止）之前真的用到
print(f"[簡報] {100 * used.mean():.0f}% 的訂戶用過揪團點餐")
print(txt.table([[n, *(f"{100 * v:.0f}%" for v in at([3, 6, 12], t[used == k], e[used == k])[0])] for k, n in ((1, "用過"), (0, "沒用過"))], ["", "3 個月還在", "6 個月", "12 個月"]))
print(f"  風險比 {show(*cox_two(t, e, np.where(used, -1.0, NEVER)))}")
before, after, never = np.where(used, start, 0).sum(), np.where(used, t - start, 0).sum(), t[~used].sum()
d1, d0 = e[used].sum(), e[~used].sum()
print("[人月表] 每一格是幾個人月；風險＝退訂 ÷ 人月")
print(txt.table([["用過的人，用之前", f"{before:,.0f}", "0"], ["用過的人，用之後", f"{after:,.0f}", f"{d1:,}"], ["沒用過的人", f"{never:,.0f}", f"{d0:,}"]], ["", "人月", "退訂"]))
print(f"  簡報：{d1:,}÷({before:,.0f}＋{after:,.0f}) ＝ {100 * d1 / (before + after):.1f}% 對 {d0:,}÷{never:,.0f} ＝ {100 * d0 / never:.1f}%，比值 {d1 / (before + after) / (d0 / never):.2f}")
print(f"  改正：{d1:,}÷{after:,.0f} ＝ {100 * d1 / after:.1f}% 對 {d0:,}÷({never:,.0f}＋{before:,.0f}) ＝ {100 * d0 / (never + before):.1f}%，比值 {d1 / after / (d0 / (never + before)):.2f}")
names = ["用過對沒用過", "人月放對邊", "地標：第 3 個月", "分組隨時間改變的 Cox"]
out = []
for k in range(200):
    t, e, _, _ = churn(seed=700 + k)
    start = sim.rng(9_000 + k).exponential(6, len(t))
    used, on = start < t, t > 3
    a = np.where(used, t - start, 0).sum()
    out.append([cox_two(t, e, np.where(used, -1.0, NEVER)), (np.log(e[used].sum() / a / (e[~used].sum() / (t.sum() - a))), np.nan),
                cox_two(t[on], e[on], np.where(start[on] <= 3, -1.0, NEVER)), cox_two(t, e, start)])
out = np.array(out)
print("[重做 200 次] 真正的風險比是 1")
print(txt.table([[n, f"{np.exp(out[:, j, 0].mean()):.2f}", "—" if j == 1 else f"{100 * np.mean(np.abs(out[:, j, 0]) < 1.96 * out[:, j, 1]):.0f}%"] for j, n in enumerate(names)], ["做法", "風險比的平均", "95% 區間含 1"]))
