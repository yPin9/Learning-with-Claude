"""quota 規格的格點實測：每人介於精確份額的 floor 與 ceil 之間（乘開：ws*a - ws < total*w < ws*a + ws）。
用法：python -I quota_check.py <translate 輸出資料夾>。total ∈ [-30, 30]，1–4 人，權重 0..3。這是測試不是證明。"""
import itertools
import sys

sys.path.insert(0, sys.argv[1])
import _dafny
from module_ import default__
bad = n = 0
for k in (1, 2, 3, 4):
    for w in itertools.product(range(4), repeat=k):
        ws = sum(w)
        if ws == 0: continue
        for t in range(-30, 31):
            a = list(default__.Allocate(t, _dafny.Seq(list(w)))); n += 1
            if not all(ws*a[i] - ws < t*w[i] < ws*a[i] + ws for i in range(k)): bad += 1
print(n, "inputs,", bad, "violate quota")
