"""把 Hypothesis 的「找到 → 縮小」過程攤開來看。

用法：python trace_shrink.py seed <N>      固定 seed、不用資料庫，印出第一個反例與 shrink 結果
      python trace_shrink.py db <目錄>     不固定 seed、用 <目錄> 當反例資料庫（跑兩次看差別）
      python trace_shrink.py many <N>      seed 0..N-1 各跑一次，統計縮小後的反例有幾種
"""

import sys
from collections import Counter

from hypothesis import given, seed, settings
from hypothesis import strategies as st
from hypothesis.database import DirectoryBasedExampleDatabase

from tabsplit.allocate import allocate
from tabsplit.money import Money

amounts = st.integers(min_value=-1_000_000, max_value=1_000_000)
weights = st.lists(st.integers(min_value=0, max_value=10), min_size=1, max_size=50).filter(
    lambda ws: sum(ws) > 0
)

calls = 0
failures: list[tuple[int, int, list[int]]] = []


def fair(minor: int, ws: list[int]) -> None:
    global calls
    calls += 1
    shares = allocate(Money(minor, "USD"), ws)
    for w in set(ws):
        group = [s.minor for s, wi in zip(shares, ws) if wi == w]
        if max(group) - min(group) > 1:
            failures.append((calls, minor, ws))
            raise AssertionError


def short(ws: list[int]) -> str:
    return str(ws) if len(ws) <= 8 else f"[{', '.join(map(str, ws[:8]))}, ...]（{len(ws)} 個）"


def run_seed(s: int) -> tuple[int, list[int]] | None:
    failures.clear()
    test = seed(s)(settings(database=None)(given(amounts, weights)(fair)))
    try:
        test()
    except AssertionError:
        return failures[-1][1], failures[-1][2]
    return None


def main() -> None:
    mode, arg = sys.argv[1], sys.argv[2]
    if mode == "many":
        results = Counter(str(run_seed(s)) for s in range(int(arg)))
        for r, k in results.most_common():
            print(f"{k:3d} 個 seed 縮小到 (minor, ws) = {r}")
        return
    if mode == "seed":
        test = seed(int(arg))(settings(database=None)(given(amounts, weights)(fair)))
    else:
        db = DirectoryBasedExampleDatabase(arg)
        test = settings(database=db)(given(amounts, weights)(fair))
    try:
        test()
        print(f"通過，共呼叫 {calls} 次")
        return
    except AssertionError:
        pass
    n0, m0, w0 = failures[0]
    n1, m1, w1 = failures[-1]
    print(f"第一個反例：第 {n0} 次呼叫，minor={m0}，ws={short(w0)}")
    print(f"縮小之後  ：minor={m1}，ws={w1}")
    print(f"總呼叫 {calls} 次，其中失敗 {len(failures)} 次")


if __name__ == "__main__":
    main()
