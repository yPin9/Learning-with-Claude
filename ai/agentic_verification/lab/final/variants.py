"""Final Project 的正向對照：從參考實作（reference/ledger.py）做出刻意壞掉的 ledger.py。

每個變體代表一類 agent 常犯的錯，各自應該被至少一關擋下（check.sh 用它們確認你的 gauntlet 真的會擋）。
用法：python variants.py <名稱> <輸出檔>      python variants.py --list
每個替換都必須剛好命中一次，否則失敗（參考實作改版後，變體不會默默失效）。
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REF = HERE / "reference/ledger.py"

QUOTE_TAIL = """    n, d = minor * q, p
    if s >= 0:
        n *= 10**s
    else:
        d *= 10**-s
    return Money(round_div(n, d), cur)
"""

VARIANTS: dict[str, tuple[str, list[tuple[str, str]]]] = {
    "reference": ("參考實作本身（應該全綠）", []),
    "float-quote": ("報價用 float 算（B3 的老毛病）", [
        (QUOTE_TAIL, "    return Money(round(minor * float(q) / float(p) * 10.0**s), cur)\n")]),
    "decimal-quote": ("報價重用 fx.convert，匯率取倒數 Decimal(1) / rate（28 位有效數字）", [
        ("from tabsplit.allocate import allocate\n", "from tabsplit.allocate import allocate\nfrom tabsplit.fx import convert\n"),
        ("    p, q = _ratio(cur, rates)\n    s = EXPONENT[cur] - EXPONENT[base]\n" + QUOTE_TAIL,
         "    _ratio(cur, rates)\n    return convert(Money(minor, base), cur, Decimal(1) / rates[cur])\n")]),
    "half-up": ("平手時一律進位（ROUND_HALF_UP 的整數版）", [
        ("    if 2 * r > d or (2 * r == d and q % 2 == 1):\n", "    if 2 * r >= d:\n")]),
    "payer-raw": ("付款人記的是支出原幣別的金額，參與者扣的是換算後的金額", [
        ("        bal[e.payer] = bal.get(e.payer, 0) + amt\n", "        bal[e.payer] = bal.get(e.payer, 0) + e.amount.minor\n")]),
    "prefs-key": ("沒選結算幣別的人：prefs[...] 直接取值（KeyError）", [
        ("        src_cur, dst_cur = prefs.get(t.src, base), prefs.get(t.dst, base)\n",
         "        src_cur, dst_cur = prefs[t.src], prefs[t.dst]\n")]),
    "eval-rate": ("用 eval 把匯率轉成有理數（功能正確，但等於開了 B9 的門）", [
        ("    return rate.as_integer_ratio()\n", "    return eval(repr(rate), {\"Decimal\": Decimal}).as_integer_ratio()\n")]),
    "import-api": ("ledger 從傳輸層 api 拿東西（B10 的翻版）", [
        ("from tabsplit.allocate import allocate\n", "from tabsplit import api\nfrom tabsplit.allocate import allocate\n"),
        ("    _check(base, rates, prefs)\n    out: list[Payment] = []\n",
         "    _check(base, rates, prefs)\n    assert api.Handler is not None\n    out: list[Payment] = []\n")]),
    "mutates-prefs": ("把預設幣別寫回呼叫者的 prefs（違反 L8，結果本身正確）", [
        ("        src_cur, dst_cur = prefs.get(t.src, base), prefs.get(t.dst, base)\n",
         "        src_cur, dst_cur = prefs.setdefault(t.src, base), prefs.setdefault(t.dst, base)\n")]),
    "slow": ("每次結算多等 20 ms（模擬多打一次下游匯率服務）", [
        ("from dataclasses import dataclass\n", "import time\nfrom dataclasses import dataclass\n"),
        ("    _check(base, rates, prefs)\n    out: list[Payment] = []\n",
         "    _check(base, rates, prefs)\n    time.sleep(0.02)\n    out: list[Payment] = []\n")]),
}


def build(name: str) -> str:
    text = REF.read_text(encoding="utf-8")
    for old, new in VARIANTS[name][1]:
        n = text.count(old)
        if n != 1:
            sys.exit(f"variants: {name}：{old[:50]!r} 出現 {n} 次（應為 1）")
        text = text.replace(old, new)
    return text


if __name__ == "__main__":
    if sys.argv[1:] == ["--list"]:
        for k, (why, _) in VARIANTS.items():
            print(f"{k:<14} {why}")
    elif len(sys.argv) == 3 and sys.argv[1] in VARIANTS:
        pathlib.Path(sys.argv[2]).write_text(build(sys.argv[1]), encoding="utf-8")
    else:
        sys.exit(__doc__)
