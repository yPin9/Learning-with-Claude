"""兩份 99% 的東西，合起來是多少？獨立、有共同原因、切換會失敗，三種世界。"""
import random

from ch02.text import pad
from srelab.data import rows

A, N = 0.99, 2_000_000


def formula(a, shared=0.0, switch=1.0):
    """shared：故障裡有多少比例是兩份一起壞；switch：主要的壞了，切換成功的機率。"""
    q = 1 - a
    both = shared * q
    alone = (1 - shared) * q / (1 - both)             # 沒有一起壞時，單獨壞的機率
    return 1 - both - (1 - both) * alone * (1 - switch * (1 - alone))


def simulate(a, shared=0.0, switch=1.0, seed=7):
    q = 1 - a
    both = shared * q
    alone = (1 - shared) * q / (1 - both)
    r, down = random.Random(seed).random, 0
    for _ in range(N):
        if r() < both:
            down += 1
        elif r() < alone and (r() < alone or r() >= switch):
            down += 1
    return 1 - down / N


# 兩份都跑同一個版本、同一份設定、同一張憑證、面對同一批人潮時，擋不住的起因
SAME = {"code": "程式", "config": "設定與開關", "capacity": "容量", "expiry": "到期", "db": "資料庫"}

if __name__ == "__main__":
    print(f"[兩份 {A:.0%}] 模擬 {N:,} 個時段")
    for name, kw in (("只有一份", None), ("完全獨立、切換一定成功", {}), ("一成的故障會一起壞", {"shared": 0.1}),
                     ("三成的故障會一起壞", {"shared": 0.3}), ("獨立，但切換有一成會失敗", {"switch": 0.9}),
                     ("一成一起壞，而且切換有一成會失敗", {"shared": 0.1, "switch": 0.9})):
        if kw is None:
            print("  " + pad(name, 36) + f"{A:.3%}　一年約停 {(1 - A) * 8760:5.1f} 小時")
            continue
        f, s = formula(A, **kw), simulate(A, **kw)
        assert abs(f - s) < 0.0002, (name, f, s)
        print("  " + pad(name, 36) + f"{f:.3%}　一年約停 {(1 - f) * 8760:5.1f} 小時　（模擬 {s:.3%}）")
    inc = rows("incidents")
    n = {k: sum(r["trigger"] == k for r in inc) for k in SAME}
    print(f"[照抄一份，擋得住去年的幾起] {len(inc)} 起事故裡")
    print("  兩份會一起壞：" + "、".join(f"{SAME[k]} {v}" for k, v in n.items()) + f" → 合計 {sum(n.values())} 起")
    print(f"  其餘 {len(inc) - sum(n.values())} 起是依賴 {sum(r['trigger'] == 'dependency' for r in inc)}、不明 {sum(r['trigger'] == 'unknown' for r in inc)}")
