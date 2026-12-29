"""殘差說得出什麼、說不出什麼；R² 量的是什麼；直線伸出去會怎樣。"""
from common import SEEN, est, np, r2, txt, with_const, world

df, truth = world.card_observational()
y, pre = df.orders.to_numpy(float), df.orders_pre.to_numpy()
f = est.ols(y, with_const(df.card, df[SEEN]))
print("[殘差平均，按前期單數分組] 直線如果夠用，每一組都該接近 0")
for lo, hi in ((0, 0), (1, 1), (2, 2), (3, 5), (6, 9), (10, 14), (15, 99)):
    m = (pre >= lo) & (pre <= hi)
    v, se = f.resid[m].mean(), f.resid[m].std() / np.sqrt(m.sum())
    print(f"  {txt.pad(f'{lo}' if lo == hi else f'{lo}+' if hi == 99 else f'{lo}–{hi}', 6)}{m.sum():>7,} 人{v:>+7.2f} ± {2 * se:.2f}  {'▒' * int(round(abs(v) * 10))}")
bend = est.ols(y, np.column_stack([df.card, est.dummies(np.minimum(pre, 15), drop=False), df[SEEN[1:]]]))
print(f"  前期單數改成每個值一欄之後，有卡的係數 {f.b[1]:.2f} → {bend.b[0]:.2f}")
print("[殘差和誰有關] 相關係數")
print("  " + "、".join(f"{k} {abs(np.corrcoef(f.resid, v)[0, 1]):.3f}" for k, v in [("有卡", df.card), ("前期單數", pre), ("年資", df.tenure), ("距離", df.dist), ("依賴程度（資料裡沒有）", truth.hidden.need)]))

obs, t2 = world.card_observational(confounding="observed")
ab, t3 = world.checkout_ab()
rows = []
for name, q, cols, x, true in (("一頁結帳：只有分組", ab, [], "arm", t3["orders_per_user"]), ("免運卡：只有卡", df, [], "card", truth["ATT"]),
                               ("免運卡：加四欄背景", df, SEEN, "card", truth["ATT"]), ("另一份：加四欄背景", obs, SEEN, "card", t2["ATT"]),
                               ("另一份：再加開 App 次數", obs, SEEN + ["app_opens"], "card", t2["ATT"])):
    g = est.ols(q.orders, with_const(q[x], *([q[cols]] if cols else [])))
    rows.append([name, f"{100 * r2(q.orders, g.resid):.2f}%", f"{g.b[1]:+.3f}", f"{true:+.3f}"])
print("[R² 和對不對]")
print(txt.table(rows, ["模型", "R²", "係數", "真值"]))

m = pre <= 4
g = est.ols(y[m], with_const(pre[m]))
print(f"[外插] 只用前期 0–4 單的 {m.mean():.0%} 的人畫線：{g.b[0]:.2f} ＋ {g.b[1]:.2f} × 前期單數")
for k in (4, 6, 8, 10, 15):
    v = np.array([1, k])
    p, se = v @ g.b, np.sqrt(v @ g.V @ v)
    print(f"  前期 {k:>2} 單：線說 {p:5.2f} ± {2 * se:.2f}，實際 {y[pre == k].mean():5.2f}（{(pre == k).sum():,} 人）")
