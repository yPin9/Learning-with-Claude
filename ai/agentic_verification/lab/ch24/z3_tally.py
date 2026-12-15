"""Ch 24 §路徑爆炸：同一個 tally 寫成「一條公式」交給 Z3，而不是一條一條路徑走。"""

import time

from z3 import If, Int, Solver, Sum

for n in (4, 8, 12, 16, 64):
    xs = [Int(f"x{i}") for i in range(n)]
    # 每個分支變成一個 If 運算式；2**n 條路徑壓在同一條公式裡，由 solver 內部的 SAT 搜尋處理
    hits = Sum([If((x > 0) == (i % 2 == 0), 1, 0) for i, x in enumerate(xs)])
    s = Solver()
    s.add(hits == n)  # 否定後置條件 __return__ != n
    t = time.perf_counter()
    r = s.check()
    m = s.model()
    print(f"n={n:<3} {r}  {(time.perf_counter() - t) * 1000:6.1f} ms  前四個: {[m[x] for x in xs[:4]]}")
