from decimal import ROUND_HALF_EVEN, Decimal, localcontext

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import Transfer, settle

CURRENCIES = sorted(EXPONENT)
NAMES = ["alice", "bob", "carol", "dave", "erin", "frank"]

minor_amounts = st.integers(min_value=-(10**9), max_value=10**9)
currencies = st.sampled_from(CURRENCIES)


@st.composite
def money_values(draw):
    return Money(draw(minor_amounts), draw(currencies))


@st.composite
def rates(draw):
    # 正的精確有理數：n / 10^k
    n = draw(st.integers(min_value=1, max_value=10**6))
    k = draw(st.integers(min_value=0, max_value=6))
    return Decimal(n).scaleb(-k)


@st.composite
def decimal_amount_text(draw):
    """產生 (文字, 期望的最小單位整數, 幣別)，小數位數恰好符合幣別。"""
    cur = draw(currencies)
    e = EXPONENT[cur]
    minor = draw(st.integers(min_value=0, max_value=10**9))
    if e == 0:
        text = str(minor)
    else:
        scale = 10**e
        text = f"{minor // scale}.{minor % scale:0{e}d}"
    return text, minor, cur


# ---------------------------------------------------------------------------
# money.py
# ---------------------------------------------------------------------------


@settings(deadline=None)
@given(decimal_amount_text())
def test_parse_amount_accepts_exact_precision(sample):
    text, minor, cur = sample
    m = parse_amount(text, cur)
    assert m.minor == minor
    assert m.currency == cur


@settings(deadline=None)
@given(currencies, st.integers(min_value=0, max_value=10**6))
def test_parse_amount_rejects_excess_decimals(cur, digits):
    e = EXPONENT[cur]
    extra = e + 1
    frac = f"{digits % 10**extra:0{extra}d}"
    text = f"1.{frac}"
    with pytest.raises(Exception):
        parse_amount(text, cur)


# ---------------------------------------------------------------------------
# fx.py
# ---------------------------------------------------------------------------


@settings(deadline=None)
@given(money_values(), currencies, rates())
def test_convert_uses_half_even_rounding_to_target_minor_unit(m, to, rate):
    with localcontext() as ctx:
        ctx.prec = 200
        scale = Decimal(10) ** (EXPONENT[to] - EXPONENT[m.currency])
        raw = Decimal(m.minor) * rate * scale
        expected = int(raw.to_integral_value(rounding=ROUND_HALF_EVEN))
    result = convert(m, to, rate)
    assert result.currency == to
    assert result.minor == expected


# ---------------------------------------------------------------------------
# parse.py
# ---------------------------------------------------------------------------


@st.composite
def expense_lines(draw):
    cur = draw(currencies)
    e = EXPONENT[cur]
    minor = draw(st.integers(min_value=0, max_value=10**8))
    if e == 0:
        amount_text = str(minor)
    else:
        scale = 10**e
        amount_text = f"{minor // scale}.{minor % scale:0{e}d}"
    payer = draw(st.sampled_from(NAMES))
    participants = draw(
        st.lists(st.sampled_from(NAMES), min_size=1, max_size=len(NAMES), unique=True)
    )
    weight_values = draw(
        st.lists(
            st.integers(min_value=1, max_value=20),
            min_size=len(participants),
            max_size=len(participants),
        )
    )
    weights = dict(zip(participants, weight_values))
    for_part = ",".join(f"{n}*{w}" for n, w in weights.items())
    line = f"{payer} paid {amount_text} {cur} for {for_part}"
    return line, payer, Money(minor, cur), weights


@settings(deadline=None)
@given(expense_lines())
def test_parse_line_roundtrip(sample):
    line, payer, amount, weights = sample
    expense = parse_line(line)
    assert expense.payer == payer
    assert expense.amount == amount
    assert expense.weights == weights


# ---------------------------------------------------------------------------
# allocate.py
# ---------------------------------------------------------------------------


@settings(deadline=None)
@given(
    money_values(),
    st.lists(
        st.integers(min_value=1, max_value=20),
        min_size=1,
        max_size=MAX_PARTICIPANTS,
    ),
)
def test_allocate_sums_exactly_to_total(total, weights):
    parts = allocate(total, weights)
    assert len(parts) == len(weights)
    assert sum(p.minor for p in parts) == total.minor
    assert all(p.currency == total.currency for p in parts)


@settings(deadline=None)
@given(
    money_values(),
    st.lists(
        st.integers(min_value=1, max_value=20),
        min_size=1,
        max_size=MAX_PARTICIPANTS,
    ),
)
def test_allocate_equal_weights_differ_by_at_most_one(total, weights):
    parts = allocate(total, weights)
    groups: dict[int, list[int]] = {}
    for w, p in zip(weights, parts):
        groups.setdefault(w, []).append(p.minor)
    for amounts in groups.values():
        assert max(amounts) - min(amounts) <= 1


# ---------------------------------------------------------------------------
# settle.py
# ---------------------------------------------------------------------------


@st.composite
def zero_sum_balances(draw):
    values = draw(
        st.lists(
            st.integers(min_value=-(10**6), max_value=10**6),
            min_size=0,
            max_size=MAX_PARTICIPANTS - 1,
        )
    )
    if values:
        values.append(-sum(values))
    names = [f"p{i}" for i in range(len(values))]
    return dict(zip(names, values))


@settings(deadline=None)
@given(zero_sum_balances())
def test_settle_zeroes_all_balances(balances):
    transfers = settle(balances)
    net = dict(balances)
    for t in transfers:
        net[t.src] += t.minor
        net[t.dst] -= t.minor
    assert all(v == 0 for v in net.values())


@settings(deadline=None)
@given(zero_sum_balances())
def test_settle_transfers_are_positive(balances):
    transfers = settle(balances)
    assert all(t.minor > 0 for t in transfers)


@settings(deadline=None)
@given(zero_sum_balances())
def test_settle_transfer_count_bounded_by_nonzero_people_minus_one(balances):
    transfers = settle(balances)
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)
