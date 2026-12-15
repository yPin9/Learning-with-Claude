"""產生兩份 tabsplit 副本：orig（原樣，B1–B12 都在）與 fixed（只修 B1、B2、B5、B8）。

用法：python make_variants.py <目的地>     → <目的地>/orig/tabsplit、<目的地>/fixed/tabsplit
lab/tabsplit/ 本身不動；fixed 只拿來量「監控在正確實作上會不會誤報」。
fixed 的 parse_amount 在超過 28 位有效數字時仍會受 decimal 預設精度影響（見 Ch 31 的附註），本章流量不會碰到。
"""

import pathlib
import shutil
import sys

SRC = pathlib.Path(__file__).resolve().parent.parent / "tabsplit" / "src" / "tabsplit"

FIXES = {
    "allocate.py": [(
        "    shares[0] += remainder\n",
        # 最大餘數法：零頭一人一份，給小數部分最大的人；同權重的人小數部分相同，依序號拿，所以最多差 1
        "    order = sorted(range(len(weights)), key=lambda i: (-(total.minor * weights[i] % wsum), i))\n"
        "    for i in order[:remainder]:\n"
        "        shares[i] += 1\n",
    )],
    "settle.py": [(
        "        if debtors[i][0] == 0:\n            i += 1\n        elif creditors[j][0] == 0:\n            j += 1\n",
        "        if debtors[i][0] == 0:\n            i += 1\n        if creditors[j][0] == 0:\n            j += 1\n",
    )],
    "money.py": [(
        "    exp = EXPONENT[currency]\n    scaled = d * (10**exp)\n",
        "    if not d.is_finite():\n"
        "        raise ValueError(f\"not a finite number: {text!r}\")\n"
        "    exp = EXPONENT[currency]\n    scaled = d * (10**exp)\n"
        "    if scaled != scaled.to_integral_value():\n"
        "        raise ValueError(f\"too many decimals for {currency}: {text!r}\")\n",
    )],
}


def main() -> None:
    dest = pathlib.Path(sys.argv[1])
    for name in ("orig", "fixed"):
        target = dest / name / "tabsplit"
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(SRC, target, ignore=shutil.ignore_patterns("__pycache__"))
    for fname, edits in FIXES.items():
        p = dest / "fixed" / "tabsplit" / fname
        s = p.read_text()
        for old, new in edits:
            if s.count(old) != 1:
                sys.exit(f"make_variants: {fname} 找不到要替換的片段（tabsplit 變了？）")
            s = s.replace(old, new)
        p.write_text(s)
    print(f"orig  = {dest / 'orig'}\nfixed = {dest / 'fixed'}（修 B1、B2、B5、B8）")


if __name__ == "__main__":
    main()
