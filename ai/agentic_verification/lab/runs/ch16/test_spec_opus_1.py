"""Property-based tests for tabsplit (Hypothesis + pytest)."""

from collections import Counter
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import Transfer, settle

# ---------------------------------------------------------------------------
# Shared strategies / helpers
# ---------------------------------------------------------------------------

currencies = st.sampled_from(sorted(EXPONENT))

RESERVED_WORDS = {"paid", "for"}
names = st.from_regex(r"[a-z]{1,8}", fullmatch=True).filter(
    lambda s: s not in RESERVED_WORDS
)


def fmt_minor(minor: int, exp: int) -> str:
    """Render a non-negative minor-unit integer as a decimal string with
    exactly `exp` fractional digits (e.g. 1250, 2 -> "12.50")."""
    assert minor >= 0
    if exp == 0:
        return str(minor)
    q, r = divmod(minor, 10**exp)
    return f"{q}.{r:0{exp}d}"


# ---------------------------------------------------------------------------
# money.parse_amount
# ---------------------------------------------------------------------------


@given(currency=currencies, minor=st.integers(min_value=0, max_value=10**12))
def test_parse_amount_roundtrip(currency, minor):
    exp = EXPONENT[currency]
    m = parse_amount(fmt_minor(minor, exp), currency)
    assert isinstance(m.minor, int)
    assert m.minor == minor
    assert m.currency == currency


@given(
    currency=currencies,
    whole=st.integers(min_value=0, max_value=10**9),
    extra=st.integers(min_value=1, max_value=3),
    data=st.data(),
)
def test_parse_amount_rejects_too_many_decimal_places(currency, whole, extra, data):
    exp = EXPONENT[currency]
    places = exp + extra
    # Last fractional digit non-zero so the extra precision is unambiguous.
    frac_prefix = data.draw(
        st.text(alphabet="0123456789", min_size=places - 1, max_size=places - 1)
    )
    last = data.draw(st.sampled_from("123456789"))
    text = f"{whole}.{frac_prefix}{last}"
    with pytest.raises((ValueError, ArithmeticError)):
        parse_amount(text, currency)


@pytest.mark.parametrize(
    "text,currency",
    [("12.505", "USD"), ("0.001", "EUR"), ("3000.5", "JPY"), ("1.2345", "KWD")],
)
def test_parse_amount_rejects_examples(text, currency):
    with pytest.raises((ValueError, ArithmeticError)):
        parse_amount(text, currency)


def test_parse_amount_examples():
    assert parse_amount("12.50", "USD") == Money(1250, "USD")
    assert parse_amount("3000", "JPY") == Money(3000, "JPY")
    assert parse_amount("1.234", "KWD") == Money(1234, "KWD")


# ---------------------------------------------------------------------------
# fx.convert
# ---------------------------------------------------------------------------

rates = st.decimals(
    min_value=Decimal("0.000001"),
    max_value=Decimal("100000"),
    places=6,
    allow_nan=False,
    allow_infinity=False,
)


def expected_convert(m: Money, to: str, rate: Decimal) -> int:
    with localcontext() as ctx:
        ctx.prec = 200
        major = Decimal(m.minor).scaleb(-EXPONENT[m.currency])
        target_minor = (major * rate).scaleb(EXPONENT[to])
        return int(target_minor.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


@given(
    src=currencies,
    to=currencies,
    minor=st.integers(min_value=-(10**12), max_value=10**12),
    rate=rates,
)
def test_convert_matches_bankers_rounding(src, to, minor, rate):
    m = Money(minor, src)
    result = convert(m, to, rate)
    assert result.currency == to
    assert isinstance(result.minor, int)
    assert result.minor == expected_convert(m, to, rate)


@given(currency=currencies, minor=st.integers(min_value=-(10**12), max_value=10**12))
def test_convert_identity_rate_same_currency(currency, minor):
    m = Money(minor, currency)
    assert convert(m, currency, Decimal(1)) == m


@pytest.mark.parametrize(
    "minor,src,to,rate,expected",
    [
        # 0.01 USD * 50 = 0.5 JPY -> 0 (half to even)
        (1, "USD", "JPY", Decimal("50"), 0),
        # 0.01 USD * 150 = 1.5 JPY -> 2
        (1, "USD", "JPY", Decimal("150"), 2),
        # 0.01 USD * 250 = 2.5 JPY -> 2
        (1, "USD", "JPY", Decimal("250"), 2),
        # 0.01 USD * 350 = 3.5 JPY -> 4
        (1, "USD", "JPY", Decimal("350"), 4),
        # 1 JPY * 0.005 = 0.005 USD = 0.5 cent -> 0
        (1, "JPY", "USD", Decimal("0.005"), 0),
        # 3 JPY * 0.005 = 0.015 USD = 1.5 cent -> 2
        (3, "JPY", "USD", Decimal("0.005"), 2),
        # negative: -2.5 JPY -> -2
        (-1, "USD", "JPY", Decimal("250"), -2),
    ],
)
def test_convert_half_even_examples(minor, src, to, rate, expected):
    assert convert(Money(minor, src), to, rate) == Money(expected, to)


# ---------------------------------------------------------------------------
# parse.parse_line
# ---------------------------------------------------------------------------


@st.composite
def expense_lines(draw):
    payer = draw(names)
    currency = draw(currencies)
    exp = EXPONENT[currency]
    minor = draw(st.integers(min_value=0, max_value=10**10))
    participants = draw(st.lists(names, min_size=1, max_size=10, unique=True))
    weights = {
        p: draw(st.integers(min_value=1, max_value=20)) for p in participants
    }
    parts = [p if w == 1 else f"{p}*{w}" for p, w in weights.items()]
    line = f"{payer} paid {fmt_minor(minor, exp)} {currency} for {','.join(parts)}"
    return line, payer, Money(minor, currency), weights


@given(expense_lines())
def test_parse_line_roundtrip(case):
    line, payer, amount, weights = case
    e = parse_line(line)
    assert e.payer == payer
    assert e.amount == amount
    assert e.weights == weights


def test_parse_line_docstring_examples():
    e1 = parse_line("alice paid 12.50 USD for alice,bob,carol")
    assert e1.payer == "alice"
    assert e1.amount == Money(1250, "USD")
    assert e1.weights == {"alice": 1, "bob": 1, "carol": 1}

    e2 = parse_line("bob paid 3000 JPY for alice*2,bob")
    assert e2.payer == "bob"
    assert e2.amount == Money(3000, "JPY")
    assert e2.weights == {"alice": 2, "bob": 1}


# ---------------------------------------------------------------------------
# allocate.allocate
# ---------------------------------------------------------------------------

weight_lists = st.lists(
    st.integers(min_value=1, max_value=100), min_size=1, max_size=MAX_PARTICIPANTS
)
totals = st.integers(min_value=-(10**12), max_value=10**12)


@given(currency=currencies, minor=totals, weights=weight_lists)
def test_allocate_sums_exactly(currency, minor, weights):
    total = Money(minor, currency)
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert all(s.currency == currency for s in shares)
    assert all(isinstance(s.minor, int) for s in shares)
    assert sum(s.minor for s in shares) == minor


@given(currency=currencies, minor=totals, weights=weight_lists)
def test_allocate_equal_weights_differ_by_at_most_one(currency, minor, weights):
    shares = allocate(Money(minor, currency), weights)
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for group in by_weight.values():
        assert max(group) - min(group) <= 1


@given(
    currency=currencies,
    minor=totals,
    n=st.integers(min_value=1, max_value=MAX_PARTICIPANTS),
    w=st.integers(min_value=1, max_value=100),
)
def test_allocate_uniform_weights(currency, minor, n, w):
    shares = allocate(Money(minor, currency), [w] * n)
    values = [s.minor for s in shares]
    assert sum(values) == minor
    assert max(values) - min(values) <= 1


@given(currency=currencies, minor=st.integers(min_value=1, max_value=10**12),
       weights=weight_lists)
def test_allocate_refund_rules_hold(currency, minor, weights):
    # Negative totals (refunds) must satisfy rules 1 and 2 as well.
    shares = allocate(Money(-minor, currency), weights)
    assert sum(s.minor for s in shares) == -minor
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for group in by_weight.values():
        assert max(group) - min(group) <= 1


# ---------------------------------------------------------------------------
# settle.settle
# ---------------------------------------------------------------------------


@st.composite
def zero_sum_balances(draw):
    people = draw(st.lists(names, min_size=1, max_size=20, unique=True))
    values = [
        draw(st.integers(min_value=-(10**9), max_value=10**9))
        for _ in people[:-1]
    ]
    values.append(-sum(values))
    return dict(zip(people, values))


def apply_transfers(balances: dict[str, int], transfers: list[Transfer]) -> dict[str, int]:
    result = dict(balances)
    for t in transfers:
        # src pays dst: src owed money (negative) moves toward 0,
        # dst was owed money (positive) moves toward 0.
        result[t.src] += t.minor
        result[t.dst] -= t.minor
    return result


@given(zero_sum_balances())
def test_settle_zeroes_everyone(balances):
    transfers = settle(balances)
    for t in transfers:
        assert t.src in balances
        assert t.dst in balances
    final = apply_transfers(balances, transfers)
    assert all(v == 0 for v in final.values())


@given(zero_sum_balances())
def test_settle_transfers_positive(balances):
    for t in settle(balances):
        assert isinstance(t.minor, int)
        assert t.minor > 0


@given(zero_sum_balances())
def test_settle_transfer_count_bound(balances):
    nonzero = sum(1 for v in balances.values() if v != 0)
    transfers = settle(balances)
    assert len(transfers) <= max(nonzero - 1, 0)


@given(st.lists(names, min_size=0, max_size=10, unique=True))
def test_settle_all_zero_needs_no_transfers(people):
    assert settle({p: 0 for p in people}) == []


@settings(max_examples=200)
@given(
    debtors=st.lists(st.integers(min_value=1, max_value=10**6), min_size=1, max_size=8),
    creditor=names,
)
def test_settle_many_to_one(debtors, creditor):
    debtor_names = [f"d{i}" for i in range(len(debtors))]
    assume(creditor not in debtor_names)
    balances = {n: -v for n, v in zip(debtor_names, debtors)}
    balances[creditor] = sum(debtors)
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)
    assert len(transfers) <= len(balances) - 1
    assert all(v == 0 for v in apply_transfers(balances, transfers).values())
