from decimal import ROUND_HALF_EVEN, Decimal

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import Transfer, settle

currencies = st.sampled_from(sorted(EXPONENT))
names = st.from_regex(r"[a-z]{1,8}", fullmatch=True).filter(
    lambda s: s not in {"paid", "for"}
)


def fmt_amount(minor: int, exp: int) -> str:
    """把最小單位整數格式化成恰好 exp 位小數的十進位字串。"""
    if exp == 0:
        return str(minor)
    unit = 10**exp
    return f"{minor // unit}.{minor % unit:0{exp}d}"


def fmt_too_many_decimals(minor: int, exp: int) -> str:
    """格式化成小數位數比幣別允許多 1 位的字串（即使最後一位是 0）。"""
    if exp == 0:
        return f"{minor}.0"
    unit = 10**exp
    return f"{minor // unit}.{minor % unit:0{exp}d}0"


# ---------------------------------------------------------------------------
# money.parse_amount
# ---------------------------------------------------------------------------


@settings(max_examples=300, deadline=None)
@given(
    currency=currencies,
    minor=st.integers(min_value=0, max_value=10**12),
)
def test_parse_amount_accepts_exact_decimal_places(currency, minor):
    exp = EXPONENT[currency]
    money = parse_amount(fmt_amount(minor, exp), currency)
    assert isinstance(money, Money)
    assert money.minor == minor
    assert money.currency == currency


@settings(max_examples=300, deadline=None)
@given(
    currency=currencies,
    minor=st.integers(min_value=0, max_value=10**12),
)
def test_parse_amount_rejects_too_many_decimal_places(currency, minor):
    exp = EXPONENT[currency]
    text = fmt_too_many_decimals(minor, exp)
    with pytest.raises((ValueError, ArithmeticError)):
        parse_amount(text, currency)


# ---------------------------------------------------------------------------
# fx.convert
# ---------------------------------------------------------------------------

rates = st.builds(
    lambda n, k: Decimal(n).scaleb(-k),
    st.integers(min_value=1, max_value=10**9),
    st.integers(min_value=0, max_value=12),
)


@settings(max_examples=300, deadline=None)
@given(
    money=st.builds(
        Money,
        minor=st.integers(min_value=-(10**12), max_value=10**12),
        currency=currencies,
    ),
    to=currencies,
    rate=rates,
)
def test_convert_rounds_half_even_to_target_minor_unit(money, to, rate):
    result = convert(money, to, rate)

    # 1 單位 m.currency = rate 單位 to，所以目標最小單位數 =
    # m.minor * rate * 10^(EXPONENT[to] - EXPONENT[m.currency])。
    # 用足夠高精度算出精確值，再依 ROUND_HALF_EVEN 取整。
    with _high_precision():
        exact = (
            Decimal(money.minor).scaleb(EXPONENT[to] - EXPONENT[money.currency])
            * rate
        )
        expected = int(exact.to_integral_value(rounding=ROUND_HALF_EVEN))

    assert isinstance(result, Money)
    assert result.currency == to
    assert result.minor == expected


@settings(max_examples=300, deadline=None)
@given(n=st.integers(min_value=-(10**12), max_value=10**12))
def test_convert_half_way_ties_go_to_even(n):
    # 同幣別、rate = 0.5：結果是 n/2，遇到恰好 .5 時必須四捨六入五成雙。
    result = convert(Money(n, "USD"), "USD", Decimal("0.5"))
    q, r = divmod(n, 2)
    if r == 0:
        expected = q
    else:
        # 恰好是 q + 0.5，取偶數的那一邊。
        expected = q if q % 2 == 0 else q + 1
    assert result.minor == expected


class _high_precision:
    """暫時把 decimal 精度提高，避免計算本身失真。"""

    def __enter__(self):
        from decimal import localcontext

        self._ctx = localcontext()
        ctx = self._ctx.__enter__()
        ctx.prec = 200
        return ctx

    def __exit__(self, *exc):
        return self._ctx.__exit__(*exc)


# ---------------------------------------------------------------------------
# parse.parse_line
# ---------------------------------------------------------------------------


@settings(max_examples=300, deadline=None)
@given(
    payer=names,
    currency=currencies,
    minor=st.integers(min_value=0, max_value=10**12),
    participants=st.lists(
        st.tuples(names, st.integers(min_value=1, max_value=5)),
        min_size=1,
        max_size=8,
        unique_by=lambda t: t[0],
    ),
)
def test_parse_line_roundtrip(payer, currency, minor, participants):
    exp = EXPONENT[currency]
    amount_text = fmt_amount(minor, exp)

    parts_text = []
    expected_weights = {}
    for name, w in participants:
        if w == 1:
            parts_text.append(name)
        else:
            parts_text.append(f"{name}*{w}")
        expected_weights[name] = w

    line = (
        f"{payer} paid {amount_text} {currency} for {','.join(parts_text)}"
    )
    expense = parse_line(line)

    assert expense.payer == payer
    assert expense.amount == parse_amount(amount_text, currency)
    assert expense.amount.minor == minor
    assert expense.amount.currency == currency
    assert expense.weights == expected_weights


# ---------------------------------------------------------------------------
# allocate.allocate
# ---------------------------------------------------------------------------


@settings(max_examples=400, deadline=None)
@given(
    total=st.builds(
        Money,
        minor=st.integers(min_value=-(10**12), max_value=10**12),
        currency=currencies,
    ),
    weights=st.lists(
        st.integers(min_value=1, max_value=20),
        min_size=1,
        max_size=MAX_PARTICIPANTS,
    ),
)
def test_allocate_sum_equals_total_exactly(total, weights):
    parts = allocate(total, weights)

    assert len(parts) == len(weights)
    assert all(isinstance(p, Money) for p in parts)
    assert all(p.currency == total.currency for p in parts)
    assert sum(p.minor for p in parts) == total.minor


@settings(max_examples=400, deadline=None)
@given(
    total=st.builds(
        Money,
        minor=st.integers(min_value=-(10**12), max_value=10**12),
        currency=currencies,
    ),
    weights=st.lists(
        st.integers(min_value=1, max_value=20),
        min_size=1,
        max_size=MAX_PARTICIPANTS,
    ),
)
def test_allocate_equal_weights_differ_by_at_most_one_unit(total, weights):
    parts = allocate(total, weights)

    by_weight: dict[int, list[int]] = {}
    for w, p in zip(weights, parts):
        by_weight.setdefault(w, []).append(p.minor)

    for amounts in by_weight.values():
        assert max(amounts) - min(amounts) <= 1


# ---------------------------------------------------------------------------
# settle.settle
# ---------------------------------------------------------------------------


@st.composite
def zero_sum_balances(draw):
    n = draw(st.integers(min_value=2, max_value=min(MAX_PARTICIPANTS, 20)))
    xs = draw(
        st.lists(
            st.integers(min_value=-(10**6), max_value=10**6),
            min_size=n,
            max_size=n,
        )
    )
    # 淨額總和必須為 0，否則不可能全部歸零。
    xs[-1] = -sum(xs[:-1])
    return {f"p{i}": v for i, v in enumerate(xs)}


@settings(max_examples=400, deadline=None)
@given(balances=zero_sum_balances())
def test_settle_zeroes_every_balance(balances):
    transfers = settle(balances)

    net = dict(balances)
    for t in transfers:
        assert isinstance(t, Transfer)
        # 付款方（src）付出的錢會減少其欠款，故 src 淨額增加；dst 相反。
        net[t.src] += t.minor
        net[t.dst] -= t.minor

    assert all(v == 0 for v in net.values())


@settings(max_examples=400, deadline=None)
@given(balances=zero_sum_balances())
def test_settle_every_transfer_is_positive(balances):
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)


@settings(max_examples=400, deadline=None)
@given(balances=zero_sum_balances())
def test_settle_transfer_count_bounded_by_nonzero_people_minus_one(balances):
    transfers = settle(balances)
    nonzero = sum(1 for v in balances.values() if v != 0)

    assert len(transfers) <= max(nonzero - 1, 0)
    if nonzero == 0:
        assert transfers == []
