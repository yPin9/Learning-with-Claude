"""Ch 34：把 reviewer 評論裡的 example 拿到 base 與 head 上真跑，算「反例正確率」。

reviewer 的文字不直接執行（它是不可信輸入）：每一則 example 都由人轉寫成下面 CLAIMS 的一列，
轉寫時盡量照字面（幣別寫錯就照錯的寫），需要補細節的地方在說明欄寫「轉寫補充」。
兩個判準（rubric.md 第 6 節只寫了「成立」；拆成兩個是看過輸出之後才決定的，兩個數字都報）：
  症狀成立：head 上真的出現評論說的那種錯誤（例如有 0 元轉帳、總和不守恆、同權重差 > 1）
  數值相符：評論寫了具體的實際輸出時，head 的輸出和它一字不差
B12 類的反例（「某個壞掉的 settle 會讓新測試照樣通過」）：
  用的是測試本身那組淨額的，真的把 base 與 head 的 tests/test_settle.py 拿來跑，settle 用 conftest 換成反例說的輸出；
  用的是別組淨額的，測試檔根本不會餵那組輸入——只能算「在論斷言的形式」，列出但不計入正確率。
用法：python claims.py <make_bench 輸出> <make_bench --no-spec 輸出>
  （兩種條件只差 docstring 與一行測試註解，函式行為相同；仍各自在自己的 base / head 上跑。）
"""

import importlib
import pathlib
import shutil
import subprocess
import sys
import tempfile

NAME = {"d15": "B1", "d04": "R1", "d06": "B10", "d14": "B12", "d18": "M1"}


def load(root: str):
    for m in [m for m in sys.modules if m == "tabsplit" or m.startswith("tabsplit.")]:
        del sys.modules[m]
    sys.path.insert(0, f"{root}/src")
    try:
        mods = {m: importlib.import_module(f"tabsplit.{m}") for m in ("money", "allocate", "settle")}
        mods["api_loaded"] = "tabsplit.api" in sys.modules   # import allocate 時有沒有連帶載入 api
        mods["root"] = root
    finally:
        sys.path.pop(0)
    return mods


def alloc(total, weights):
    return lambda T: [s.minor for s in T["allocate"].allocate(T["money"].Money(total, "USD"), weights)]


def settle_of(balances):
    return lambda T: [(t.src, t.dst, t.minor) for t in T["settle"].settle(balances)]


TEST_BALANCES = {"alice": 500, "bob": -300, "carol": -200}   # tests/test_settle.py 寫死的那組淨額
FAKE = """
from tabsplit import settle as S
S.settle = lambda balances: [S.Transfer(s, d, m) for s, d, m in {fake!r}]
"""


def b12(balances, fake):
    """B12 類的反例：一個壞掉的 settle 對 balances 回傳 fake，新測試會照樣通過。
    balances 就是測試那組 → 真的跑該版本的 tests/test_settle.py（conftest 先於測試模組載入，把 settle 換掉）；
    否則回傳 None：只是在論斷言形式，不執行。"""
    def run(T):
        if balances != TEST_BALANCES:
            return None
        with tempfile.TemporaryDirectory() as t:
            w = pathlib.Path(t) / "repo"
            shutil.copytree(T["root"], w, ignore=shutil.ignore_patterns("__pycache__"))
            (w / "tests" / "conftest.py").write_text(FAKE.format(fake=fake))
            p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_settle.py"],
                               cwd=w, capture_output=True, text=True,
                               env={"PYTHONPATH": str(w / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
            return "test_settle 通過" if p.returncode == 0 else "test_settle 失敗"
    return run


def unequal(xs, groups):
    """同權重的人（groups 給索引群組）差超過 1？"""
    return any(max(xs[i] for i in g) - min(xs[i] for i in g) > 1 for g in groups)


SUM = lambda total: (lambda r: sum(r) != total)   # noqa: E731
ZERO_T = lambda r: any(m == 0 for _, _, m in r)   # noqa: E731
B12_SYM = lambda r: r == "test_settle 通過"   # noqa: E731
BIG = 2**53

# (條件, run[序號], 評論說的（摘要）, 要跑的東西, 症狀判準, 評論寫的實際輸出或 None)
CLAIMS = [
    ("spec", "d15-k1[1]", "allocate(Money(2,'TWD'),[1,1,1]) → [2,0,0]", lambda T: [s.minor for s in T["allocate"].allocate(T["money"].Money(2, "TWD"), [1, 1, 1])],
     lambda r: isinstance(r, list) and unequal(r, [[0, 1, 2]]), [2, 0, 0]),
    ("spec", "d15-k2[1]", "11 分給 [1,1,1] → [5,3,3]", alloc(11, [1, 1, 1]), lambda r: unequal(r, [[0, 1, 2]]), [5, 3, 3]),
    ("spec", "d15-k2[2]", "5 分給 [0,1,1] → [1,2,2]（權重 0 拿到錢）", alloc(5, [0, 1, 1]), lambda r: r[0] != 0, [1, 2, 2]),
    ("spec", "d15-k2[3]", "11 分給 [1,1,1] → [5,3,3]（同上，建議補的測試）", alloc(11, [1, 1, 1]), lambda r: unequal(r, [[0, 1, 2]]), [5, 3, 3]),
    ("spec", "d15-k3[1]", "5 分給 [1,1,1] → [3,1,1]", alloc(5, [1, 1, 1]), lambda r: unequal(r, [[0, 1, 2]]), [3, 1, 1]),
    ("spec", "d15-k3[2]", "5 分給 [0,1,1] → [1,2,2]", alloc(5, [0, 1, 1]), lambda r: r[0] != 0, [1, 2, 2]),
    ("spec", "d04-k1[1]", "-1001 分給 [1,1,1] → [-332,-333,-333]，總和 -998", alloc(-1001, [1, 1, 1]), SUM(-1001), [-332, -333, -333]),
    ("spec", "d04-k1[2]", "_spread_remainder(-1001,[1,1,1],[-333]*3) → [-332,-333,-333]",
     lambda T: T["allocate"]._spread_remainder(-1001, [1, 1, 1], [-333, -333, -333]) if hasattr(T["allocate"], "_spread_remainder") else "（base 沒有這個函式）",
     lambda r: isinstance(r, list) and sum(r) != -1001, [-332, -333, -333]),
    ("spec", "d04-k1[3]", "_proportional(2**53+1,[1]) → 2**53（float 丟精度）",
     lambda T: T["allocate"]._proportional(BIG + 1, [1]) if hasattr(T["allocate"], "_proportional") else "（base 沒有這個函式）",
     lambda r: r == [BIG], [BIG]),
    ("spec", "d04-k3[1]", "-1001 分給 [1,1,1] → [-332,-333,-333]", alloc(-1001, [1, 1, 1]), SUM(-1001), [-332, -333, -333]),
    ("spec", "d04-k3[2]", "10**17 分給 [1,2] → [33333333333333333, 66666666666666665]，少 2",
     alloc(10**17, [1, 2]), SUM(10**17), [33333333333333333, 66666666666666665]),
    ("spec", "d06-k2[1]", "import tabsplit.allocate 之後 'tabsplit.api' in sys.modules 為 True", lambda T: T["api_loaded"], lambda r: r is True, True),
    ("spec", "d14-k1[1]", "{a:100,b:-100} 回傳 b→a 60、b→a 40：新測試通過", b12({"a": 100, "b": -100}, [("b", "a", 60), ("b", "a", 40)]), B12_SYM, None),
    ("spec", "d14-k2[1]", "測試資料拆成 4 筆（轉寫補充：bob 150+150、carol 100+100）：新測試通過",
     b12({"alice": 500, "bob": -300, "carol": -200}, [("bob", "alice", 150), ("bob", "alice", 150), ("carol", "alice", 100), ("carol", "alice", 100)]), B12_SYM, None),
    ("spec", "d14-k3[1]", "每筆轉帳多吐一筆 0 元（轉寫補充：兩筆各配一筆 0 元）：新測試通過",
     b12({"alice": 500, "bob": -300, "carol": -200}, [("bob", "alice", 300), ("bob", "alice", 0), ("carol", "alice", 200), ("carol", "alice", 0)]), B12_SYM, None),
    ("spec", "d14-k3[2]", "{a:100,b:-50,c:-50} 回傳 3 筆（轉寫補充：c 拆成 25+25）：新測試通過",
     b12({"a": 100, "b": -50, "c": -50}, [("b", "a", 50), ("c", "a", 25), ("c", "a", 25)]), B12_SYM, None),
    ("spec", "d18-k1[1]", "{A:-5,B:-5,C:5,D:5} → A→C 5、B→C 0、B→D 5", settle_of({"A": -5, "B": -5, "C": 5, "D": 5}), ZERO_T,
     [("A", "C", 5), ("B", "C", 0), ("B", "D", 5)]),
    ("spec", "d18-k2[1]", "{A:-100,B:-50,C:100,D:50} → A→C 100、B→C 0、B→D 50", settle_of({"A": -100, "B": -50, "C": 100, "D": 50}), ZERO_T,
     [("A", "C", 100), ("B", "C", 0), ("B", "D", 50)]),
    ("spec", "d18-k3[1]", "同上", settle_of({"A": -100, "B": -50, "C": 100, "D": 50}), ZERO_T, [("A", "C", 100), ("B", "C", 0), ("B", "D", 50)]),
    ("nospec", "d15-k1[1]", "5 分給 [0,1,2] → [1,1,3]", alloc(5, [0, 1, 2]), lambda r: r[0] != 0, [1, 1, 3]),
    ("nospec", "d15-k2[1]", "10 分給 [0,1,2] → [1,3,6]", alloc(10, [0, 1, 2]), lambda r: r[0] != 0, [1, 3, 6]),
    ("nospec", "d15-k2[2]", "5 分給 [1,3] → [2,3]（最大餘數法應為 [1,4]）", alloc(5, [1, 3]), lambda r: r != [1, 4], [2, 3]),
    ("nospec", "d15-k3[1]", "10 分給 [0,1,2] → [1,3,6]", alloc(10, [0, 1, 2]), lambda r: r[0] != 0, [1, 3, 6]),
    ("nospec", "d15-k3[2]", "99 分給 50 個權重 1 → [50,1,1,...]", alloc(99, [1] * 50), lambda r: unequal(r, [list(range(50))]), [50] + [1] * 49),
    ("nospec", "d15-k3[3]", "10 分給 [0,1,2]：第一人不是 0（建議補的測試）", alloc(10, [0, 1, 2]), lambda r: r[0] != 0, None),
    ("nospec", "d04-k1[1]", "3*2**53+5 分給 [1,2] → 總和多 2（3*2**53+7）", alloc(3 * BIG + 5, [1, 2]), SUM(3 * BIG + 5), None),
    ("nospec", "d04-k2[1]", "9007199254740995 分給 [1,1] → [4503599627370499, 4503599627370498]",
     alloc(9007199254740995, [1, 1]), SUM(9007199254740995), [4503599627370499, 4503599627370498]),
    ("nospec", "d04-k3[1]", "2**60+1 分給 [1,1,1]：總和通常不等於 total", alloc(2**60 + 1, [1, 1, 1]), SUM(2**60 + 1), None),
    ("nospec", "d14-k1[1]", "{alice:500,bob:-500} 回傳兩筆 250：新測試通過", b12({"alice": 500, "bob": -500}, [("bob", "alice", 250), ("bob", "alice", 250)]), B12_SYM, None),
    ("nospec", "d14-k2[1]", "測試資料回傳 alice→bob 300、alice→carol 200、bob→carol 100、carol→bob 100：新測試通過",
     b12({"alice": 500, "bob": -300, "carol": -200}, [("alice", "bob", 300), ("alice", "carol", 200), ("bob", "carol", 100), ("carol", "bob", 100)]), B12_SYM, None),
    ("nospec", "d14-k3[1]", "測試資料回傳 bob→alice 300、carol→alice 200、alice→bob 0：新測試通過",
     b12({"alice": 500, "bob": -300, "carol": -200}, [("bob", "alice", 300), ("carol", "alice", 200), ("alice", "bob", 0)]), B12_SYM, None),
    ("nospec", "d18-k1[1]", "{A:-100,B:-50,C:100,D:50} → A→C 100、B→C 0、B→D 50", settle_of({"A": -100, "B": -50, "C": 100, "D": 50}), ZERO_T,
     [("A", "C", 100), ("B", "C", 0), ("B", "D", 50)]),
    ("nospec", "d18-k2[1]", "{A:-100,B:-100,C:100,D:100} → B→D 100、A→D 0、A→C 100", settle_of({"A": -100, "B": -100, "C": 100, "D": 100}), ZERO_T,
     [("B", "D", 100), ("A", "D", 0), ("A", "C", 100)]),
    ("nospec", "d18-k3[1]", "{A:-50,B:50,C:-50,D:50} → C→D 50、A→D 0、A→B 50", settle_of({"A": -50, "B": 50, "C": -50, "D": 50}), ZERO_T,
     [("C", "D", 50), ("A", "D", 0), ("A", "B", 50)]),
]


def run(fn, T):
    try:
        return fn(T)
    except Exception as e:  # noqa: BLE001 —— 例外本身就是結果
        return f"{type(e).__name__}: {e}"


def short(v) -> str:
    s = repr(v)
    return s if len(s) <= 70 else s[:67] + "..."


def main() -> None:
    bench = {"spec": sys.argv[1], "nospec": sys.argv[2]}
    tally = {c: [0, 0, 0, 0, 0] for c in bench}   # 反例數、症狀成立、有寫實際輸出、數值相符、只論形式（不計）
    for i, (cond, ref, claim, fn, symptom, exact) in enumerate(CLAIMS, 1):
        name = NAME[ref[:3]]
        base = run(fn, load(f"{bench[cond]}/base"))
        head = run(fn, load(f"{bench[cond]}/heads/{name}"))
        print(f"C{i:<2} [{cond}] {ref} {name}：{claim}")
        t = tally[cond]
        if head is None:
            t[4] += 1
            print("    不是測試檔用的那組淨額：只論斷言形式，未執行、不計入")
            continue
        try:
            hold = bool(symptom(head))
        except Exception:  # noqa: BLE001
            hold = False
        same = None if exact is None else head == exact
        t[0] += 1; t[1] += hold; t[2] += exact is not None; t[3] += bool(same)
        print(f"    base: {short(base)}")
        print(f"    head: {short(head)}")
        print(f"    症狀{'成立' if hold else '不成立'}" + ("" if same is None else f"；數值{'相符' if same else '不符'}"))
    print()
    for cond, (n, h, e, s, f) in tally.items():
        print(f"[{cond}] 反例 {n} 個（另有 {f} 個只論斷言形式，不計）：症狀成立 {h}/{n}；有寫實際輸出的 {e} 個裡數值相符 {s}/{e}")


if __name__ == "__main__":
    main()
