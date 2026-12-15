"""第 2 關：ledger.py 的 docstring 規格（L1–L8）逐條翻成 property。命名 test_<條款>_<模式>_<內容>。

模式：diff = 和 ref_ledger 差分；inv = 不需要預言的不變式；mr = metamorphic；err = 錯誤路徑。
金額同時抽一般範圍與 10^40 等級（L6：超過 Decimal 預設 28 位有效數字）；匯率同時抽「會產生 .5 平手」的值。
"""

import copy
import random
from decimal import Decimal

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

import ref_ledger as ref
from tabsplit.ledger import ledger_balances, settle_ledger
from tabsplit.money import Money
from tabsplit.parse import Expense

CURS = sorted(ref.EXP)
NAMES = ["alice", "bob", "carol", "dave", "erin"]
MINOR = st.one_of(st.integers(-10**6, 10**6), st.integers(-10**40, 10**40))
# 0.5、0.4、2.5、1.25、0.8 的倒數是有限小數，換算結果常常剛好是 .5（考五成雙）；0.0067、150 是真實匯率的樣子
RATE = st.one_of(
    st.sampled_from([Decimal(x) for x in ("0.5", "0.4", "2.5", "1.25", "0.8", "0.0067", "150", "3", "0.3")]),
    st.decimals(min_value=Decimal("0.0001"), max_value=Decimal("10000"), places=4).filter(lambda d: d > 0),
)
WEIGHTS = st.dictionaries(st.sampled_from(NAMES), st.integers(0, 5), min_size=1, max_size=4).filter(
    lambda w: sum(w.values()) > 0)


@st.composite
def expense(draw, curs=CURS):
    return Expense(draw(st.sampled_from(NAMES)), Money(draw(MINOR), draw(st.sampled_from(curs))), draw(WEIGHTS))


@st.composite
def book(draw, single=False):
    """一本帳：(expenses, base, rates, prefs)。rates 涵蓋全部幣別；有時也放 rates[base] = 1。"""
    base = draw(st.sampled_from(CURS))
    rates = {c: draw(RATE) for c in CURS if c != base}
    if draw(st.booleans()):
        rates[base] = Decimal(1)
    curs = [base] if single else CURS
    exps = draw(st.lists(expense(curs), max_size=6))
    prefs = draw(st.dictionaries(st.sampled_from(NAMES), st.sampled_from(curs), max_size=5))
    return exps, base, rates, prefs


def as_tuples(pays):
    return [(p.src, p.dst, p.amount.minor, (p.pay.minor, p.pay.currency), (p.receive.minor, p.receive.currency))
            for p in pays]


# ---------- L1–L3：淨額 ----------

@given(book())
@example(([Expense("alice", Money(1, "USD"), {"bob": 1})], "JPY", {"USD": Decimal("150"), "EUR": Decimal(1), "KWD": Decimal(1)}, {}))
@example(([Expense("alice", Money(1, "JPY"), {"bob": 1})], "USD", {"JPY": Decimal("0.005"), "EUR": Decimal(1), "KWD": Decimal(1)}, {}))
def test_L1_diff_balances_match_reference(b):
    exps, base, rates, _ = b
    assert ledger_balances(exps, base, rates) == ref.balances(exps, base, rates)


@given(book())
def test_L3_inv_sum_zero_and_names(b):
    exps, base, rates, _ = b
    bal = ledger_balances(exps, base, rates)
    assert sum(bal.values()) == 0
    assert set(bal) == {e.payer for e in exps} | {n for e in exps for n in e.weights}
    assert all(type(v) is int for v in bal.values())


@given(book(), st.randoms(use_true_random=False))
def test_L2_mr_expense_order_does_not_matter(b, rnd: random.Random):
    exps, base, rates, _ = b
    shuffled = exps[:]
    rnd.shuffle(shuffled)
    assert ledger_balances(shuffled, base, rates) == ledger_balances(exps, base, rates)


# ---------- L4–L5：轉帳與報價 ----------

@given(book())
def test_L4_diff_payments_match_reference(b):
    exps, base, rates, prefs = b
    assert as_tuples(settle_ledger(exps, base, rates, prefs)) == ref.payments(exps, base, rates, prefs)


@given(book())
def test_L4_inv_transfers_zero_out_balances(b):
    exps, base, rates, prefs = b
    after = dict(ledger_balances(exps, base, rates))
    pays = settle_ledger(exps, base, rates, prefs)
    for p in pays:
        assert p.amount.currency == base and p.amount.minor > 0
        after[p.src] += p.amount.minor
        after[p.dst] -= p.amount.minor
    assert all(v == 0 for v in after.values())
    assert len(pays) <= max(0, sum(1 for v in ledger_balances(exps, base, rates).values() if v) - 1)


@given(book())
@example(([Expense("alice", Money(1, "USD"), {"bob": 1})], "USD", {"EUR": Decimal("0.4"), "JPY": Decimal("0.0067"), "KWD": Decimal(3)}, {"bob": "EUR"}))
# mutmut 第一輪的倖存者 x_round_div__mutmut_15（q % 2 → q % 3）：原本的平手例子商都是 1 或 2，分不出來。
# 補一個商為 3 的平手：0.07 USD ÷ 0.02 = 3.5 JPY → 4
@example(([Expense("alice", Money(7, "USD"), {"bob": 1})], "USD", {"EUR": Decimal("0.4"), "JPY": Decimal("0.02"), "KWD": Decimal(3)}, {"bob": "JPY"}))
def test_L5_inv_quote_within_half_unit_ties_to_even(b):
    """不需要預言：報價與精確值的距離 ≤ 1/2，剛好 1/2 時取偶數（第 3 關 Dafny 證明的就是這個性質）。"""
    exps, base, rates, prefs = b
    for p in settle_ledger(exps, base, rates, prefs):
        for who, m in ((p.src, p.pay), (p.dst, p.receive)):
            cur = prefs.get(who, base)
            assert m.currency == cur
            if cur == base:
                assert m.minor == p.amount.minor
                continue
            num, den = rates[cur].as_integer_ratio()
            s = ref.EXP[cur] - ref.EXP[base]
            n, d = p.amount.minor * den * 10 ** max(s, 0), num * 10 ** max(-s, 0)
            err = abs(2 * (n - m.minor * d))
            assert err <= d and (err < d or m.minor % 2 == 0)


# ---------- L6：精確（大金額） ----------

@given(st.integers(10**28, 10**40), st.sampled_from([Decimal("0.3"), Decimal("0.0067"), Decimal("3")]))
def test_L6_diff_huge_amounts(minor, rate):
    exps = [Expense("alice", Money(minor, "EUR"), {"bob": 1})]
    rates = {"EUR": rate}
    assert ledger_balances(exps, "USD", rates) == ref.balances(exps, "USD", rates)
    assert as_tuples(settle_ledger(exps, "USD", rates, {"bob": "EUR"})) == ref.payments(exps, "USD", rates, {"bob": "EUR"})


# ---------- L7：錯誤 ----------

E1 = [Expense("alice", Money(1000, "JPY"), {"alice": 1, "bob": 1})]
# 測試 id 用 ASCII：mutmut 3.10 拿 pytest 的節點 id 重跑測試，非 ASCII 的 id 會被跳脫成 \uXXXX 而對不上
BAD = [
    ("bad-base", lambda: settle_ledger(E1, "XXX", {"JPY": Decimal("0.0067")}, {})),
    ("missing-rate", lambda: ledger_balances(E1, "USD", {})),
    ("zero-rate", lambda: ledger_balances(E1, "USD", {"JPY": Decimal(0)})),
    ("negative-rate", lambda: ledger_balances(E1, "USD", {"JPY": Decimal("-0.0067")})),
    ("nan-rate", lambda: ledger_balances(E1, "USD", {"JPY": Decimal("NaN")})),
    ("snan-rate", lambda: ledger_balances(E1, "USD", {"JPY": Decimal("sNaN")})),
    ("inf-rate", lambda: ledger_balances(E1, "USD", {"JPY": Decimal("Infinity")})),
    ("base-rate-not-1", lambda: ledger_balances(E1, "USD", {"JPY": Decimal("0.0067"), "USD": Decimal(2)})),
    ("bad-pref", lambda: settle_ledger(E1, "USD", {"JPY": Decimal("0.0067")}, {"bob": "XXX"})),
    ("missing-pref-rate", lambda: settle_ledger(E1, "USD", {"JPY": Decimal("0.0067")}, {"bob": "EUR"})),
    ("zero-pref-rate", lambda: settle_ledger(E1, "USD", {"JPY": Decimal("0.0067"), "EUR": Decimal(0)}, {"bob": "EUR"})),
    ("zero-weights", lambda: ledger_balances([Expense("a", Money(1, "USD"), {"b": 0})], "USD", {})),
]


@pytest.mark.parametrize("why,call", BAD, ids=[b[0] for b in BAD])
def test_L7_err_value_error_only(why, call):
    with pytest.raises(ValueError):
        call()


def test_L7_err_unused_rate_is_ignored_and_base_rate_one_is_ok():
    rates = {"JPY": Decimal("0.0067"), "KWD": Decimal(-1), "USD": Decimal("1.00")}
    assert ledger_balances(E1, "USD", rates) == {"alice": 335, "bob": -335}


# ---------- L8：不修改輸入 ----------

@given(book())
def test_L8_inv_inputs_unchanged(b):
    exps, base, rates, prefs = b
    before = copy.deepcopy((exps, rates, prefs))
    settle_ledger(exps, base, rates, prefs)
    ledger_balances(exps, base, rates)
    assert (exps, rates, prefs) == before
