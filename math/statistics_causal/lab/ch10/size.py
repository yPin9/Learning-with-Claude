"""四個旋鈕：同一批人，三個指標各看得到多小的差距；要看到 δ 需要幾人。"""
import numpy as np

from common import est, txt, world

df, _ = world.checkout_ab()
r = df.orders.sum() / df.sessions.sum()
success = 100 * (df.orders - r * df.sessions) / df.sessions.mean()  # 每人對成功率的貢獻（百分點），推導在 Ch 12
kinds = [("每人單數", df.orders.std(), 0.044, "{:.3f}"), ("結帳成功率（百分點）", success.std(), 1.77, "{:.2f}"), ("每人金額（NT$）", df.spend.std(), 11.2, "{:.1f}")]
rows = []
for name, sd, d, f in kinds:
    rows.append([name, f"{sd:.4g}", f.format(d), f"{est.n_per_arm(d, sd):,}", f"{est.n_per_arm(d / 2, sd):,}", f.format(est.mde(20_000, sd)), f"{100 * est.power(d, 20_000, sd):.0f}%"])
print("[一頁結帳] 雙尾 α ＝ 0.05、檢定力 80%；δ 用打開的真值")
print(txt.table(rows, ["指標", "標準差 σ", "δ", "看出 δ 要每組", "看出一半要", "每組 2 萬人的 MDE", "對 δ 的檢定力"]))
sd, base = kinds[0][1], est.n_per_arm(0.044, kinds[0][1])
print(f"[四個旋鈕] 從每人單數、每組 {base:,} 人出發，一次動一個")
turn = [("起點", {}), ("δ 變一半", dict(delta=0.022)), ("σ 少 15%（Ch 14 的 CUPED）", dict(sd=sd * np.sqrt(0.72))), ("檢定力 80% → 90%", dict(power=0.9)),
        ("檢定力 80% → 95%", dict(power=0.95)), ("α 0.05 → 0.01", dict(alpha=0.01)), ("α 0.05 → 0.10", dict(alpha=0.10))]
print(txt.table([[t, f"{(n := est.n_per_arm(**(dict(delta=0.044, sd=sd) | kw))):,}", f"{n / base:.2f}"] for t, kw in turn], ["", "每組幾人", "倍數"]))
print("[兩組不一樣多] 總共 40,000 人")
for share in (0.5, 0.2, 0.1, 0.01):
    print(f"  新版占 {100 * share:.0f}%：標準誤是五五分的 {np.sqrt(1 / share + 1 / (1 - share)) / 2:.2f} 倍，同樣精準要 {(1 / share + 1 / (1 - share)) / 4:.2f} 倍的總人數")
print(f"[人數不等於天數] 14 天的實驗，前 7 天就來了 {100 * (df.day < 7).mean():.0f}% 的人；後 7 天只多 {100 * (df.day >= 7).mean() / (df.day < 7).mean():.0f}%")
