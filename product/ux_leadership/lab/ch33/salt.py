"""兩個實驗用同一把鹽會怎樣。A 是真的有效，B 什麼都沒改；看 B 量到什麼。人與效果都是模擬的。"""
import hashlib
import numpy as np

N, BASE, EFFECT = 32000, 0.60, 0.05  # 每人一次嘗試；A 讓完成率多 5 個百分點（假設）
users = [f"U{i + 1:05d}" for i in range(N)]


def bucket(salt):  # 和 flags.mjs 同一個算法
    return np.array([int.from_bytes(hashlib.sha256(f"{salt}:{u}".encode()).digest()[:4], "big") for u in users]) / 2 ** 32


def measure(assign, ok):  # 差距與它的標準誤，單位是百分點
    a, b = ok[~assign], ok[assign]
    return 100 * (b.mean() - a.mean()), 100 * (a.var() / len(a) + b.var() / len(b)) ** 0.5


rng = np.random.default_rng(33)
A = bucket("exp-a") < 0.5
ok = rng.random(N) < BASE + EFFECT * A
for name, B in (("B 用自己的鹽", bucket("exp-b") < 0.5), ("B 和 A 用同一把鹽", bucket("exp-a") < 0.5), ("同一把鹽，B 只放 20%", bucket("exp-a") < 0.2)):
    d, se = measure(B, ok)
    print(f"  {name}：B 的實驗組有 {A[B].mean():.0%} 也在 A 的實驗組；B 量到 {d:+.1f} 個百分點（95% 區間 {d - 1.96 * se:+.1f}～{d + 1.96 * se:+.1f}）")

print("[誰一直當白老鼠] 一年 12 次放量，每次先給 1%")
for name, salts in (("每次換鹽", [f"release-{i}" for i in range(12)]), ("全公司共用一把鹽", ["company"] * 12)):
    times = sum((bucket(s) < 0.01).astype(int) for s in salts)
    print(f"  {name}：碰過 {int((times > 0).sum()):,} 人，最倒楣的人碰到 {times.max()} 次")
