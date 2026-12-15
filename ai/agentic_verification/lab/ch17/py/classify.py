"""把 settle 的倖存 mutant 和原版在一個有界範圍內窮舉比較，分成三類。

用法：python classify.py <跑過 mutmut 的專案目錄> <mutant 編號...>
範圍：2–4 個人、每人淨額 -4..4、總和為 0（共 559 組輸入）。
  equivalent      每組輸入的輸出都和原版一模一樣
  spec-equivalent 輸出不同，但原版符合規格的每組輸入，mutant 也符合
  killable        找得到一組輸入：原版符合規格、mutant 不符合（印出那組輸入）
直接呼叫 mutmut 產生的 x_settle__mutmut_N 函式，不經過 trampoline。
"""

import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(sys.argv[1], "mutants", "src")))
from tabsplit import settle as m  # noqa: E402


def meets_spec(balances, run):
    try:
        transfers = run(balances)
    except Exception:
        return False
    after = dict(balances)
    for t in transfers:
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    nonzero = sum(1 for v in balances.values() if v != 0)
    return (all(v == 0 for v in after.values())
            and all(t.minor > 0 for t in transfers)
            and len(transfers) <= max(nonzero - 1, 0))


inputs = [dict(zip("abcd", vals))
          for n in range(2, 5)
          for vals in itertools.product(range(-4, 5), repeat=n) if sum(vals) == 0]
orig = m.x_settle__mutmut_orig
print(f"{len(inputs)} inputs")
for n in sys.argv[2:]:
    mut = getattr(m, f"x_settle__mutmut_{n}")
    if all(orig(b) == mut(b) for b in inputs):
        print(f"  {n:>3}: equivalent")
        continue
    bad = next((b for b in inputs if meets_spec(b, orig) and not meets_spec(b, mut)), None)
    print(f"  {n:>3}: " + ("spec-equivalent" if bad is None else f"killable, e.g. {bad}"))
