"""Ch 24：修正版 allocate 的公平性，人數 N 從 2 加到 7。

用 rlimit（Z3 內部的工作量計數）當預算而不是秒數：秒數會隨機器負載伸縮，rlimit 不會。
但實測兩次執行的 rlimit 用量不同（答案相同），所以預算要留餘裕。
"""

import time

from z3 import And, If, Implies, Int, Not, Solver, Sum

BUDGET = 400_000_000


def model(n):
    total = Int("total")
    ws = [Int(f"w{i}") for i in range(n)]
    pre = [w >= 0 for w in ws] + [Sum(ws) > 0]
    shares = [total * w / Sum(ws) for w in ws]
    rem = total - Sum(shares)
    out = []
    for s_i, w in zip(shares, ws):
        give = And(rem > 0, w > 0)
        out.append(If(give, s_i + 1, s_i))
        rem = If(give, rem - 1, rem)
    fair = And([Implies(ws[i] == ws[j], out[i] - out[j] <= 1)
                for i in range(n) for j in range(n) if i != j])
    return pre, fair


def rlimit_used(s):
    st = s.statistics()
    return st.get_key_value("rlimit count") if "rlimit count" in st.keys() else 0


prev = 0
for n in range(2, 8):
    pre, fair = model(n)
    s = Solver()
    s.set("rlimit", BUDGET)
    s.add(pre)
    s.add(Not(fair))
    t = time.perf_counter()
    r = s.check()
    used = rlimit_used(s)  # 這個計數在同一個行程裡是累加的，所以減掉上一次
    why = f"({s.reason_unknown()})" if str(r) == "unknown" else ""
    print(f"N={n}  {str(r):7} {why:11} rlimit {used - prev:>11,}  {time.perf_counter() - t:6.1f}s")
    prev = used
