"""A/A：兩組完全相同，各種算法喊了幾次「顯著」。"""
import numpy as np

from common import Z, est, mine, rows_se, sim, txt, world

R, n = 2_000, 4_000
hits, ps = {k: 0 for k in ("每次結帳當獨立", "delta method（以人為單位）", "每個人一票，t 檢定")}, []
for seed in range(R):
    df, _ = world.checkout_ab(n=n, effect=0, seed=seed)
    s, k, arm = df.sessions.to_numpy(float), df.orders.to_numpy(float), df.arm.to_numpy() == 1
    z = lambda f: (lambda a, b: (b[0] - a[0]) / np.hypot(a[1], b[1]))(f(k[~arm], s[~arm]), f(k[arm], s[arm]))  # noqa: E731
    hits["每次結帳當獨立"] += abs(z(rows_se)) > Z
    hits["delta method（以人為單位）"] += abs(z(mine)) > Z
    hits["每個人一票，t 檢定"] += est.diff((k / s)[~arm], (k / s)[arm]).p < 0.05
print(f"[A/A 測試] 每次 {n:,} 人，{R:,} 次，模擬誤差約 ±0.5～0.7 個百分點")
print(txt.table([[a, f"{100 * v / R:.1f}%"] for a, v in hits.items()], ["", "誤報"]))
