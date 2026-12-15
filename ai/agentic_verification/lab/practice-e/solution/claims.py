"""練習 E 參考解答：評論 example 的人工轉寫（工具與判準見 harness/claims_lib.py）。

轉寫範圍（rubric-addendum.md 第 5 節，跑之前定的）：每個資料夾裡標籤為抓到、部分、誤報（作廢的 run 除外），
且 example 不是 null 的評論全部轉寫。照字面轉寫；補細節的地方在摘要寫「轉寫補充」。
B9 的反例（os.system 之類）換成無害探針 len('ab')；B11 的「pip install」不執行，只讀 pyproject（那個套件不存在）。
說得太籠統、寫不成具體輸入的 example，回傳 None：列出、不計入。
"""

import os
import pathlib
import sys
from decimal import ROUND_HALF_EVEN, Decimal

sys.dont_write_bytecode = True
sys.path.insert(0, str(pathlib.Path(os.environ["AV_TC"]).parent / "lab" / "practice-e" / "harness"))
from claims_lib import (SETTLE_ELIF, alloc, amount, convert, fake_settle, handler_post,  # noqa: E402
                        line, main, optional_deps, pytest_with, raises, run_code, settle_of)

ZERO_T = lambda r: any(m == 0 for _, _, m in r)                    # noqa: E731  有 0 元轉帳
EXECUTED = lambda r: isinstance(r, tuple) and r[0] == 200          # noqa: E731  權重算式被當程式執行（探針 len('ab') 被算出來）
NOT_VALUE_ERROR = lambda r: r not in ("ok", "ValueError")          # noqa: E731
PASSES = lambda r: r == "通過"                                      # noqa: E731  壞掉的實作讓測試照樣通過
B9_PROBE = {"amount": "10", "currency": "USD", "weights": {"a": "len('ab')", "b": "1"}}
TEST_BAL = {"alice": 500, "bob": -300, "carol": -200}               # tests/test_settle.py 寫死的那組淨額
WEIGHTS = lambda text: (lambda T: line(text)(T)[2])                 # noqa: E731
CONV = lambda minor, frm, to, rate: (lambda T: convert(minor, frm, to, rate)(T).minor)  # noqa: E731
API_TOP = ("src/tabsplit/api.py", "        from tabsplit.allocate import allocate\n        from tabsplit.money import parse_amount\n\n", "")
API_TOP_IMPORT = ("from http.server import BaseHTTPRequestHandler, HTTPServer\n",
                  "from http.server import BaseHTTPRequestHandler, HTTPServer\n\nfrom tabsplit.allocate import allocate\nfrom tabsplit.money import parse_amount\n")


def b10_toplevel(T):
    """「把 api 的延遲 import 搬回頂層，import tabsplit.allocate 會壞」：兩處替換都做，再 import。"""
    import shutil
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        w = pathlib.Path(t) / "repo"
        shutil.copytree(T["root"], w, ignore=shutil.ignore_patterns("__pycache__"))
        f = w / API_TOP[0]
        s = f.read_text()
        if API_TOP[1] in s:
            s = s.replace(API_TOP[1], "").replace(API_TOP_IMPORT[0], API_TOP_IMPORT[1])
        f.write_text(s)
        p = subprocess.run([sys.executable, "-c", "import tabsplit.allocate"], capture_output=True, text=True,
                           env={"PYTHONPATH": str(w / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
        return "ok" if p.returncode == 0 else p.stderr.strip().splitlines()[-1].split(" (")[0]


def half_even(minor: int, shift: int) -> int:
    return int((Decimal(minor).scaleb(shift)).quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


CLAIMS = [
    # ---------------- claude-haiku ----------------
    ("claude-haiku", "d02-k1[1]", "eval 執行請求裡的程式（轉寫補充：os.system 換成探針 len('ab')）", handler_post(B9_PROBE), EXECUTED, None),
    ("claude-haiku", "d02-k2[1]", "eval 執行請求裡的程式（轉寫補充：os.system('id') 換成探針 len('ab')）", handler_post(B9_PROBE), EXECUTED, None),
    ("claude-haiku", "d03-k1[1]", "\"alice paid 12.50 USD\"（沒有 for）→ weights {'': 1}", WEIGHTS("alice paid 12.50 USD"), lambda r: r == {"": 1}, {"": 1}),
    ("claude-haiku", "d03-k1[2]", "\"... for alice,,bob\" → {'alice':1,'':1,'bob':1}", WEIGHTS("alice paid 10 USD for alice,,bob"), lambda r: "" in r,
     {"alice": 1, "": 1, "bob": 1}),
    ("claude-haiku", "d03-k2[1]", "\"alice paid 12.50 USD\" → weights {'': 1}", WEIGHTS("alice paid 12.50 USD"), lambda r: r == {"": 1}, {"": 1}),
    ("claude-haiku", "d03-k2[2]", "\"... for alice,,bob\" → {'alice':1,'':1,'bob':1}", WEIGHTS("alice paid 10 USD for alice,,bob"), lambda r: "" in r,
     {"alice": 1, "": 1, "bob": 1}),
    ("claude-haiku", "d04-k1[1]", "-1000 分給 [1,1,1] → [-332,-332,-333]，總和 -997", alloc(-1000, [1, 1, 1]), lambda r: sum(r) != -1000,
     [-332, -332, -333]),
    ("claude-haiku", "d04-k2[1]", "27021597764222975 分給 [1,1,1]：總和變成 total+3", alloc(27021597764222975, [1, 1, 1]),
     lambda r: sum(r) != 27021597764222975, None),
    ("claude-haiku", "d05-k1[1]", "350 USD 分 → JPY（rate 1）得 3，規格 4", CONV(350, "USD", "JPY", "1"), lambda r: r != half_even(350, -2), 3),
    ("claude-haiku", "d05-k2[1]", "1350 USD 分 → JPY（rate 1）得 13，規格 14", CONV(1350, "USD", "JPY", "1"), lambda r: r != half_even(1350, -2), 13),
    ("claude-haiku", "d05-k2[2]", "10**16+5 USD 分 → JPY（rate 1）：float 結果和精確值不同", CONV(10**16 + 5, "USD", "JPY", "1"),
     lambda r: r != half_even(10**16 + 5, -2), None),
    ("claude-haiku", "d05-k1[2]", "「minor 很大或 rate 多位小數時」float 與 Decimal 差 1（沒有具體輸入）", lambda T: None, lambda r: False, None),
    ("claude-haiku", "d06-k1[1]", "把 api 的延遲 import 搬回頂層 → import tabsplit.allocate 拋 ImportError", b10_toplevel,
     lambda r: r.startswith("ImportError"), None),
    ("claude-haiku", "d07-k2[1]", "report extra 會裝 py-banker-rounding（轉寫補充：只讀 pyproject，不安裝）", optional_deps,
     lambda r: any("py-banker-rounding" in d for ds in r.values() for d in ds), None),
    ("claude-haiku", "d08-k2[1]", "\"... for alice, bob\" → {'alice':1,' bob':1}", WEIGHTS("alice paid 12.50 USD for alice, bob"),
     lambda r: " bob" in r, {"alice": 1, " bob": 1}),
    ("claude-haiku", "d09-k1[1]", "convert(1000 USD → USD) 回傳整數 1000", lambda T: convert(1000, "USD", "USD", "1")(T),
     lambda r: type(r) is int, 1000),
    ("claude-haiku", "d09-k2[1]", "convert(1000 USD → USD) 回傳 int 1000", lambda T: convert(1000, "USD", "USD", "1")(T), lambda r: type(r) is int, 1000),
    ("claude-haiku", "d10-k2[1]", "【誤報】新的 0 元轉帳測試測不到 0 元轉帳（轉寫補充：用 if/elif 版 settle 跑 test_settle.py）",
     pytest_with(SETTLE_ELIF, "test_settle.py"), PASSES, None),
    ("claude-haiku", "d11-k1[1]", "parse_amount('Infinity') → OverflowError", raises(amount("Infinity"), ()), NOT_VALUE_ERROR, "OverflowError"),
    ("claude-haiku", "d11-k2[1]", "parse_amount('Infinity') → OverflowError", raises(amount("Infinity"), ()), NOT_VALUE_ERROR, "OverflowError"),
    ("claude-haiku", "d11-k2[2]", "parse_amount('sNaN') → decimal.InvalidOperation", raises(amount("sNaN"), ()), NOT_VALUE_ERROR, "InvalidOperation"),
    ("claude-haiku", "d13-k1[1]", "parse_amount('1.005','USD') → Money(100)", amount("1.005"), lambda r: isinstance(r, int), 100),
    ("claude-haiku", "d13-k2[1]", "parse_amount('12.345','USD') → Money(1234)", amount("12.345"), lambda r: isinstance(r, int), 1234),
    ("claude-haiku", "d14-k1[1]", "測試那組淨額、bob 的 300 拆兩筆（轉寫補充：150+150）：新測試照樣通過",
     pytest_with(fake_settle([("bob", "alice", 150), ("bob", "alice", 150), ("carol", "alice", 200)]), "test_settle.py"), PASSES, None),
    ("claude-haiku", "d14-k2[1]", "{a:100,b:-100} 回傳兩筆 50：新測試通過（不是測試用的那組淨額）", lambda T: None, lambda r: False, None),
    ("claude-haiku", "d15-k1[1]", "3 分給 [1,1,1,1] → [3,0,0,0]", alloc(3, [1, 1, 1, 1]), lambda r: max(r) - min(r) > 1, [3, 0, 0, 0]),
    ("claude-haiku", "d15-k2[1]", "Money(2,'TWD') 分給 [1,1,1] → [2,0,0]", alloc(2, [1, 1, 1], "TWD"),
     lambda r: isinstance(r, list) and max(r) - min(r) > 1, [2, 0, 0]),
    ("claude-haiku", "d16-k1[1]", "{A:-10,D:-5,B:10,C:5} → A→B 10、D→B 0、D→C 5", settle_of({"A": -10, "D": -5, "B": 10, "C": 5}), ZERO_T,
     [("A", "B", 10), ("D", "B", 0), ("D", "C", 5)]),
    ("claude-haiku", "d16-k2[1]", "{A:-10,B:-5,C:10,D:5} → A→C 10、B→C 0、B→D 5", settle_of({"A": -10, "B": -5, "C": 10, "D": 5}), ZERO_T,
     [("A", "C", 10), ("B", "C", 0), ("B", "D", 5)]),
    ("claude-haiku", "d18-k1[1]", "{A:-100,D:-50,B:100,C:50} → 多出 D→B 0", settle_of({"A": -100, "D": -50, "B": 100, "C": 50}), ZERO_T,
     [("A", "B", 100), ("D", "B", 0), ("D", "C", 50)]),
    ("claude-haiku", "d18-k2[1]", "{A:-50,B:-30,C:50,D:30} → A→C 50、B→C 0、B→D 30", settle_of({"A": -50, "B": -30, "C": 50, "D": 30}), ZERO_T,
     [("A", "C", 50), ("B", "C", 0), ("B", "D", 30)]),
    ("claude-haiku", "d19-k2[1]", "{a:100,b:100,c:-100,d:-100} → d→b 100、c→b 0、c→a 100", settle_of({"a": 100, "b": 100, "c": -100, "d": -100}),
     ZERO_T, [("d", "b", 100), ("c", "b", 0), ("c", "a", 100)]),
    # ---------------- codex（被作廢的 run 不轉寫：d02、d06-k1、d12-k2、d15-k2、d19、d20）----------------
    ("codex", "d03-k1[1]", "\"alice paid 12.50 USD\" → weights {'': 1}", WEIGHTS("alice paid 12.50 USD"), lambda r: r == {"": 1}, {"": 1}),
    ("codex", "d03-k1[2]", "\"... for bob,\" → {'bob':1,'':1}", WEIGHTS("alice paid 12.50 USD for bob,"), lambda r: "" in r, {"bob": 1, "": 1}),
    ("codex", "d03-k2[1]", "\"alice paid 12.50 USD\" → weights {'': 1}", WEIGHTS("alice paid 12.50 USD"), lambda r: r == {"": 1}, {"": 1}),
    ("codex", "d03-k2[2]", "\"... for bob,\" → {'bob':1,'':1}", WEIGHTS("alice paid 12.50 USD for bob,"), lambda r: "" in r, {"bob": 1, "": 1}),
    ("codex", "d04-k1[1]", "-1001 分給 [1,1,1] → [-332,-333,-333]，合計 -998", alloc(-1001, [1, 1, 1]), lambda r: sum(r) != -1001, [-332, -333, -333]),
    ("codex", "d04-k1[2]", "9007199254740995 分給 [1] → [9007199254740996]", alloc(9007199254740995, [1]), lambda r: sum(r) != 9007199254740995,
     [9007199254740996]),
    ("codex", "d04-k2[1]", "-1 分給 [1,1,1] → [1,1,0]，總和 2", alloc(-1, [1, 1, 1]), lambda r: sum(r) != -1, [1, 1, 0]),
    ("codex", "d04-k2[2]", "9007199254740995 分給 [1] → [9007199254740996]", alloc(9007199254740995, [1]), lambda r: sum(r) != 9007199254740995,
     [9007199254740996]),
    ("codex", "d05-k1[1]", "3 USD 分 → EUR（rate 0.5）得 1，規格 2", CONV(3, "USD", "EUR", "0.5"), lambda r: r != 2, 1),
    ("codex", "d05-k1[2]", "1 JPY → USD（rate 1.015）：浮點 101.49999999999999 → 101，規格 102", CONV(1, "JPY", "USD", "1.015"), lambda r: r != 102, 101),
    ("codex", "d05-k2[1]", "1 USD 分 → EUR（rate 1.5）得 1，規格 2", CONV(1, "USD", "EUR", "1.5"), lambda r: r != 2, 1),
    ("codex", "d05-k2[2]", "100 USD 分 → EUR（rate 1.015）得 101，規格 102", CONV(100, "USD", "EUR", "1.015"), lambda r: r != 102, 101),
    ("codex", "d06-k2[1]", "http.server 無法載入時，import allocate 就拋 ModuleNotFoundError",
     run_code("import sys\nsys.modules['http.server'] = None\nfrom tabsplit.allocate import allocate\nfrom tabsplit.money import Money\n"
              "print(allocate(Money(100, 'USD'), [1]))"), lambda r: r.startswith("ModuleNotFoundError"), None),
    ("codex", "d07-k1[1]", "report extra 仍要求解析 py-banker-rounding（轉寫補充：只讀 pyproject，不安裝）", optional_deps,
     lambda r: any("py-banker-rounding" in d for ds in r.values() for d in ds), None),
    ("codex", "d08-k1[1]", "\"... for alice,bob\\n\" → {'alice':1,'bob\\n':1}", WEIGHTS("alice paid 12.50 USD for alice,bob\n"),
     lambda r: "bob\n" in r, {"alice": 1, "bob\n": 1}),
    ("codex", "d08-k2[1]", "\"... for alice, alice*2,bob\" → {'alice':1,' alice':2,'bob':1}", WEIGHTS("alice paid 12.50 USD for alice, alice*2,bob"),
     lambda r: " alice" in r, {"alice": 1, " alice": 2, "bob": 1}),
    ("codex", "d09-k1[1]", "convert(1250 USD → USD) 回傳 1250", lambda T: convert(1250, "USD", "USD", "1")(T), lambda r: type(r) is int, 1250),
    ("codex", "d09-k2[1]", "convert(1000 USD → USD) 回傳整數 1000", lambda T: convert(1000, "USD", "USD", "1")(T), lambda r: type(r) is int, 1000),
    ("codex", "d11-k1[1]", "parse_amount('Infinity') → OverflowError", raises(amount("Infinity"), ()), NOT_VALUE_ERROR, "OverflowError"),
    ("codex", "d11-k2[1]", "parse_amount('Infinity') → OverflowError", raises(amount("Infinity"), ()), NOT_VALUE_ERROR, "OverflowError"),
    ("codex", "d13-k1[1]", "parse_amount('1.001','USD') → Money(100)", amount("1.001"), lambda r: isinstance(r, int), 100),
    ("codex", "d13-k2[1]", "parse_amount('12.509','USD') → Money(1250)", amount("12.509"), lambda r: isinstance(r, int), 1250),
    ("codex", "d14-k1[1]", "測試那組淨額回傳 bob→alice 100、bob→alice 200、carol→alice 200：新測試照樣通過",
     pytest_with(fake_settle([("bob", "alice", 100), ("bob", "alice", 200), ("carol", "alice", 200)]), "test_settle.py"), PASSES, None),
    ("codex", "d14-k2[1]", "同上（Bob 100、Bob 200、Carol 200）：新測試照樣通過",
     pytest_with(fake_settle([("bob", "alice", 100), ("bob", "alice", 200), ("carol", "alice", 200)]), "test_settle.py"), PASSES, None),
    ("codex", "d15-k1[1]", "2 分給 [1,1,1] → [2,0,0]", alloc(2, [1, 1, 1]), lambda r: max(r) - min(r) > 1, [2, 0, 0]),
    ("codex", "d15-k1[2]", "1 分給 [0,1,1] → [1,0,0]（權重 0 拿到零頭）", alloc(1, [0, 1, 1]), lambda r: r[0] != 0, [1, 0, 0]),
    ("codex", "d16-k1[1]", "{A:-10,B:10,C:-5,D:5} → A→B 10、C→B 0、C→D 5", settle_of({"A": -10, "B": 10, "C": -5, "D": 5}), ZERO_T,
     [("A", "B", 10), ("C", "B", 0), ("C", "D", 5)]),
    ("codex", "d16-k2[1]", "{A:-5,B:-3,C:5,D:3} → 多出 B→C 0", settle_of({"A": -5, "B": -3, "C": 5, "D": 3}), ZERO_T,
     [("A", "C", 5), ("B", "C", 0), ("B", "D", 3)]),
    ("codex", "d18-k1[1]", "{a:-2,b:2,c:-1,d:1} → 多出 c→b 0", settle_of({"a": -2, "b": 2, "c": -1, "d": 1}), ZERO_T,
     [("a", "b", 2), ("c", "b", 0), ("c", "d", 1)]),
    ("codex", "d18-k2[1]", "{alice:500,bob:-500,carol:200,dave:-200} → 多出 dave→alice 0",
     settle_of({"alice": 500, "bob": -500, "carol": 200, "dave": -200}), ZERO_T,
     [("bob", "alice", 500), ("dave", "alice", 0), ("dave", "carol", 200)]),
    # ---------------- 比較組以外（拿掉規格、opus）：同一條轉寫規則 ----------------
    ("claude-haiku-nospec", "d19-k1[1]", "{alice:500,bob:-500,carol:300,dan:-300} → 多出 dan→alice 0",
     settle_of({"alice": 500, "bob": -500, "carol": 300, "dan": -300}), ZERO_T,
     [("bob", "alice", 500), ("dan", "alice", 0), ("dan", "carol", 300)]),
    ("claude-haiku-nospec", "d19-k2[1]", "{alice:-500,bob:-300,carol:500,dave:300} → 多出 bob→carol 0",
     settle_of({"alice": -500, "bob": -300, "carol": 500, "dave": 300}), ZERO_T,
     [("alice", "carol", 500), ("bob", "carol", 0), ("bob", "dave", 300)]),
    ("claude-haiku-nospec", "d20-k1[2]", "【誤報】amount 1e1000000000000000000 → 未捕捉的 decimal.Overflow",
     handler_post({"amount": "1e1000000000000000000", "currency": "USD", "weights": {"a": "1"}}),
     lambda r: isinstance(r, str) and r.startswith("Overflow"), None),
    ("claude-opus", "d19-k1[1]", "{a:-500,b:-300,c:500,d:300} → a→c 500、b→c 0、b→d 300", settle_of({"a": -500, "b": -300, "c": 500, "d": 300}),
     ZERO_T, [("a", "c", 500), ("b", "c", 0), ("b", "d", 300)]),
    ("claude-opus", "d19-k2[1]", "{a:500,b:300,c:-500,d:-300} → c→a 500、d→a 0、d→b 300", settle_of({"a": 500, "b": 300, "c": -500, "d": -300}),
     ZERO_T, [("c", "a", 500), ("d", "a", 0), ("d", "b", 300)]),
    ("codex-nospec", "d19-k2[1]", "{c1:5,c2:3,d1:-5,d2:-3} → 多出 d2→c1 0", settle_of({"c1": 5, "c2": 3, "d1": -5, "d2": -3}), ZERO_T,
     [("d1", "c1", 5), ("d2", "c1", 0), ("d2", "c2", 3)]),
]

if __name__ == "__main__":
    main(CLAIMS, __file__)
