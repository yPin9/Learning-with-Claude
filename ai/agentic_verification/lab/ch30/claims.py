"""把三個 reviewer 評論裡的「具體例子」拿到 base 與 pr 兩個版本上真跑一次。

四份審查裡只有 codex review 自己跑過程式；其他三份的反例都是推出來的，
推理對、數字錯的情況並不少見。這支腳本不判斷「抓到哪個 P」，只檢查例子本身成不成立。
用法：python claims.py <base 版 repo> <pr 版 repo>
"""

import importlib
import sys


def load(repo: str):
    for name in [m for m in sys.modules if m == "tabsplit" or m.startswith("tabsplit.")]:
        del sys.modules[name]
    sys.path.insert(0, f"{repo}/src")
    mods = [importlib.import_module(f"tabsplit.{m}") for m in ("settle", "allocate", "money")]
    sys.path.pop(0)
    return mods


def run(fn):
    try:
        return repr(fn())
    except Exception as e:  # noqa: BLE001 —— 例外本身就是我們要看的結果
        return f"{type(e).__name__}: {e}"


def short_settle(transfers):
    return [(t.src, t.dst, t.minor) for t in transfers]


def short_alloc(shares):
    return [int(s.minor) for s in shares]


# (誰說的, 它的說法, 要跑的東西)
CLAIMS = [
    ("claude", "{a:400,b:-400,c:100,d:-100} 會產生 Transfer(d,a,0)",
     lambda S, A, M: short_settle(S.settle({"a": 400, "b": -400, "c": 100, "d": -100}))),
    ("codex", "+400、-400、+200、-200 會產生 0 元轉帳",
     lambda S, A, M: short_settle(S.settle({"p": 400, "q": -400, "r": 200, "s": -200}))),
    ("claude-review", "{a:200,b:-200,c:100,d:-100} 會產生 Transfer(d,a,0)",
     lambda S, A, M: short_settle(S.settle({"a": 200, "b": -200, "c": 100, "d": -100}))),
    ("claude-review", "{a:500,b:-300,c:200}：c 的 200 永遠不會轉（注意正負號）",
     lambda S, A, M: short_settle(S.settle({"a": 500, "b": -300, "c": 200}))),
    ("全部", "測試資料 {alice:500,bob:-300,carol:-200}：carol 的 200 沒轉",
     lambda S, A, M: short_settle(S.settle({"alice": 500, "bob": -300, "carol": -200}))),
    ("claude", "10 分給 7 人：最後一人拿 1+4=5，差到 4",
     lambda S, A, M: short_alloc(A.allocate(M.Money(10, "USD"), [1] * 7))),
    ("codex", "10 分給 7 人：前 6 人各 1、最後一人 4，相差 3",
     lambda S, A, M: short_alloc(A.allocate(M.Money(10, "USD"), [1] * 7))),
    ("claude", "20 分給 6 人：最後一人拿 5，其他人拿 3",
     lambda S, A, M: short_alloc(A.allocate(M.Money(20, "USD"), [1] * 6))),
    ("claude-review", "10 分給 12 人：前 11 人各 1，最後一人 -1",
     lambda S, A, M: short_alloc(A.allocate(M.Money(10, "USD"), [1] * 12))),
    ("codex-review", "4 分給 [3,1,1,1,1,1] → [2,0,0,0,0,2]",
     lambda S, A, M: short_alloc(A.allocate(M.Money(4, "USD"), [3, 1, 1, 1, 1, 1]))),
    ("codex-review", "1 分給 [1,1,0] → 權重 0 的人拿到錢",
     lambda S, A, M: short_alloc(A.allocate(M.Money(1, "USD"), [1, 1, 0]))),
    ("codex-review", "allocate(Money(10**28), [1]) 丟 InvalidOperation",
     lambda S, A, M: short_alloc(A.allocate(M.Money(10**28, "USD"), [1]))),
    ("全部", "minor 變成 Decimal，str() 丟 ValueError",
     lambda S, A, M: (type(A.allocate(M.Money(1000, "USD"), [1, 1])[0].minor).__name__,
                      str(A.allocate(M.Money(1000, "USD"), [1, 1])[0]))),
]

if __name__ == "__main__":
    base, pr = load(sys.argv[1]), load(sys.argv[2])
    for n, (who, claim, fn) in enumerate(CLAIMS, 1):
        print(f"C{n:<2} [{who}] {claim}")
        print(f"    base: {run(lambda fn=fn: fn(*base))}")
        print(f"    pr  : {run(lambda fn=fn: fn(*pr))}")
