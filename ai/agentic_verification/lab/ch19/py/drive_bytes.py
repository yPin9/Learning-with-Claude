"""沒有 Atheris 時的替身：用固定 seed 的隨機位元組直接餵 Hypothesis 的 fuzz_one_input。
Atheris / libFuzzer 做的是同一件事，差別在於它們會依覆蓋率挑下一個位元組串，這裡是純隨機。"""
import random
import re
import sys
from collections import Counter

from test_fuzzlike import test_grammar

fuzz = test_grammar.hypothesis.fuzz_one_input
rng = random.Random(0)
n = int(sys.argv[1])
seen: Counter[str] = Counter()
first: dict[str, int] = {}
valid = 0
for i in range(n):
    try:
        if fuzz(rng.randbytes(rng.randint(1, 200))) is not None:
            valid += 1
    except Exception as e:  # noqa: BLE001 — 這裡就是要把每種失敗分桶
        msg = re.sub(r"'[^']*'", "...", str(e).split(" in ")[0])  # 去掉具體名字，同一類放同一桶
        key = f"{type(e).__name__}: {msg[:50]}"
        seen[key] += 1
        first.setdefault(key, i)
print(f"{n} 個隨機 buffer，{valid} 個通過，{sum(seen.values())} 個失敗")
for key, c in seen.most_common():
    print(f"  {c:5d} 次  第一次在第 {first[key]:5d} 個  {key}")
