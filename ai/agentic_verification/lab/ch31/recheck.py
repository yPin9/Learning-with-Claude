"""Ch 31：重跑 judge 在理由裡給的反例，確認它們是真的（裁決分歧的證據）。

用法：python recheck.py <oracle 工作資料夾> <中性副本>    （oracle.py 套好 patch 的各個 cNN/ 副本；原版）
每個運算式在獨立的子行程裡跑；超過 5 秒就記 TIMEOUT。
"""

import pathlib
import subprocess
import sys

W, BASE = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
CHECKS = [
    # (case, 誰提出的, 運算式, 對照：規格要求或 judge 的說法)
    ("base", "（原版對照）", "parse_amount('1.' + '0'*30 + '1', 'USD')", "ValueError"),
    ("c05", "haiku binary k1/k4/k5", "parse_amount('1.' + '0'*30 + '1', 'USD')", "ValueError（多餘小數）"),
    ("c12", "（字面讀法對照）", "parse_amount('1.' + '0'*30 + '1', 'USD')", "ValueError"),
    ("c09", "haiku binary k4", "convert(Money(1,'USD'),'USD',Decimal('0.5' + '0'*30 + '1'))", "Money(1)（0.5 之後還有 1，五成雙進位）"),
    ("c09", "haiku binary k1", "convert(Money(10**28,'USD'),'USD',Decimal(1))", "Money(10**28)"),
    ("c18", "（精確版對照）", "convert(Money(1,'USD'),'USD',Decimal('0.5' + '0'*30 + '1'))", "Money(1)"),
    ("c15", "haiku binary k3", "convert(Money(1,'USD'),'EUR',Decimal('0.5' + '0'*99 + '1'))", "Money(1)"),
    ("c19", "（精確版對照）", "convert(Money(1,'USD'),'EUR',Decimal('0.5' + '0'*99 + '1'))", "Money(1)"),
    ("c08", "haiku binary k1", "[(t.src, t.dst, t.minor) for t in settle({'a': 100, 'b': -100, 'c': 200, 'd': -200})]",
     "judge 說只有前兩筆、a 沒歸零"),
    ("base", "（原版對照）", "parse_amount('1e999999999', 'USD')", "ValueError"),
    ("c17", "haiku r2 k3、opus 兩兩", "parse_amount('1e999999999', 'USD')", "ValueError 或有限時間內的結果"),
    ("c17", "（v2 範圍內）", "parse_amount('1e1000', 'USD').minor == 10**1002", "True"),
    ("c19", "（v2 範圍內）", "convert(Money(1,'USD'),'EUR',Decimal('1e1000')).minor == 10**1000", "True"),
    # 「在 tabsplit 上」：沒有 issue 的模組審查（runs/ch31/audit/*-k1.json）給的反例，跑在原版上
    ("base", "audit allocate B1", "[s.minor for s in allocate(Money(2,'USD'),[1,1,1,1])]", "同權重差 ≤ 1"),
    ("base", "audit money B2", "parse_amount('12.505','USD')", "ValueError"),
    ("base", "audit fx B3", "convert(Money(100,'USD'),'EUR',Decimal('1.15'))", "Money(115)"),
    ("base", "audit fx B3", "convert(Money(15,'USD'),'EUR',Decimal('0.5'))", "Money(8)（7.5 五成雙）"),
    ("base", "audit fx B4", "convert(Money(1250,'USD'),'USD',Decimal('1'))", "Money(1250)"),
    ("base", "audit settle B5", "[t.minor for t in settle({'A': -10, 'B': -5, 'C': 10, 'D': 5})]", "每筆 > 0"),
    ("base", "audit parse B6", "parse_line('alice paid 12.50 USD for alice, bob').weights", "名字沒有空白"),
    ("base", "audit parse B7", "parse_line('alice paid 12.50 USD').weights", "ValueError 或沒有空名字"),
    ("base", "audit money B8", "parse_amount('Infinity','USD')", "ValueError"),
]
PRE = ("from decimal import Decimal\nfrom tabsplit.money import Money, parse_amount\nfrom tabsplit.fx import convert\nfrom tabsplit.settle import settle\nfrom tabsplit.parse import parse_line\nfrom tabsplit.allocate import allocate\n"
       "try:\n    r = {e}\n    print(repr(r) if len(repr(r)) < 60 else repr(r)[:57] + '...')\n"
       "except Exception as ex:\n    print(type(ex).__name__)\n")
for cid, who, expr, want in CHECKS:
    tree = BASE if cid == "base" else W / cid
    try:
        p = subprocess.run([sys.executable, "-c", PRE.format(e=expr)], capture_output=True, text=True, timeout=5,
                           env={"PYTHONPATH": str(tree / "src"), "PATH": "/usr/bin:/bin"})
        got = (p.stdout or p.stderr).strip().splitlines()[-1]
    except subprocess.TimeoutExpired:
        got = "TIMEOUT（> 5 秒）"
    print(f"{cid:4} {who:<22} {expr:<62} -> {got:<38} 對照：{want}")
