"""Ch 14：從 tabsplit 複製出幾個變體，給 classify / 突變實驗用。不動 lab/tabsplit/。

用法：python make_variants.py <tabsplit 原始目錄> <輸出目錄>
產生：
  buggy/      原封不動的副本（B1、B5 都在）
  fixed/      修好 B1（零頭一人 1 分，從第一個人開始）與 B5（同時歸零時兩邊都前進）
  mut_split/  手工突變：每筆轉帳拆成兩半（歸零仍成立；筆數上限、每筆 > 0 不一定）
  mut_swap/   手工突變：轉帳方向寫反（歸零不成立）
  mut_empty/  手工突變：永遠回傳空清單（歸零不成立）
"""

import pathlib
import shutil
import sys

src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
IGNORE = shutil.ignore_patterns(".ruff_cache", "__pycache__", ".pytest_cache", ".hypothesis", ".coverage")


def variant(name: str, edits: list[tuple[str, str, str]]) -> None:
    d = out / name
    shutil.copytree(src, d, ignore=IGNORE)
    for rel, old, new in edits:
        p = d / "src/tabsplit" / rel
        text = p.read_text()
        assert text.count(old) == 1, f"{name}: {rel} 找不到要替換的片段"
        p.write_text(text.replace(old, new))


FIX_B1 = ("allocate.py", "    shares[0] += remainder\n",
          "    for i in range(remainder):\n        shares[i] += 1\n")
FIX_B5 = ("settle.py", "        elif creditors[j][0] == 0:\n",
          "        if creditors[j][0] == 0:\n")
APPEND = "        out.append(Transfer(d, c, amt))\n"

variant("buggy", [])
variant("fixed", [FIX_B1, FIX_B5])
variant("mut_split", [("settle.py", APPEND,
                       "        out.append(Transfer(d, c, amt // 2))\n"
                       "        out.append(Transfer(d, c, amt - amt // 2))\n")])
variant("mut_swap", [("settle.py", APPEND, "        out.append(Transfer(c, d, amt))\n")])
variant("mut_empty", [("settle.py", "    return out\n", "    return []\n")])
print("variants:", " ".join(sorted(p.name for p in out.iterdir())))
