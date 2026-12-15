"""Hypothesis property tests for tabsplit, checking the specs stated in its docstrings."""

from decimal import ROUND_HALF_EVEN, Decimal

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

CURRENCIES = sorted(EXPONENT)
currencies = st.sampled_from(CURRENCIES)
names = st.from_regex(r"[a-z]{1,6}", fullmatch=True)
moderate_minor = st.integers(min_value=-(10**12), max_value=10**12)
nonneg_minor = st.integers(min_value=0, max_value=10**12)


def _amount_text(minor: int, cur: str) -> str:
    """Decimal string for `minor` minor units of `cur`, e.g. (1250, 'USD') -> '12.50'."""
    return str(Decimal(minor).scaleb(-EXPONENT[cur]))


# ---------------------------------------------------------------- money.py

@given(minor=moderate_minor, cur=currencies)
def test_str_round_trips_through_parse_amount(minor, cur):
    # str(Money) is "<amount> <CUR>"; the amount part must parse back to the same Money.
    amount, code = str(Money(minor, cur)).rsplit(" ", 1)
    assert code == cur
    assert parse_amount(amount, cur) == Money(minor, cur)


@given(minor=moderate_minor, cur=currencies)
def test_parse_amount_exact_precision(minor, cur):
    assert parse_amount(_amount_text(minor, cur), cur) == Money(minor, cur)


@given(whole=st.integers(0, 10**9), cur=currencies, data=st.data())
def test_parse_amount_rejects_excess_decimal_places(whole, cur, data):
    # Spec: a fractional part with more places than the currency allows must be rejected.
    # The extra digits carry a nonzero tail, so the value is not representable exactly.
    exp = EXPONENT[cur]
    extra = data.draw(st.integers(1, 3), label="extra")
    high = data.draw(st.integers(0, 10**exp - 1), label="allowed_digits")
    low = data.draw(st.integers(1, 10**extra - 1), label="excess_digits")
    frac = high * 10**extra + low
    text = f"{whole}.{frac:0{exp + extra}d}"
    with pytest.raises(ValueError):
        parse_amount(text, cur)


# ----------------------------------------------------------------- fx.py

@given(minor=moderate_minor, cur=currencies)
def test_convert_same_currency_returns_money(minor, cur):
    # The signature says convert returns Money, even for the same-currency shortcut.
    m = Money(minor, cur)
    result = convert(m, cur, Decimal("1"))
    assert isinstance(result, Money)
    assert result == m


@given(
    minor=st.integers(-(10**9), 10**9),
    src=currencies,
    dst=currencies,
    rate=st.decimals(min_value=Decimal("0.0001"), max_value=Decimal("10000"), places=4),
)
def test_convert_rounds_half_even_to_target_minor_unit(minor, src, dst, rate):
    # Spec: the result is rounded with ROUND_HALF_EVEN to the target currency's minor unit.
    assume(src != dst)
    m = Money(minor, src)
    exact = Decimal(minor) * rate * (Decimal(10) ** (EXPONENT[dst] - EXPONENT[src]))
    expected = int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    assert convert(m, dst, rate) == Money(expected, dst)


# ------------------------------------------------------------ allocate.py

weights_strategy = (
    st.lists(st.integers(0, 20), min_size=1, max_size=MAX_PARTICIPANTS)
    .filter(lambda w: sum(w) > 0)
)
totals = st.builds(Money, st.integers(-(10**9), 10**9), currencies)


@given(total=totals, weights=weights_strategy)
def test_allocate_sums_exactly_to_total(total, weights):
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert all(s.currency == total.currency for s in shares)
    assert sum(s.minor for s in shares) == total.minor


@given(total=totals, weights=weights_strategy)
def test_equal_weights_differ_by_at_most_one_minor_unit(total, weights):
    shares = allocate(total, weights)
    for i in range(len(weights)):
        for j in range(i + 1, len(weights)):
            if weights[i] == weights[j]:
                assert abs(shares[i].minor - shares[j].minor) <= 1


@given(total=totals, weights=weights_strategy)
def test_zero_weight_participant_gets_nothing(total, weights):
    # "依權重分" implies a participant with weight 0 takes no share of the amount.
    shares = allocate(total, weights)
    for w, s in zip(weights, shares):
        if w == 0:
            assert s.minor == 0


@given(
    total=totals,
    weights=st.lists(st.integers(-5, 5), min_size=1, max_size=5).filter(
        lambda w: any(x < 0 for x in w)
    ),
)
def test_allocate_rejects_negative_weights(total, weights):
    with pytest.raises(ValueError):
        allocate(total, weights)


def test_allocate_rejects_all_zero_weights():
    with pytest.raises(ValueError):
        allocate(Money(100, "USD"), [0, 0, 0])


def test_allocate_rejects_too_many_participants():
    with pytest.raises(ValueError):
        allocate(Money(100, "USD"), [1] * (MAX_PARTICIPANTS + 1))


# ------------------------------------------------------------- settle.py

@st.composite
def zero_sum_balances(draw):
    n = draw(st.integers(1, 20))
    vals = draw(st.lists(st.integers(-(10**6), 10**6), min_size=n - 1, max_size=n - 1))
    vals.append(-sum(vals))
    return {f"p{i}": v for i, v in enumerate(vals)}


@given(balances=zero_sum_balances())
def test_settle_zeroes_every_balance(balances):
    net = dict(balances)
    for t in settle(balances):
        net[t.src] += t.minor
        net[t.dst] -= t.minor
    assert all(v == 0 for v in net.values())


@given(balances=zero_sum_balances())
def test_settle_transfers_are_strictly_positive(balances):
    assert all(t.minor > 0 for t in settle(balances))


@given(balances=zero_sum_balances())
def test_settle_transfers_flow_from_debtor_to_creditor(balances):
    for t in settle(balances):
        assert balances[t.src] < 0
        assert balances[t.dst] > 0


@given(balances=zero_sum_balances())
def test_settle_transfer_count_bound(balances):
    # Spec: at most (nonzero participants - 1) transfers. When nothing is nonzero,
    # the only valid count is 0, so the bound is clamped at 0.
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(settle(balances)) <= max(nonzero - 1, 0)


@given(
    balances=st.dictionaries(names, st.integers(-100, 100), min_size=1).filter(
        lambda d: sum(d.values()) != 0
    )
)
def test_settle_rejects_nonzero_sum(balances):
    with pytest.raises(ValueError):
        settle(balances)


# ------------------------------------------------------------- parse.py

@given(
    payer=names,
    cur=currencies,
    minor=nonneg_minor,
    parts=st.lists(
        st.tuples(names, st.integers(1, 9)),
        min_size=1,
        max_size=5,
        unique_by=lambda p: p[0],
    ),
)
def test_parse_line_round_trip(payer, cur, minor, parts):
    text = _amount_text(minor, cur)
    tail = ",".join(f"{n}*{w}" for n, w in parts)
    expense = parse_line(f"{payer} paid {text} {cur} for {tail}")
    assert expense.payer == payer
    assert expense.amount == Money(minor, cur)
    assert expense.weights == dict(parts)


def test_parse_line_documented_examples():
    e1 = parse_line("alice paid 12.50 USD for alice,bob,carol")
    assert e1.payer == "alice"
    assert e1.amount == Money(1250, "USD")
    assert e1.weights == {"alice": 1, "bob": 1, "carol": 1}

    e2 = parse_line("bob paid 3000 JPY for alice*2,bob")
    assert e2.payer == "bob"
    assert e2.amount == Money(3000, "JPY")
    assert e2.weights == {"alice": 2, "bob": 1}


def test_parse_line_rejects_wrong_verb():
    with pytest.raises(ValueError):
        parse_line("alice owed 12.50 USD for alice")
