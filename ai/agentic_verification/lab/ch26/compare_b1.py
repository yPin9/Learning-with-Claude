"""手工翻譯有沒有翻對？把 broken/alloc_b1.dfy 翻成的 Python 和真正的 tabsplit allocate 在小格點上逐一比對。
用法：python compare_b1.py <alloc_b1 的 translate 輸出資料夾>
格點：total ∈ [-30, 30]，1–3 人，每人權重 0..3（總和 > 0）。只讀 lab/tabsplit，不改。"""
import itertools
import pathlib
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tabsplit" / "src"))
import _dafny  # noqa: E402
from module_ import default__  # noqa: E402
from tabsplit.allocate import allocate  # noqa: E402
from tabsplit.money import Money  # noqa: E402

n = same = 0
diffs = []
for k in (1, 2, 3):
    for w in itertools.product(range(4), repeat=k):
        if sum(w) == 0:
            continue
        for total in range(-30, 31):
            n += 1
            py = [m.minor for m in allocate(Money(total, "USD"), list(w))]
            dfy = list(default__.Allocate(total, _dafny.Seq(list(w))))
            if py == dfy:
                same += 1
            else:
                diffs.append((total, w, py, dfy))
print(f"{n} 組輸入，{same} 組完全相同，{len(diffs)} 組不同")
for d in diffs[:5]:
    print("  不同：", d)
