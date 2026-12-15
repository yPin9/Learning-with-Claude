"""Property-based tests for the tabsplit package (Hypothesis + pytest)."""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import Expense, parse_line
from tabsplit.settle import Transfer, settle

# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

currencies = st.sampled_from(sorted(EXPONENT))
minor_amounts = st.integers(min_value=-(10**12), max_value=10**12)
nonneg_minor = st.integers(min_value=0, max_value=10**12)

RESERVED_WORDS = {"paid", "for"}
names = st.from_regex(r"[a-z]{1,8}", fullmatch=True).filter(
    lambda s: s not in RESERVED_WORDS
)


def format_minor(minor: int, currency: str) -> str:
    """Format a non-negative minor-unit amount as a full-precision decimal string."""
    assert minor >= 0
    exp = EXPONENT[currency]
    if exp == 0:
        return str(minor)
    major, frac = divmod(minor, 10**exp)
    return f"{major}.{frac:0{exp}d}"


@st.composite
def money_values(draw, currency=None, minor=minor_amounts):
    cur = currency if currency is not None else draw(currencies)
    return Money(draw(minor), cur)


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------


@given(currencies, nonneg_minor)
def test_parse_amount_roundtrips_full_precision(currency, minor):
    m = parse_amount(format_minor(minor, currency), currency)
    assert isinstance(m.minor, int)
    assert m.minor == minor
    assert m.currency == currency


@given(currencies, st.integers(min_value=0, max_value=10**9), st.data())
def test_parse_amount_accepts_fewer_decimals(currency, major, data):
    exp = EXPONENT[currency]
    k = data.draw(st.integers(min_value=0, max_value=exp), label="digits")
    frac_digits = data.draw(
        st.text(alphabet="0123456789", min_size=k, max_size=k), label="frac"
    )
    text = str(major) if k == 0 else f"{major}.{frac_digits}"
    expected = int(Decimal(text).scaleb(exp))
    m = parse_amount(text, currency)
    assert m == Money(expected, currency)


@given(currencies, nonneg_minor, st.data())
def test_parse_amount_rejects_excess_decimals(currency, minor, data):
    exp = EXPONENT[currency]
    extra = data.draw(st.integers(min_value=1, max_value=4), label="extra digits")
    # Last extra digit is non-zero so the value genuinely needs more precision.
    tail = data.draw(
        st.text(alphabet="0123456789", min_size=extra - 1, max_size=extra - 1),
        label="tail",
    ) + data.draw(st.sampled_from("123456789"), label="last")
    base = format_minor(minor, currency)
    text = f"{base}{tail}" if exp > 0 else f"{base}.{tail}"
    with pytest.raises((ValueError, ArithmeticError)):
        parse_amount(text, currency)


@given(currencies, minor_amounts, minor_amounts)
def test_money_add_same_currency(currency, a, b):
    result = Money(a, currency) + Money(b, currency)
    assert result == Money(a + b, currency)


@given(currencies, minor_amounts, minor_amounts)
def test_money_add_commutative(currency, a, b):
    assert Money(a, currency) + Money(b, currency) == Money(b, currency) + Money(
        a, currency
    )


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------

rates = st.decimals(
    min_value=Decimal("0.000001"),
    max_value=Decimal("100000"),
    places=6,
    allow_nan=False,
    allow_infinity=False,
)


def expected_conversion(m: Money, to: str, rate: Decimal) -> int:
    with localcontext() as ctx:
        ctx.prec = 200
        value = Decimal(m.minor).scaleb(-EXPONENT[m.currency]) * rate
        scaled = value.scaleb(EXPONENT[to])
        return int(scaled.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


@given(money_values(), currencies, rates)
def test_convert_matches_bankers_rounding(m, to, rate):
    result = convert(m, to, rate)
    assert result.currency == to
    assert isinstance(result.minor, int)
    assert result.minor == expected_conversion(m, to, rate)


@given(st.integers(min_value=-(10**9), max_value=10**9))
def test_convert_exact_ties_round_half_even(n):
    # USD n.50 -> JPY at rate 1 is always an exact .5 tie.
    m = Money(n * 100 + 50, "USD")
    result = convert(m, "JPY", Decimal(1))
    lo = n  # floor of n + 0.5
    expected = lo if lo % 2 == 0 else lo + 1
    assert result == Money(expected, "JPY")


@given(money_values())
def test_convert_identity_rate_same_currency(m):
    assert convert(m, m.currency, Decimal(1)) == m


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------


@st.composite
def expense_lines(draw):
    payer = draw(names)
    currency = draw(currencies)
    minor = draw(nonneg_minor)
    participants = draw(st.lists(names, min_size=1, max_size=10, unique=True))
    weights = {
        p: draw(st.integers(min_value=1, max_value=20), label=f"w_{p}")
        for p in participants
    }
    parts = []
    for p in participants:
        w = weights[p]
        if w == 1 and draw(st.booleans(), label=f"omit_{p}"):
            parts.append(p)
        else:
            parts.append(f"{p}*{w}")
    line = f"{payer} paid {format_minor(minor, currency)} {currency} for {','.join(parts)}"
    return line, Expense(payer=payer, amount=Money(minor, currency), weights=weights)


@given(expense_lines())
def test_parse_line_roundtrip(case):
    line, expected = case
    result = parse_line(line)
    assert result.payer == expected.payer
    assert result.amount == expected.amount
    assert result.weights == expected.weights


def test_parse_line_docstring_examples():
    e1 = parse_line("alice paid 12.50 USD for alice,bob,carol")
    assert e1 == Expense("alice", Money(1250, "USD"), {"alice": 1, "bob": 1, "carol": 1})
    e2 = parse_line("bob paid 3000 JPY for alice*2,bob")
    assert e2 == Expense("bob", Money(3000, "JPY"), {"alice": 2, "bob": 1})


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------

weight_lists = st.lists(
    st.integers(min_value=1, max_value=100), min_size=1, max_size=MAX_PARTICIPANTS
)


@given(money_values(), weight_lists)
def test_allocate_sum_is_exact(total, weights):
    shares = allocate(total, weights)
    assert len(shares) == len(weights)
    assert all(s.currency == total.currency for s in shares)
    assert all(isinstance(s.minor, int) for s in shares)
    assert sum(s.minor for s in shares) == total.minor


@given(money_values(), weight_lists)
def test_allocate_equal_weights_differ_by_at_most_one(total, weights):
    shares = allocate(total, weights)
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for group in by_weight.values():
        assert max(group) - min(group) <= 1


@given(
    money_values(minor=st.integers(min_value=-(10**12), max_value=-1)),
    weight_lists,
)
def test_allocate_negative_totals(total, weights):
    shares = allocate(total, weights)
    assert sum(s.minor for s in shares) == total.minor
    by_weight: dict[int, list[int]] = {}
    for w, s in zip(weights, shares):
        by_weight.setdefault(w, []).append(s.minor)
    for group in by_weight.values():
        assert max(group) - min(group) <= 1


@given(
    money_values(),
    st.integers(min_value=1, max_value=100),
    st.integers(min_value=1, max_value=MAX_PARTICIPANTS),
)
def test_allocate_uniform_weights(total, w, n):
    shares = [s.minor for s in allocate(total, [w] * n)]
    assert sum(shares) == total.minor
    assert max(shares) - min(shares) <= 1


@given(money_values(), weight_lists)
def test_allocate_negation_symmetry_of_totals(total, weights):
    pos = allocate(total, weights)
    neg = allocate(Money(-total.minor, total.currency), weights)
    assert sum(s.minor for s in neg) == -sum(s.minor for s in pos)


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------


@st.composite
def zero_sum_balances(draw):
    people = draw(st.lists(names, min_size=1, max_size=MAX_PARTICIPANTS, unique=True))
    amounts = draw(
        st.lists(
            st.integers(min_value=-(10**9), max_value=10**9),
            min_size=len(people) - 1,
            max_size=len(people) - 1,
        )
    )
    amounts.append(-sum(amounts))
    return dict(zip(people, amounts))


def apply_transfers(balances: dict[str, int], transfers: list[Transfer]) -> dict[str, int]:
    result = dict(balances)
    for t in transfers:
        assert t.src in result and t.dst in result
        # src owes (negative net) and pays dst (positive net).
        result[t.src] += t.minor
        result[t.dst] -= t.minor
    return result


@given(zero_sum_balances())
def test_settle_zeroes_everyone(balances):
    transfers = settle(balances)
    final = apply_transfers(balances, transfers)
    assert all(v == 0 for v in final.values()), final


@given(zero_sum_balances())
def test_settle_transfers_positive(balances):
    for t in settle(balances):
        assert isinstance(t.minor, int)
        assert t.minor > 0


@given(zero_sum_balances())
def test_settle_transfer_count_bound(balances):
    transfers = settle(balances)
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)


@given(st.lists(names, min_size=1, max_size=MAX_PARTICIPANTS, unique=True))
def test_settle_all_zero_needs_no_transfers(people):
    assert settle({p: 0 for p in people}) == []


@given(zero_sum_balances())
def test_settle_no_self_transfers(balances):
    assume(any(v != 0 for v in balances.values()))
    for t in settle(balances):
        assert t.src != t.dst
