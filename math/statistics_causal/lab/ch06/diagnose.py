"""四個檢查：這份資料的平均數，可不可以放心用鐘形。"""
import numpy as np
from scipy import stats

from common import spend, txt, world


def check(x, seed=0):
    g, n = np.random.default_rng(seed), len(x)
    skew = stats.skew(x)
    m = np.concatenate([x[g.integers(0, n, (2_000, n), dtype=np.int32)].mean(axis=1) for _ in range(20)])  # 拿樣本當母體重抽四萬次（Ch 8）
    se = x.std(ddof=1) / np.sqrt(n)
    half = stats.skew(x[: n // 10])
    return [f"{n:,}", f"{skew:.1f}", f"{355 * skew ** 2:,.0f}" if abs(skew) > 1 else "—", f"{half:.1f}", f"{100 * x.max() / x.sum():.1f}%",
            f"{(x.mean() - np.delete(x, x.argmax()).mean()) / se:.2f}", f"{stats.skew(m):.2f}"]


g, y = np.random.default_rng(3), spend()
df, _ = world.checkout_ab()
rows = [["每人單數", *check(df.orders[df.arm == 0].to_numpy(float)[:2_000])],
        ["每人消費", *check(y[:2_000])],
        ["每人消費（只有 100 人）", *check(y[:100])],
        ["詐欺（0.4%）", *check((g.random(2_000) < 0.004).astype(float))],
        ["冪律 α＝1.2", *check((1 - g.random(2_000)) ** (-1 / 1.2))]]
print(txt.table(rows, ["資料", "n", "偏態", "355×偏態²", "前一成的偏態", "最大一筆占總和", "拿掉它動幾個 SE", "重抽平均的偏態"]))
print(f"  偏態 ÷ √n 要小於 1 ÷ √355 = {1 / np.sqrt(355):.3f}，和「n 大於 355×偏態²」是同一句話")
