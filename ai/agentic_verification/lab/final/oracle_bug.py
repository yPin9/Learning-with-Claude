"""「預言和候選版犯同一個錯」的示範：第 2 關全綠、第 3 關抓到。

用法：python oracle_bug.py <g2 的複本資料夾> <候選工作區>
  把 <g2 複本>/ref_ledger.py 的 L1 換算改成「平手一律進位」，也把 <候選工作區> 的 ledger.py 的 L1 換算改成同一個錯
  （L5 報價保持正確，所以第 2 關那條不需要預言的 L5 property 碰不到它）。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
HALF_UP = "(2 * n + d) // (2 * d)  # 同一個錯：平手一律進位"


def swap(path: pathlib.Path, old: str, new: str) -> None:
    text = path.read_text(encoding="utf-8")
    if text.count(old) != 1:
        sys.exit(f"oracle_bug: {path} 裡找不到唯一的錨點")
    path.write_text(text.replace(old, new), encoding="utf-8")


g2, ws = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
swap(g2 / "ref_ledger.py", "    return round_div(minor * p * 10 ** max(s, 0), q * 10 ** max(-s, 0))\n",
     f"    n, d = minor * p * 10 ** max(s, 0), q * 10 ** max(-s, 0)\n    return {HALF_UP}\n")
ref = (HERE / "reference/ledger.py").read_text(encoding="utf-8")
old = "        d *= 10**-s\n    return round_div(n, d)\n\n\ndef quote("
if ref.count(old) != 1:
    sys.exit("oracle_bug: reference/ledger.py 的錨點不見了")
(ws / "src/tabsplit/ledger.py").write_text(ref.replace(old, f"        d *= 10**-s\n    return {HALF_UP}\n\n\ndef quote("), encoding="utf-8")
