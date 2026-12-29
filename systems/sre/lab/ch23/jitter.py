"""抖動解決的是「同時回來」，不是「總共回來幾次」。1,000 個客戶端在同一刻斷線，1 秒後服務恢復。"""
import random
from collections import Counter

from srelab.resilience import backoff

N, DOWN, CAP = 1000, 1.0, 40              # 服務每 0.1 秒做得完 40 筆，超過的被拒絕


def go(base, jitter):
    rng, slots, attempts, waiting = random.Random(23), Counter(), 0, {0: [0] * N}
    done_at = 0
    for slot in range(2000):                                # 一格 0.1 秒
        ready = waiting.pop(slot, [])
        attempts += len(ready)
        slots[slot] = len(ready)
        ok = 0 if slot / 10 < DOWN else CAP
        rng.shuffle(ready)
        if ready[:ok]:
            done_at = slot / 10
        for n in ready[ok:]:
            wait = backoff(n, base, 10.0, rng if jitter else None)
            waiting.setdefault(slot + max(1, round(wait * 10)), []).append(n + 1)
        if not waiting:
            break
    after = [v for s, v in slots.items() if s / 10 >= DOWN]
    return attempts, max(after), sum(v > 0 for v in after), done_at


print("[1,000 個客戶端同時失敗] 每 0.1 秒最多接 40 筆")
print("  總共送幾次  恢復後最擠的 0.1 秒  全部成功要幾秒")
for name, base, jitter in (("每 0.1 秒重試", 0.0, False), ("退避，沒有抖動", 0.2, False), ("退避，有抖動", 0.2, True)):
    a, top, _, end = go(base, jitter)
    print(f"  {a:10,}  {top:19,}  {end:14.1f}   {name}")
