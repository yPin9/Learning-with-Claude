"""同一份乾淨的資料，一次多控制一個變數。"""
from common import SEEN, effect, est, np, txt, with_const, world

df, truth = world.card_observational(confounding="observed")
y = df.orders.to_numpy(float)
rows = []
for name, cols in [("四欄背景", []), ("＋開 App 次數", ["app_opens"]), ("＋有沒有客服單", ["ticket"]), ("＋兩個都放", ["app_opens", "ticket"])]:
    f = effect(df, cols)
    e = f.at(1)
    t = "—" if not cols else f"{f.b[-1] / f.se[-1]:.0f}"
    rows.append([name, f"{e.est:+.2f}", f"{e.lo:+.2f}～{e.hi:+.2f}", f"{e.se:.3f}", f"{100 * (1 - np.var(f.resid) / np.var(y)):.0f}%", t])
print(txt.table(rows, ["控制了什麼", "有卡的係數", "95% 區間", "標準誤", "R²", "新變數的 z 值"]))
print(f"  工廠真值：ATE {truth["ATE"]:.2f}、ATT {truth["ATT"]:.2f}")
print("[同樣開了 12 次 App 的人]")
m = df[df.app_opens == 12]
print(txt.table([[k, f"{len(d):,}", f"{d.orders.mean():.2f}", f"{d.orders_pre.mean():.2f}"] for k, d in [("沒有卡", m[m.card == 0]), ("有卡", m[m.card == 1])]],
                ["", "人數", "這期單數", "前期單數"]))
