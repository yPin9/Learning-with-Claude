"""Property-based tests for tabsplit, checking the specifications stated in the module docstrings."""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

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
minor_amounts = st.integers(min_value=-(10**12), max_value=10**12)
moneys = st.builds(Money, minor=minor_amounts, currency=currencies)

rates = st.decimals(
    min_value=Decimal("0.000001"),
    max_value=Decimal("100000"),
    places=6,
    allow_nan=False,
    allow_infinity=False,
)

weights_strategy = st.lists(
    st.integers(min_value=0, max_value=5),
    min_size=1,
    max_size=MAX_PARTICIPANTS,
).filter(lambda w: sum(w) > 0)


@st.composite
def zero_sum_balances(draw):
    vals = draw(
        st.lists(
            st.one_of(st.integers(min_value=-3, max_value=3),
                      st.integers(min_value=-(10**6), max_value=10**6)),
            min_size=0,
            max_size=20,
        )
    )
    vals.append(-sum(vals))
    return {f"p{i}": v for i, v in enumerate(vals)}


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------

@given(m=moneys)
def test_str_round_trips_through_parse_amount(m):
    text = str(m).rsplit(" ", 1)[0]
    assert parse_amount(text, m.currency) == m


@given(
    currency=currencies,
    whole=st.integers(min_value=0, max_value=10**9),
    frac=st.integers(min_value=0, max_value=10**6),
)
def test_parse_amount_rejects_excess_precision(currency, whole, frac):
    exp = EXPONENT[currency]
    # Build a string with exp+1 decimal places whose last digit is nonzero,
    # so it genuinely exceeds the currency's allowed precision.
    digits = exp + 1
    frac = frac % (10**digits)
    assume(frac % 10 != 0)
    text = f"{whole}.{frac:0{digits}d}"
    with pytest.raises(ValueError):
        parse_amount(text, currency)


@given(currency=currencies, minor=minor_amounts)
def test_parse_amount_accepts_exact_precision(currency, minor):
    exp = EXPONENT[currency]
    m = Money(minor, currency)
    text = str(m).rsplit(" ", 1)[0]
    parsed = parse_amount(text, currency)
    assert parsed.minor == minor
    assert len(text.split(".")[1]) == exp if exp else "." not in text


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------

@given(m=moneys, rate=rates)
def test_convert_same_currency_is_identity(m, rate):
    result = convert(m, m.currency, rate)
    assert isinstance(result, Money)
    assert result == m


@given(m=moneys, to=currencies, rate=rates)
def test_convert_rounds_exact_product_half_even(m, to, rate):
    assume(to != m.currency)
    shift = EXPONENT[to] - EXPONENT[m.currency]
    with localcontext() as ctx:
        ctx.prec = 500
        exact = Decimal(m.minor).scaleb(shift) * rate
        expected = int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))
    result = convert(m, to, rate)
    assert isinstance(result, Money)
    assert result.currency == to
    assert result.minor == expected


def test_convert_ties_round_to_even():
    # 1 JPY = 0.015 USD -> 1.5 cents -> ties to even, 2 cents
    assert convert(Money(1, "JPY"), "USD", Decimal("0.015")).minor == 2
    # 1 JPY = 0.025 USD -> 2.5 cents -> ties to even, 2 cents
    assert convert(Money(1, "JPY"), "USD", Decimal("0.025")).minor == 2
    # 1 JPY = 0.035 USD -> 3.5 cents -> ties to even, 4 cents
    assert convert(Money(1, "JPY"), "USD", Decimal("0.035")).minor == 4
    # 1 JPY = 0.005 USD -> 0.5 cents -> ties to even, 0 cents
    assert convert(Money(1, "JPY"), "USD", Decimal("0.005")).minor == 0


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------

def test_parse_line_docstring_examples():
    e1 = parse_line("alice paid 12.50 USD for alice,bob,carol")
    assert e1.payer == "alice"
    assert e1.amount == Money(1250, "USD")
    assert e1.weights == {"alice": 1, "bob": 1, "carol": 1}

    e2 = parse_line("bob paid 3000 JPY for alice*2,bob")
    assert e2.payer == "bob"
    assert e2.amount == Money(3000, "JPY")
    assert e2.weights == {"alice": 2, "bob": 1}


names = st.from_regex(r"[a-z]{1,8}", fullmatch=True)


@given(
    payer=names,
    m=moneys,
    participants=st.lists(
        st.tuples(names, st.one_of(st.none(), st.integers(min_value=1, max_value=9))),
        min_size=1,
        max_size=10,
        unique_by=lambda p: p[0],
    ),
)
def test_parse_line_round_trips_generated_lines(payer, m, participants):
    tail = ",".join(n if w is None else f"{n}*{w}" for n, w in participants)
    line = f"{payer} paid {m} for {tail}"
    expense = parse_line(line)
    assert expense.payer == payer
    assert expense.amount == m
    assert expense.weights == {n: (1 if w is None else w) for n, w in participants}


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------

@given(total=moneys, weights=weights_strategy)
def test_allocate_shares_sum_exactly_to_total(total, weights):
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert sum(s.minor for s in shares) == total.minor
    assert all(s.currency == total.currency for s in shares)


@given(total=moneys, weights=weights_strategy)
def test_allocate_equal_weights_differ_by_at_most_one(total, weights):
    shares = [s.minor for s in allocate(total, weights)]
    groups: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        groups.setdefault(w, []).append(s)
    for group in groups.values():
        assert max(group) - min(group) <= 1


@given(total=moneys.filter(lambda m: m.minor < 0), weights=weights_strategy)
def test_allocate_negative_totals_obey_same_rules(total, weights):
    shares = allocate(total, weights)
    assert sum(s.minor for s in shares) == total.minor
    groups: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        groups.setdefault(w, []).append(s.minor)
    for group in groups.values():
        assert max(group) - min(group) <= 1


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------

@given(balances=zero_sum_balances())
def test_settle_transfers_zero_every_balance(balances):
    transfers = settle(balances)
    net = dict(balances)
    for t in transfers:
        net[t.src] += t.minor
        net[t.dst] -= t.minor
    assert all(v == 0 for v in net.values())


@given(balances=zero_sum_balances())
def test_settle_every_transfer_is_positive(balances):
    for t in settle(balances):
        assert t.minor > 0


@given(balances=zero_sum_balances())
def test_settle_transfer_count_bound(balances):
    nonzero = sum(1 for v in balances.values() if v != 0)
    transfers = settle(balances)
    if nonzero == 0:
        # Nothing to settle: the only valid transfer list is empty.
        assert transfers == []
    else:
        assert len(transfers) <= nonzero - 1
