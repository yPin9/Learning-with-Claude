"""跨語言差分：Python 的 split（Ch 0 原版）vs 它的 TypeScript 翻譯，透過一個常駐的 node 子行程。

用法：
  python xlang.py hypo <ts 模組> [--lossy]   Hypothesis（seed 0）找一個反例並縮小
  python xlang.py triage <ts 模組> [N]        固定 seed 隨機跑 N 筆，把不一致依規格分流
  python xlang.py alloc [N]                   tabsplit 的 allocate（Python）vs Ch 15 的 TS port，依規格分流
  python xlang.py cost                        每筆開一個 node vs 常駐一個 node 的耗時
"""

import json
import pathlib
import random
import subprocess
import sys
import time
from collections import Counter

from split_py import split as py_split

TS = pathlib.Path(__file__).resolve().parent.parent / "ts"


class Node:
    """常駐的 node 行程：一行請求、一行回應。"""

    def __init__(self, module: str, *flags: str) -> None:
        self.p = subprocess.Popen(["node", str(TS / "driver.ts"), str(TS / module), *flags],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def split(self, total: int, n: int) -> list[str] | str:
        assert self.p.stdin and self.p.stdout
        self.p.stdin.write(json.dumps({"total": str(total), "n": n}) + "\n")
        self.p.stdin.flush()
        res = json.loads(self.p.stdout.readline())
        return [str(x) for x in res["ok"]] if "ok" in res else "raise " + res["err"]

    def allocate(self, total: int, weights: list[int]) -> list[str] | str:
        assert self.p.stdin and self.p.stdout
        self.p.stdin.write(json.dumps({"total": str(total), "weights": weights}) + "\n")
        self.p.stdin.flush()
        res = json.loads(self.p.stdout.readline())
        return [str(x) for x in res["ok"]] if "ok" in res else "raise " + res["err"]

    def close(self) -> None:
        assert self.p.stdin
        self.p.stdin.close()
        self.p.wait()


def py_side(total: int, n: int) -> list[str] | str:
    try:
        return [str(x) for x in py_split(total, n)]
    except Exception as e:  # noqa: BLE001 — 差分要記錄「哪一邊丟了什麼」，不是處理它
        return "raise " + type(e).__name__


def spec_ok(out: list[str] | str, total: int) -> bool:
    """tabsplit allocate 的規格 A1（總和不變）+ A2（權重相同差 ≤ 1），套在等權重的 split 上。"""
    if isinstance(out, str) or any(x in ("NaN", "null", "None") for x in out):
        return False
    v = [int(x) for x in out]
    return sum(v) == total and max(v) - min(v) <= 1


def verdict(total: int, a: list[str] | str, b: list[str] | str) -> str:
    """差異分流：先看是不是只差在表示法，再拿規格當仲裁。"""
    if not isinstance(a, str) and not isinstance(b, str) and [x.lstrip("-") if x == "-0" else x for x in b] == a:
        return "表示層：只差在 -0（整數意義相同）"
    pa, pb = spec_ok(a, total), spec_ok(b, total)
    return {(True, False): "Python 符合規格、TS 違反 → TS 錯",
            (False, True): "TS 符合規格、Python 違反 → Python（原版）錯",
            (False, False): "兩邊都違反規格 → 兩邊都錯",
            (True, True): "兩邊都符合規格 → 合法的不同答案，不是 bug"}[(pa, pb)]


def hypo(module: str, flags: list[str]) -> None:
    from hypothesis import given, seed, settings
    from hypothesis import strategies as st

    node = Node(module, *flags)

    @seed(0)
    @settings(max_examples=1000, database=None, deadline=None)
    @given(st.integers(-10**18, 10**18), st.integers(1, 20))
    def same(total: int, n: int) -> None:
        a, b = py_side(total, n), node.split(total, n)
        assert a == b, f"split({total}, {n})：Python {a}，TS {b}"

    try:
        same()
        print("1000 筆全部一致")
    except AssertionError as e:
        print("縮小後的反例：", str(e).splitlines()[0])
    finally:
        node.close()


def triage(module: str, n_cases: int) -> None:
    node, rng = Node(module), random.Random(20)
    groups: Counter[str] = Counter()
    example: dict[str, str] = {}
    for _ in range(n_cases):
        total = rng.randint(-10**6, 10**6) if rng.random() < 0.8 else rng.randint(-10**18, 10**18)
        n = rng.randint(1, 20)
        a, b = py_side(total, n), node.split(total, n)
        if a != b:
            k = verdict(total, a, b)
            groups[k] += 1
            ex = f"split({total}, {n})：Python {a}，TS {b}"
            if len(ex) < len(example.get(k, ex + "x")):   # 每類留最短的例子
                example[k] = ex
    node.close()
    print(f"{module}：{n_cases} 筆，不一致 {sum(groups.values())} 筆")
    for k, c in groups.most_common():
        print(f"  {c:5d}  {k}\n         例：{example[k]}")


def alloc(n_cases: int) -> None:
    """tabsplit 的 allocate 與它的 TS port 逐筆比對；分歧時用 allocate docstring 的規格 1、2 仲裁。"""
    from tabsplit.allocate import allocate
    from tabsplit.money import Money

    def ok(out: list[str] | str, total: int, w: list[int]) -> bool:
        if isinstance(out, str):
            return False
        v = [int(x) for x in out]
        same_w = [[v[i] for i in range(len(w)) if w[i] == k] for k in set(w)]
        return sum(v) == total and all(max(g) - min(g) <= 1 for g in same_w)

    node, rng = Node("allocate_trunc.ts"), random.Random(20)
    groups: Counter[str] = Counter()
    example: dict[str, str] = {}
    agree_but_wrong = 0
    for _ in range(n_cases):
        total = rng.randint(-10**4, 10**4)
        w = [rng.randint(1, 3) for _ in range(rng.randint(1, 6))]
        a = [str(m.minor) for m in allocate(Money(total, "USD"), w)]
        b = node.allocate(total, w)
        if a == b:
            agree_but_wrong += not ok(a, total, w)
            continue
        pa, pb = ok(a, total, w), ok(b, total, w)
        k = {(True, False): "TS 錯", (False, True): "Python 錯", (False, False): "兩邊都錯", (True, True): "兩邊都對（合法的不同答案）"}[(pa, pb)]
        groups[k] += 1
        ex = f"allocate({total}, {w})：Python {a}，TS {b}"
        if len(ex) < len(example.get(k, ex + "x")):
            example[k] = ex
    node.close()
    print(f"{n_cases} 筆，不一致 {sum(groups.values())} 筆；一致但兩邊都違反規格 {agree_but_wrong} 筆（差分看不見）")
    for k, c in groups.most_common():
        print(f"  {c:5d}  {k}\n         例：{example[k]}")


def cost() -> None:
    cases = [(random.Random(i).randint(-10**6, 10**6), 3) for i in range(200)]
    t = time.perf_counter()
    for total, n in cases[:50]:
        nd = Node("split_trunc.ts"); nd.split(total, n); nd.close()
    per_spawn = (time.perf_counter() - t) / 50
    nd = Node("split_trunc.ts")
    nd.split(0, 1)  # 暖機：載入模組
    t = time.perf_counter()
    for total, n in cases:
        nd.split(total, n)
    per_call = (time.perf_counter() - t) / len(cases)
    nd.close()
    print(f"每筆開一個 node：{per_spawn * 1000:.1f} ms/筆；常駐一個 node：{per_call * 1000:.3f} ms/筆；約 {per_spawn / per_call:.0f} 倍")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "hypo":
        hypo(sys.argv[2], sys.argv[3:])
    elif cmd == "triage":
        triage(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 5000)
    elif cmd == "alloc":
        alloc(int(sys.argv[2]) if len(sys.argv) > 2 else 5000)
    else:
        cost()
