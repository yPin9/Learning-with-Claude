"""分格：一個主辦單位的異常流量，會連累多少別人。180 家、8 台機器。"""
import itertools
import random

HOSTS, CLIENTS = 8, 180


def blast(assign):
    """0 號客戶的請求會弄倒它用到的每一台。回傳其他客戶中：完全不能用、剩一部分機器、完全不受影響。"""
    dead = set(assign[0])
    left = [len(set(a) - dead) / len(a) for a in assign[1:]]
    return [sum(f(x) for x in left) for f in (lambda x: x == 0, lambda x: 0 < x < 1, lambda x: x == 1)]


rng = random.Random(24)
pairs = list(itertools.combinations(range(HOSTS), 2))
LAYOUTS = {
    "大家共用 8 台": [tuple(range(HOSTS))] * CLIENTS,
    "分成 4 組，每組 2 台": [(i % 4 * 2, i % 4 * 2 + 1) for i in range(CLIENTS)],
    "每家隨機配 2 台": [rng.choice(pairs) for _ in range(CLIENTS)],
}
print(f"[一家主辦單位的流量弄倒它用到的機器] 其餘 {CLIENTS - 1} 家；8 台取 2 台有 {len(pairs)} 種組合")
print("  完全不能用  剩一半機器  不受影響")
for name, a in LAYOUTS.items():
    dead, half, fine = blast(a)
    print(f"  {dead:10}  {half:10}  {fine:8}   {name}")
