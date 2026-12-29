"""同一家公司共用會議室：兩組會互相搶時段，實驗量到的差距就不等於全面上線後的差距。參數是假設的。"""
import numpy as np

rng = np.random.default_rng(19)
TENANT_DAYS, DEMAND, SLOTS = 20000, 40, 30  # 每家公司每天 40 次嘗試搶 30 個時段
FILL = {"control": 0.75, "variant": 0.85}   # 表單填得過的機率；填得過還要剛好選到空的時段


def run(share):  # share：分到 variant 的比例
    used, ok, n = np.zeros(TENANT_DAYS), {"c": 0, "v": 0}, {"c": 0, "v": 0}
    for _ in range(DEMAND):
        v = rng.random(TENANT_DAYS) < share
        passed = rng.random(TENANT_DAYS) < np.where(v, FILL["variant"], FILL["control"])
        got = passed & (rng.random(TENANT_DAYS) < 1 - used / SLOTS)
        used += got
        for k, m in (("c", ~v), ("v", v)):
            ok[k] += got[m].sum(); n[k] += m.sum()
    return {k: ok[k] / n[k] if n[k] else float("nan") for k in ok}


half, none, full = run(0.5), run(0), run(1)
print(f"  同公司各半：control {half['c']:.1%}、variant {half['v']:.1%}，實驗量到 {100 * (half['v'] - half['c']):+.1f} 個百分點")
print(f"  全部用舊版 {none['c']:.1%} → 全部用新版 {full['v']:.1%}，真正的差距 {100 * (full['v'] - none['c']):+.1f} 個百分點")
