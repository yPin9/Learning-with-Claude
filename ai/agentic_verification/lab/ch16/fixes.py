"""Ch 16：在 tabsplit 副本上，逐一修掉 B1–B8，產生「單一 bug 變體」。

用途：判斷一個 property 抓到哪個 bug。property「抓到 Bk」的定義是：
  在全部修好的版本（fixed）上通過，而且在「只留下 Bk、其他都修好」的版本（only-Bk）上失敗。
只看「在原版 tabsplit 上紅了」不夠：原版同時有好幾個 bug，紅燈無法歸因。

每個修法都是對副本做字串替換；找不到錨點就中止（代表 tabsplit 被改過）。
修法本身也要驗證：check_fixes() 用答案表的「重現」輸入，確認 fixed 上症狀消失、only-Bk 上症狀還在。
"""

import pathlib
import shutil
import sys

ALLOC_OLD = "    shares[0] += remainder\n"
# 最大餘數法：零頭一人 1 單位，給「被捨去最多」的人；同樣多時照名單順序。
ALLOC_NEW = """    order = sorted(range(len(weights)), key=lambda i: (-(total.minor * weights[i] % wsum), i))
    for i in order[:remainder]:
        shares[i] += 1
"""

FIXES: dict[str, list[tuple[str, str, str]]] = {
    # 編號: [(檔案, 原文, 新文), ...]
    "B1": [("allocate.py", ALLOC_OLD, ALLOC_NEW)],
    "B2": [("money.py",
            "    scaled = d * (10**exp)\n",
            "    scaled = d * (10**exp)\n"
            "    if scaled != scaled.to_integral_value():\n"
            "        raise ValueError(f\"too many decimal places for {currency}: {text!r}\")\n")],
    "B8": [("money.py",
            "    exp = EXPONENT[currency]\n",
            "    if not d.is_finite():\n"
            "        raise ValueError(f\"not a finite number: {text!r}\")\n"
            "    exp = EXPONENT[currency]\n")],
    "B3": [("fx.py",
            "    value = m.minor * float(rate) * (10**shift)\n    return Money(int(value), to)\n",
            "    with localcontext() as ctx:\n"
            "        ctx.prec = 100\n"
            "        value = Decimal(m.minor) * rate * Decimal(10) ** shift\n"
            "        return Money(int(value.quantize(Decimal(1), rounding=ROUND_HALF_EVEN)), to)\n"),
           ("fx.py", "from decimal import Decimal\n",
            "from decimal import ROUND_HALF_EVEN, Decimal, localcontext\n")],
    "B4": [("fx.py", "        return m.minor  # type: ignore[return-value]\n", "        return m\n")],
    "B5": [("settle.py",
            "        if debtors[i][0] == 0:\n            i += 1\n        elif creditors[j][0] == 0:\n",
            "        if debtors[i][0] == 0:\n            i += 1\n        if creditors[j][0] == 0:\n")],
    "B6": [("parse.py", "        name, _, w = part.partition(\"*\")\n",
            "        name, _, w = part.partition(\"*\")\n        name = name.strip()\n")],
    "B7": [("parse.py", "    head, _, tail = line.partition(\" for \")\n",
            "    head, sep, tail = line.partition(\" for \")\n"
            "    if not sep:\n"
            "        raise ValueError(\"missing 'for' clause\")\n"),
           ("parse.py", "        weights[name] = weights.get(name, 0) + (int(w) if w else 1)\n",
            "        if not name.strip():\n"
            "            raise ValueError(\"empty participant name\")\n"
            "        weights[name] = weights.get(name, 0) + (int(w) if w else 1)\n")],
}
BUGS = list(FIXES)          # 本章處理的 8 個：B1 B2 B8 B3 B4 B5 B6 B7

# docstring 有兩處可以兩讀。上面的 FIXES 採「看數值、同幣別忽略匯率」（和原實作的選擇一致）；
# LITERAL 是另一種同樣合法的讀法，只換掉 B2、B4 的修法：
#   P2「小數位數超過就拒絕」照字面算位數（"1.000" 給 EUR 也拒絕）；
#   F2「1 單位 m.currency = rate 單位 to」同幣別也照套匯率（拿掉同幣別的特例分支）。
LITERAL: dict[str, list[tuple[str, str, str]]] = {
    "B2": [("money.py",
            "    scaled = d * (10**exp)\n",
            "    scaled = d * (10**exp)\n"
            "    if d.as_tuple().exponent < -exp:\n"
            "        raise ValueError(f\"too many decimal places for {currency}: {text!r}\")\n")],
    "B4": [("fx.py", "    if m.currency == to:\n        return m.minor  # type: ignore[return-value]\n", "")],
}


def make_variant(src: pathlib.Path, dest: pathlib.Path, keep: set[str], literal: bool = False) -> pathlib.Path:
    """把 tabsplit 複製到 dest，修掉 keep 以外的 bug。keep=set() 是 fixed；keep=set(BUGS) 是原版。
    literal=True 時，B2、B4 改用 LITERAL 的修法（另一種合法解讀）。"""
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", ".hypothesis"))
    pkg = dest / "src" / "tabsplit"
    for bug, edits in FIXES.items():
        if bug in keep:
            continue
        if literal and bug in LITERAL:
            edits = LITERAL[bug]
        for fname, old, new in edits:
            p = pkg / fname
            text = p.read_text()
            if old not in text:
                sys.exit(f"fixes.py: {bug} 的錨點不在 {fname}（tabsplit 被改過？）")
            p.write_text(text.replace(old, new, 1))
    return dest


# 答案表「重現」欄的輸入：(編號, 程式碼, 判斷「症狀出現」的 lambda)。程式碼的值一律轉成 repr 字串再比。
REPRO = {
    "B1": ("[s.minor for s in allocate(Money(1001,'USD'),[1,1,1])]", lambda r: r == "[335, 333, 333]"),
    "B2": ("str(parse_amount('12.345','USD'))", lambda r: r == "'12.34 USD'"),
    "B8": ("parse_amount('Infinity','USD')", lambda r: r == "OverflowError"),
    "B3": ("convert(Money(1,'USD'),'JPY',Decimal('150'))", lambda r: r == "Money(minor=1, currency='JPY')"),
    "B4": ("convert(Money(5,'USD'),'USD',Decimal(1))", lambda r: r == "5"),
    "B5": ("[t.minor for t in settle({'a':100,'b':-100,'c':50,'d':-50})]", lambda r: "0" in r.strip("[]").split(", ")),
    "B6": ("parse_line('alice paid 1 USD for alice, bob').weights", lambda r: "' bob'" in r),
    "B7": ("parse_line('alice paid 3 USD').weights", lambda r: r == "{'': 1}"),
}


def _eval(variant: pathlib.Path, code: str) -> str:
    """在變體上算一個運算式，回傳 repr 或例外名稱。用子行程，避免模組快取互相污染。"""
    import subprocess
    prog = (
        "from decimal import Decimal\n"
        "from tabsplit.allocate import allocate\nfrom tabsplit.money import Money, parse_amount\n"
        "from tabsplit.fx import convert\nfrom tabsplit.settle import settle\nfrom tabsplit.parse import parse_line\n"
        f"try:\n    print(repr({code}))\nexcept Exception as e:\n    print(type(e).__name__)\n"
    )
    return subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True,
                          env={"PYTHONPATH": str(variant / "src"), "PATH": "/usr/bin:/bin"}, check=True).stdout.strip()


def _repro(variant: pathlib.Path, bug: str) -> bool:
    """在變體上跑 bug 的重現輸入，回傳症狀是否出現。"""
    return REPRO[bug][1](_eval(variant, REPRO[bug][0]))


def check_fixes(src: pathlib.Path, work: pathlib.Path) -> None:
    """每個 bug：原版有症狀、fixed 沒有、only-Bk 有。印成一張表。"""
    orig = make_variant(src, work / "orig", set(BUGS))
    fixed = make_variant(src, work / "fixed", set())
    print("bug  原版  fixed  only-Bk   重現輸入")
    for bug in BUGS:
        only = make_variant(src, work / f"only-{bug}", {bug})
        row = [_repro(orig, bug), _repro(fixed, bug), _repro(only, bug)]
        ok = row == [True, False, True]
        print(f"{bug}   {'有' if row[0] else '無'}    {'有' if row[1] else '無'}     {'有' if row[2] else '無'}     "
              f"{REPRO[bug][0]}{'' if ok else '   <-- 修法有問題'}")
        if not ok:
            sys.exit(1)
    lit = make_variant(src, work / "lit", set(), literal=True)
    for bug in ("B2", "B3", "B4"):
        only = make_variant(src, work / f"lit-only-{bug}", {bug}, literal=True)
        if [_repro(lit, bug), _repro(only, bug)] != [False, True]:
            sys.exit(f"lit 版本的 {bug} 修法有問題")
    print("lit、lit-only-B2/B3/B4 的重現輸入也檢查過（lit 無症狀、lit-only-Bk 有）。")
    print("另一種合法解讀（lit）：")
    for code in ("parse_amount('1.000','EUR')", "parse_amount('1.00','EUR')",
                 "convert(Money(1,'EUR'),'EUR',Decimal('0.1'))", "convert(Money(5,'USD'),'USD',Decimal(1))"):
        print(f"  fixed: {_eval(fixed, code):<34} lit: {_eval(lit, code):<34} {code}")


if __name__ == "__main__":
    check_fixes(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
