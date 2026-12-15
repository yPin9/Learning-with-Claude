"""數解空間（Ch 27 做法三）：在幾個小輸入上列舉每人 -5..10 的所有輸出，數每份規格接受幾個。

用法：python -I count_solutions.py [--extra 甲 乙] 名稱=<翻譯資料夾> ...
  --extra 甲 乙：另外列出「甲接受、乙拒絕」的輸出（例：Proposed 比參考規格多收了哪些）
規格是 Dafny 原檔經 `dafny translate py` 編譯的 Pre/Post（evalpy.py 執行），不是手抄的 Python 版。
"""
import itertools
import json
import pathlib
import subprocess
import sys

EVAL = pathlib.Path(__file__).resolve().parent / "evalpy.py"
INPUTS = [(7, [1, 1, 1]), (6, [2, 1, 1]), (1, [0, 1, 1]), (3, [1, 2, 1])]
RANGE = range(-5, 11)
args = sys.argv[1:]
extra = None
if args[:1] == ["--extra"]:
    extra, args = (args[1], args[2]), args[3:]
specs = dict(x.split("=", 1) for x in args)
diffs = []
print(f"{'輸入':<18}" + "".join(f"{n:>11}" for n in specs))
for t, w in INPUTS:
    outs = [list(a) for a in itertools.product(RANGE, repeat=len(w))]
    row, acc = [], {}
    for name, d in specs.items():
        p = subprocess.run([sys.executable, "-I", str(EVAL), d, "spec"], capture_output=True, text=True,
                           input="".join(json.dumps([t, w, a]) + "\n" for a in outs), check=True)
        acc[name] = [a for a, x in zip(outs, p.stdout.splitlines()) if json.loads(x)[1] is True]
        row.append(len(acc[name]))
    if extra:
        more = [a for a in acc[extra[0]] if a not in acc[extra[1]]]
        if more:
            diffs.append(f"{t} {w}：{extra[0]} 多收了 {more}")
    print(f"{f'{t} {w}':<18}" + "".join(f"{c:>11}" for c in row))
for line in diffs:
    print(line)
print(f"（每個輸入列舉 {len(RANGE)}^3 = {len(RANGE) ** 3:,} 個候選輸出）")
