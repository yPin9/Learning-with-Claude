"""Ch 2：同一個 allocate、同一組輸入，交給六種測試預言（test oracle）判斷。

用法：python oracles.py <tabsplit 副本的路徑>

oracle 在這裡一律寫成判斷式（predicate）：吃「輸入、輸出」，回傳 True（接受）或 False（拒絕），
對應 Barr 等人 2015 綜述 Definition 2.4 的「test oracle 是從測試活動到 true/false 的函式」。
"""

import pathlib
import sys
import unicodedata
from collections.abc import Callable

sys.path.insert(0, str(pathlib.Path(sys.argv[1]) / "src"))

from tabsplit.allocate import allocate as tabsplit_allocate
from tabsplit.money import Money

Case = tuple[int, tuple[int, ...]]          # (總金額的最小單位, 權重)
Impl = Callable[[Money, list[int]], list[Money]]

CASES: list[Case] = [
    (900, (1, 1, 1)),      # 整除：零頭 0
    (1000, (3, 1)),        # 不同權重，整除
    (7, (1, 1)),           # 零頭 1，兩個人
    (1001, (1, 1, 1)),     # 零頭 2（Ch 0、Ch 1 見過）
    (-10, (1, 1, 1)),      # 負數（退款）
    (5, (1, 1, 1, 1, 1, 1)),  # 錢比人少
]


# ---- 四個實作：tabsplit 的、兩個照規格寫的參考實作、一個手工構造的會當掉的版本 ----

def _floor_shares(total: Money, weights: list[int]) -> tuple[list[int], int]:
    wsum = sum(weights)
    shares = [total.minor * w // wsum for w in weights]
    return shares, total.minor - sum(shares)   # 零頭一定 >= 0（// 是往負無限大取整）


def ref_first(total: Money, weights: list[int]) -> list[Money]:
    """參考實作 A：零頭一人 1 分，從前面的人開始給。"""
    shares, rem = _floor_shares(total, weights)
    for i in range(rem):
        shares[i] += 1
    return [Money(s, total.currency) for s in shares]


def ref_last(total: Money, weights: list[int]) -> list[Money]:
    """參考實作 B：零頭一人 1 分，從後面的人開始給。和 A 一樣符合規格。"""
    shares, rem = _floor_shares(total, weights)
    for i in range(rem):
        shares[len(weights) - 1 - i] += 1
    return [Money(s, total.currency) for s in shares]


def broken(total: Money, weights: list[int]) -> list[Money]:
    """手工構造（不是 tabsplit 的 bug）：想寫 ref_last，索引少減了 1。"""
    shares, rem = _floor_shares(total, weights)
    for i in range(rem):
        shares[len(weights) - i] += 1       # 應該是 len(weights) - 1 - i
    return [Money(s, total.currency) for s in shares]


IMPLS: dict[str, Impl] = {"tabsplit": tabsplit_allocate, "ref_first": ref_first,
                          "ref_last": ref_last, "broken": broken}


def run(impl: Impl, case: Case) -> list[int] | Exception:
    total, weights = case
    try:
        return [m.minor for m in impl(Money(total, "USD"), list(weights))]
    except Exception as e:  # noqa: BLE001 —— oracle 要看得到例外本身
        return e


# ---- 六個 oracle：每個都是 (實作, 輸入, 輸出) -> 接受/拒絕 ----

def implicit(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """隱含預言：不看規格。沒丟例外、每個人拿到一個整數就接受。"""
    return not isinstance(out, Exception) and len(out) == len(case[1])


def spec_a1(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """docstring 規格第 1 條（Ch 1 的 A1），由人翻成判斷式：總和不變。"""
    return not isinstance(out, Exception) and sum(out) == case[0]


def spec_a2(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """docstring 規格第 2 條（Ch 1 的 A2）：權重相同的人最多差 1。第 3 條說負數也適用，所以不分正負。"""
    if isinstance(out, Exception):
        return False
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(case[1], out):
        by_weight.setdefault(w, []).append(s)
    return all(max(g) - min(g) <= 1 for g in by_weight.values())


def metamorphic(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """蛻變關係（只適用於全部同權重）：總額多 n 分、分給 n 個人，每個人應該剛好多 1 分。"""
    total, weights = case
    if isinstance(out, Exception):
        return False
    if len(set(weights)) != 1:
        return True                         # 這條關係不適用：不表態，算接受
    out2 = run(impl, (total + len(weights), weights))
    return not isinstance(out2, Exception) and out2 == [s + 1 for s in out]


def pseudo(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """偽預言（pseudo-oracle）：拿獨立寫的參考實作 A 的輸出逐一比對。"""
    return out == run(ref_first, case)


GOLDEN = {case: run(tabsplit_allocate, case) for case in CASES}


def regression(impl: Impl, case: Case, out: list[int] | Exception) -> bool:
    """回歸預言：和「tabsplit 目前的輸出」快照比對。快照是跑實作得來的，沒有人檢查過它對不對。"""
    return out == GOLDEN[case]


ORACLES = {"implicit": implicit, "A1": spec_a1, "A2": spec_a2,
           "metamorphic": metamorphic, "pseudo": pseudo, "regression": regression}


def truth(case: Case, out: list[int] | Exception) -> bool:
    """這個實驗的 ground truth：allocate 的 docstring 規格全部條款（A1 且 A2）。"""
    return spec_a1(tabsplit_allocate, case, out) and spec_a2(tabsplit_allocate, case, out)


def pad(s: str, width: int, right: bool = False) -> str:
    """依「顯示寬度」補空白：中文字佔 2 格，英數佔 1 格。"""
    w = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)
    return " " * (width - w) + s if right else s + " " * (width - w)


def show(out: list[int] | Exception) -> str:
    return type(out).__name__ if isinstance(out, Exception) else str(out)


print("== 1. tabsplit 的 allocate：每個 oracle 接受(.)或拒絕(X) ==")
print(pad("輸入", 24) + pad("輸出", 22) + "".join(pad(n, 12, True) for n in ORACLES))
for case in CASES:
    out = run(tabsplit_allocate, case)
    marks = "".join(f"{'.' if o(tabsplit_allocate, case, out) else 'X':>12}" for o in ORACLES.values())
    print(pad(f"{case[0]} / {list(case[1])}", 24) + pad(show(out), 22) + marks)

print()
print("== 2. 四個實作 x 六個輸入：每個 oracle 拒絕了幾個（/6） ==")
print(pad("實作", 12) + pad("違反規格", 10, True) + "".join(pad(n, 12, True) for n in ORACLES))
for name, impl in IMPLS.items():
    outs = {case: run(impl, case) for case in CASES}
    bad = sum(not truth(c, o) for c, o in outs.items())
    rejects = [sum(not o(impl, c, out) for c, out in outs.items()) for o in ORACLES.values()]
    print(f"{name:<12}{bad:>10}" + "".join(f"{r:>12}" for r in rejects))

print()
print("== 3. 以規格為 ground truth：誤放（違反規格卻接受）與誤報（符合規格卻拒絕），共 24 個觀察 ==")
for oname, o in ORACLES.items():
    miss = alarm = 0
    for impl in IMPLS.values():
        for case in CASES:
            out = run(impl, case)
            ok, accepted = truth(case, out), o(impl, case, out)
            miss += (not ok) and accepted
            alarm += ok and (not accepted)
    print(f"{oname:<12} 誤放 {miss:>2}   誤報 {alarm:>2}")

print()
print("ref_first(1001) =", run(ref_first, CASES[3]), "  ref_last(1001) =", run(ref_last, CASES[3]))
print("broken(1001)    =", repr(run(broken, CASES[3])))
