"""練習 C：從乾淨的 tabsplit 產生「單一 bug」與「違反某條規格」的變體，用來量預言組合抓到什麼。

和 Ch 16 fixes.py 的差別：B2、B3、B8 的修法改成精確算術，Ch 31 找到的三個洞都補上
（超過 28 位有效數字的金額、超過 prec=100 的換匯、字面讀法遇到 NaN 丟 TypeError）。
B1、B4、B5、B6、B7 的修法直接沿用 fixes.py（Ch 31 沒有對它們提出反例）。

用法：
  python variants.py <tabsplit 目錄> <目的地> <變體名>      建一個變體（目的地必須不存在）
  python variants.py --list                                 列出所有變體
  python variants.py --check <tabsplit 目錄> <工作目錄>     驗修法本身：重現輸入 + Ch 31 的邊界輸入
變體：
  fixed        B1–B8 全修；歧義採「看數值」「同幣別忽略匯率」（和原實作的選擇一致）
  lit          全修；兩處歧義都照字面讀（"1.000" EUR 拒絕；同幣別也套匯率）
  only-Bk      只留 Bk（k = 1..8），其餘照 fixed 修
  alt-last、alt-rotate   fixed，但 allocate 的零頭換成另一種同樣符合 A1、A2 的給法（Ch 16 matrix.py）
  viol-<條款>  fixed，但刻意違反一條「原版本來就沒有 bug」的條款，用來確認該條款的 property 真的在檢查它
  orig         原版（B1–B8 都在）
  ch16         Ch 16 fixes.py 的全修版（Ch 31 的 28 位、prec=100 兩個洞還在；NaN 那個洞只在 LITERAL 讀法），延伸題用
"""

import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ch16"))
import fixes  # noqa: E402  Ch 16：B1、B4–B7 的修法與 make_variant
from matrix import ALT  # noqa: E402  Ch 16：兩種同樣合法的零頭給法

BUGS = ["B1", "B2", "B3", "B4", "B5", "B6", "B7", "B8"]

# ---------- money.parse_amount：B2、B8 共用一個函式，依旗標組出程式碼 ----------

MONEY_OLD = """    try:
        d = Decimal(text)
    except InvalidOperation:
        raise ValueError(f"not a number: {text!r}") from None
    exp = EXPONENT[currency]
    scaled = d * (10**exp)
    return Money(int(scaled), currency)
"""
EXP_LINE = 'EXPONENT: dict[str, int] = {"USD": 2, "EUR": 2, "JPY": 0, "KWD": 3}\n'
MAX_LINE = (EXP_LINE + "# 範圍限定（規格沒寫，我們加的）：最小單位的整數最多 4300 位。4300 是 Python 預設的\n"
            "# int<->str 轉換上限（sys.get_int_max_str_digits()），超過的 Money 連 str() 都印不出來。\n"
            "MAX_MINOR_DIGITS = 4300\n")


def money_block(b2: str, b8: str) -> str:
    """b2 ∈ {fix, lit, bug}；b8 ∈ {fix, bug}。全程整數運算，不經過 Decimal 的 context（沒有 28 位的捨入）。"""
    out = [
        "    try:",
        "        d = Decimal(text)",
        "    except InvalidOperation:",
        '        raise ValueError(f"not a number: {text!r}") from None',
        "    exp = EXPONENT[currency]",
        "    if not d.is_finite():",
    ]
    if b8 == "fix":     # B8：Infinity、NaN、sNaN 一律 ValueError
        out += ['        raise ValueError(f"not a finite number: {text!r}")']
    else:               # 留下 B8：非有限數照原版的路走（Infinity -> OverflowError、sNaN -> InvalidOperation）
        out += ["        return Money(int(d * (10**exp)), currency)"]
    out += ["    sign, digits, e = d.as_tuple()  # 例：-12.50 -> (1, (1, 2, 5, 0), -2)；這裡 e 一定是整數"]
    if b2 == "lit":     # 照字面讀：寫出來的小數位數超過就拒絕，"1.000" EUR 也拒絕
        out += ["    if e < -exp:",
                '        raise ValueError(f"too many decimal places for {currency}: {text!r}")']
    out += [
        "    if not any(digits):  # 0、-0、0.000：值為 0，不受位數上限影響",
        "        return Money(0, currency)",
        "    if d.adjusted() + exp >= MAX_MINOR_DIGITS:  # adjusted() = 最高位數字的十進位指數，不必真的算出整數",
        '        raise ValueError(f"amount too large: {text!r}")',
        "    n = len(digits)",
        "    while digits[n - 1] == 0:  # 去掉係數尾端的 0：1.000 -> 1（指數 -3 -> 0）",
        "        n -= 1",
        "        e += 1",
        "    shift = e + exp  # 換成最小單位要乘的 10 的次方",
    ]
    if b2 == "bug":     # 留下 B2：多餘的小數默默截掉（和原版 int() 一樣向零截斷，但沒有 28 位的問題）
        out += ["    if shift < 0:",
                "        n, shift = n + shift, 0",
                '    coeff = int("".join(map(str, digits[:n]))) if n > 0 else 0']
    else:               # 去掉尾端 0 之後 shift 還是負的，代表最後一位非零數字落在允許的位數之外
        out += ["    if shift < 0:",
                '        raise ValueError(f"too many decimal places for {currency}: {text!r}")',
                '    coeff = int("".join(map(str, digits[:n])))']
    out += ["    minor = coeff * 10**shift",
            "    return Money(-minor if sign else minor, currency)"]
    return "\n".join(out) + "\n"


# ---------- fx.convert：B3、B4 ----------

FX_IMPORT_OLD = "from decimal import Decimal\n"
FX_IMPORT_NEW = "from decimal import Decimal\nfrom fractions import Fraction\n"
FX_SAME_OLD = "    if m.currency == to:\n        return m.minor  # type: ignore[return-value]\n"
FX_CALC_OLD = "    value = m.minor * float(rate) * (10**shift)\n    return Money(int(value), to)\n"
FX_CALC_NEW = """    if not rate.is_finite():  # 規格沒寫；NaN／Infinity 的匯率我們選擇拒絕
        raise ValueError(f"rate must be finite: {rate}")
    # Fraction 是精確的有理數，沒有精度上限；round() 對 Fraction 是五成雙（ROUND_HALF_EVEN）
    exact = Fraction(m.minor) * Fraction(rate) * Fraction(10) ** shift
    return Money(round(exact), to)
"""


# ---------- 違反「原版本來就沒有 bug」的條款：每條一個，確認該條款的 property 不是空殼 ----------
# (檔案, 原文（套用 fixed 之後的文字）, 新文)
VIOLATIONS: dict[str, list[tuple[str, str, str]]] = {
    # A1：零頭多給一個人 -> 總和永遠多 1
    "A1": [("allocate.py", "    for i in order[:remainder]:\n", "    for i in order[:remainder + 1]:\n")],
    # A3：只有負數金額時零頭全給第一個人（正數照常）
    "A3": [("allocate.py", "    for i in order[:remainder]:\n        shares[i] += 1\n",
            "    if total.minor < 0:\n        shares[0] += remainder\n        order = []\n"
            "    for i in order[:remainder]:\n        shares[i] += 1\n")],
    # P1：負號遺失（-0.05 這類「整數部分是 0」的負數最常見，這裡乾脆全部遺失）
    "P1": [("money.py", "    return Money(-minor if sign else minor, currency)\n", "    return Money(minor, currency)\n")],
    # F1：四捨五入而不是五成雙（Ch 20 的 ref_convert_half_up 那種讀錯）
    "F1": [("fx.py", "    return Money(round(exact), to)\n",
            "    return Money(int(exact + Fraction(1, 2)) if exact >= 0 else -int(-exact + Fraction(1, 2)), to)\n")],
    # F2：匯率方向讀反（除以 rate）
    "F2": [("fx.py", "Fraction(m.minor) * Fraction(rate)", "Fraction(m.minor) / Fraction(rate)")],
    # S1：最後一筆轉帳弄丟（其餘條款仍成立）
    "S1": [("settle.py", "    return out\n", "    return out[:-1] if len(out) > 1 else out\n")],
    # S3：把第一筆拆成兩筆（每筆仍 > 0、轉完仍歸零，但筆數超過上限）
    "S3": [("settle.py", "    return out\n",
            "    if out and out[0].minor >= 2:\n"
            "        t = out[0]\n"
            "        out[:1] = [Transfer(t.src, t.dst, t.minor // 2), Transfer(t.src, t.dst, t.minor - t.minor // 2)]\n"
            "    return out\n")],
    # L1：三人以上時最後一個參與者被漏掉
    "L1": [("parse.py", '    for part in tail.split(","):\n',
            '    parts = tail.split(",")\n    for part in parts[:-1] if len(parts) >= 3 else parts:\n')],
    # L2：*N 權重被忽略
    "L2": [("parse.py", "(int(w) if w else 1)", "1")],
}


def _edit(path: pathlib.Path, old: str, new: str, tag: str) -> None:
    text = path.read_text()
    if old not in text:
        sys.exit(f"variants.py: {tag} 的錨點不在 {path.name}（tabsplit 被改過？）")
    path.write_text(text.replace(old, new, 1))


def build(src: pathlib.Path, dest: pathlib.Path, name: str) -> pathlib.Path:
    if dest.exists():
        sys.exit(f"variants.py: {dest} 已存在")
    if name == "orig":
        return fixes.make_variant(src, dest, set(fixes.BUGS))
    if name == "ch16":
        return fixes.make_variant(src, dest, set())
    lit = name == "lit"
    keep = {name.removeprefix("only-")} if name.startswith("only-") else set()
    if name not in variant_names():
        sys.exit(f"variants.py: 不認得變體 {name}")
    # B1、B5、B6、B7 用 fixes.py；B2、B3、B4、B8 在下面自己改
    dest = fixes.make_variant(src, dest, keep | {"B2", "B3", "B4", "B8"})
    pkg = dest / "src" / "tabsplit"
    b2 = "bug" if "B2" in keep else ("lit" if lit else "fix")
    b8 = "bug" if "B8" in keep else "fix"
    _edit(pkg / "money.py", EXP_LINE, MAX_LINE, "MAX")
    _edit(pkg / "money.py", MONEY_OLD, money_block(b2, b8), "B2/B8")
    _edit(pkg / "fx.py", FX_IMPORT_OLD, FX_IMPORT_NEW, "B3")
    if "B4" not in keep:
        _edit(pkg / "fx.py", FX_SAME_OLD, "" if lit else "    if m.currency == to:\n        return m\n", "B4")
    if "B3" not in keep:
        _edit(pkg / "fx.py", FX_CALC_OLD, FX_CALC_NEW, "B3")
    if name in ALT:
        _edit(pkg / "allocate.py", fixes.ALLOC_NEW, ALT[name], name)
    if name.startswith("viol-"):
        for fname, old, new in VIOLATIONS[name.removeprefix("viol-")]:
            _edit(pkg / fname, old, new, name)
    return dest


def variant_names() -> list[str]:
    return (["fixed", "lit"] + [f"only-{b}" for b in BUGS] + list(ALT)
            + [f"viol-{c}" for c in VIOLATIONS] + ["orig", "ch16"])


# ---------- 驗修法本身 ----------

# (歸屬, 說明, 程式碼, 判斷「輸出正確」的 lambda)。輸出是 repr 或例外名稱。
# 歸屬 = Bk：only-Bk 在這一列應該「壞」、其他 only-* 應該 ok；歸屬 = "-"：fixed、lit、所有 only-* 都應該 ok。
EDGE = 10**110 + 51   # /100 = 10^108 + 0.51：精確答案進位；先在 100 位捨掉尾巴的 51，就變成平手捨去
PROBES = [
    ("B1", "1001/[1,1,1]", "[s.minor for s in allocate(Money(1001,'USD'),[1,1,1])]",
     lambda r: sorted(eval(r)) == [333, 334, 334]),
    ("B2", "12.345 USD", "parse_amount('12.345','USD')", lambda r: r == "ValueError"),
    ("B2", "33 位（Ch 31）", "parse_amount('1.00000000000000000000000000000001','USD')", lambda r: r == "ValueError"),
    ("B3", "1 USD->JPY @150", "convert(Money(1,'USD'),'JPY',Decimal('150'))", lambda r: r == "Money(minor=2, currency='JPY')"),
    ("B3", ">100 位（Ch 31）", f"convert(Money({EDGE},'USD'),'JPY',Decimal(1)).minor", lambda r: r == str(10**108 + 1)),
    ("B4", "同幣別回傳 Money", "convert(Money(5,'USD'),'USD',Decimal(1))", lambda r: r == "Money(minor=5, currency='USD')"),
    ("B5", "0 元轉帳", "[t.minor for t in settle({'a':100,'b':-100,'c':50,'d':-50})]", lambda r: 0 not in eval(r)),
    ("B6", "' bob'", "parse_line('alice paid 1 USD for alice, bob').weights", lambda r: r == "{'alice': 1, 'bob': 1}"),
    ("B7", "缺 for", "parse_line('alice paid 3 USD')", lambda r: r == "ValueError"),
    ("B8", "Infinity", "parse_amount('Infinity','USD')", lambda r: r == "ValueError"),
    ("B8", "sNaN", "parse_amount('sNaN','USD')", lambda r: r == "ValueError"),
    ("-", "31 位照收（Ch 31）", "parse_amount('12345678901234567890123456789.01','USD').minor",
     lambda r: r == "1234567890123456789012345678901"),
    ("-", "NaN（Ch 31 字面）", "parse_amount('NaN','EUR')", lambda r: r == "ValueError"),
    ("-", "1E999999999（DoS）", "parse_amount('1E999999999','USD')", lambda r: r == "ValueError"),
]


def _eval(variant: pathlib.Path, code: str) -> str:
    prog = ("from decimal import Decimal\nfrom tabsplit.allocate import allocate\n"
            "from tabsplit.money import Money, parse_amount\nfrom tabsplit.fx import convert\n"
            "from tabsplit.settle import settle\nfrom tabsplit.parse import parse_line\n"
            f"try:\n    print(repr({code}))\nexcept Exception as e:\n    print(type(e).__name__)\n")
    r = subprocess.run([sys.executable, "-c", prog], capture_output=True, text=True, timeout=60,
                       env={"PYTHONPATH": str(variant / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
    return r.stdout.strip() or r.stderr.strip().splitlines()[-1]


def check(src: pathlib.Path, work: pathlib.Path) -> None:
    names = ["orig", "ch16", "fixed", "lit"] + [f"only-{b}" for b in BUGS]
    vs = {n: build(src, work / n, n) for n in names}
    short = {"orig": "orig", "ch16": "ch16", "fixed": "fixd", "lit": "lit", **{f"only-{b}": b for b in BUGS}}
    print(f"{'':<24}" + "".join(f"{short[n]:>5}" for n in names))
    bad = []
    for tag, label, code, ok in PROBES:
        row = []
        for n in names:
            try:
                good = ok(_eval(vs[n], code))
            except Exception:
                good = False
            row.append("ok" if good else "壞")
            should_be_bad = n == f"only-{tag}"
            if (n in ("fixed", "lit") or n.startswith("only-")) and good == should_be_bad:
                bad.append((label, n))
        print(f"{tag:<3}{label:<21}" + "".join(f"{c:>5}" for c in row))
    print("修法有問題：" + ", ".join(f"{a}@{b}" for a, b in bad) if bad else "fixed、lit 全部 ok；每個 only-Bk 只在自己那幾列壞")
    print("另一種合法讀法（兩處歧義）：")
    for code in ("parse_amount('1.000','EUR')", "convert(Money(1,'EUR'),'EUR',Decimal('0.1'))"):
        print(f"  fixed: {_eval(vs['fixed'], code):<34} lit: {_eval(vs['lit'], code):<34} {code}")
    if bad:
        sys.exit(1)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--list"]:
        print("\n".join(variant_names()))
    elif sys.argv[1:2] == ["--check"]:
        check(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3]))
    else:
        build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
