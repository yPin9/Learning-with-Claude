import pytest
from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from hypothesis import assume, given, settings, strategies as st

from tabsplit.allocate import allocate
from tabsplit.api import MAX_PARTICIPANTS
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

CURRENCIES = sorted(EXPONENT)
currency_st = st.sampled_from(CURRENCIES)

# 最小單位的非負整數（金額上限放寬，但仍在合理範圍內）
minor_st = st.integers(min_value=0, max_value=10**12)

# 正的精確 Decimal 匯率，例如 0.0001 ~ 10000.0000
rate_st = st.integers(min_value=1, max_value=10**8).map(lambda n: Decimal(n).scaleb(-4))

# 名字：小寫英文字母，避開行內關鍵字
name_st = st.from_regex(r"[a-z]{1,8}", fullmatch=True).filter(
    lambda s: s not in {"paid", "for"}
)


def format_major(minor: int, exp: int) -> str:
    """把最小單位整數格式化成十進位字串，例如 (1250, 2) -> '12.50'。"""
    if exp == 0:
        return str(minor)
    return f"{minor // 10**exp}.{minor % 10**exp:0{exp}d}"


# ---------------------------------------------------------------------------
# money.parse_amount
# ---------------------------------------------------------------------------

@settings(deadline=None)
@given(minor_st, currency_st)
def test_parse_amount_roundtrip(minor, cur):
    """合法的十進位字串應解析為對應的最小單位整數。"""
    text = format_major(minor, EXPONENT[cur])
    assert parse_amount(text, cur) == Money(minor, cur)


@settings(deadline=None)
@given(currency_st, st.integers(min_value=1, max_value=3))
def test_parse_amount_rejects_extra_decimals(cur, extra):
    """小數位數超過幣別允許的，必須拒絕。"""
    exp = EXPONENT[cur]
    text = f"1.{'0' * (exp + extra)}"
    with pytest.raises((ValueError, ArithmeticError)):
        parse_amount(text, cur)


# ---------------------------------------------------------------------------
# fx.convert
# ---------------------------------------------------------------------------

@settings(deadline=None)
@given(minor_st, currency_st, currency_st, rate_st)
def test_convert_rounds_half_even_to_target_minor_unit(minor, src, dst, rate):
    """1 單位 src = rate 單位 dst，結果以 ROUND_HALF_EVEN 量化到 dst 的最小單位。"""
    out = convert(Money(minor, src), dst, rate)

    # minor(src) / 10^e_src 為主單位，乘 rate 後再乘 10^e_dst
    scale = Decimal(10) ** (EXPONENT[dst] - EXPONENT[src])
    with localcontext() as ctx:
        ctx.prec = 100
        exact = Decimal(minor) * rate * scale
        expected = int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))

    assert out == Money(expected, dst)
    assert out.currency == dst


@settings(deadline=None)
@given(minor_st, currency_st)
def test_convert_identity_rate_same_currency(minor, cur):
    """同幣別、匯率 1 時金額不變。"""
    m = Money(minor, cur)
    assert convert(m, cur, Decimal(1)) == m


# ---------------------------------------------------------------------------
# parse.parse_line
# ---------------------------------------------------------------------------

@settings(deadline=None)
@given(
    name_st,
    minor_st,
    currency_st,
    st.lists(
        st.tuples(name_st, st.integers(min_value=1, max_value=9)),
        min_size=1,
        max_size=8,
        unique_by=lambda t: t[0],
    ),
)
def test_parse_line_roundtrip(payer, minor, cur, parts):
    """依格式組出的帳目行，應解析回原本的付款人、金額、幣別與權重。"""
    amt = format_major(minor, EXPONENT[cur])
    participants = ",".join(f"{n}*{w}" for n, w in parts)
    line = f"{payer} paid {amt} {cur} for {participants}"

    expense = parse_line(line)

    assert expense.payer == payer
    assert expense.amount == Money(minor, cur)
    assert expense.weights == dict(parts)


# ---------------------------------------------------------------------------
# allocate.allocate
# ---------------------------------------------------------------------------

total_st = st.integers(min_value=-(10**12), max_value=10**12)
weights_st = st.lists(
    st.integers(min_value=1, max_value=1000),
    min_size=1,
    max_size=MAX_PARTICIPANTS,
)
# 權重範圍很小，讓「相同權重」的情況經常出現
small_weights_st = st.lists(
    st.integers(min_value=1, max_value=4),
    min_size=1,
    max_size=MAX_PARTICIPANTS,
)


@settings(deadline=None)
@given(total_st, currency_st, weights_st)
def test_allocate_sums_exactly_to_total(total, cur, weights):
    """分出去的總和必須剛好等於原金額，且份數與權重數一致（含負數金額）。"""
    parts = allocate(Money(total, cur), weights)

    assert len(parts) == len(weights)
    assert sum(p.minor for p in parts) == total
    assert all(p.currency == cur for p in parts)


@settings(deadline=None)
@given(total_st, currency_st, small_weights_st)
def test_allocate_equal_weights_differ_by_at_most_one(total, cur, weights):
    """權重相同的人，拿到的金額最多差 1 個最小單位。"""
    parts = allocate(Money(total, cur), weights)

    groups: dict[int, list[int]] = {}
    for w, p in zip(weights, parts):
        groups.setdefault(w, []).append(p.minor)

    for vals in groups.values():
        assert max(vals) - min(vals) <= 1


# ---------------------------------------------------------------------------
# settle.settle
# ---------------------------------------------------------------------------

@settings(deadline=None)
@given(
    st.lists(
        st.integers(min_value=-(10**6), max_value=10**6),
        min_size=0,
        max_size=MAX_PARTICIPANTS - 1,
    )
)
def test_settle_properties(values):
    """淨額總和為零時：轉帳後全部歸零、每筆金額 > 0、筆數 ≤ 非零人數 - 1。"""
    # 補上一個人使淨額總和為零；總人數不超過 MAX_PARTICIPANTS
    nets = values + [-sum(values)]
    balances = {f"p{i}": v for i, v in enumerate(nets)}

    transfers = settle(balances)

    # 1. 照轉帳清單轉完後，每個人淨額歸零
    after = dict(balances)
    for t in transfers:
        assert t.src in balances
        assert t.dst in balances
        # src 是欠錢的人（淨額為負），付款後淨額往零靠近
        after[t.src] += t.minor
        after[t.dst] -= t.minor
    assert all(v == 0 for v in after.values())

    # 2. 每筆轉帳金額都大於 0
    assert all(t.minor > 0 for t in transfers)

    # 3. 轉帳筆數不超過「非零淨額人數 - 1」
    #    若所有人淨額都為零，規格的上限為 -1，此時解讀為不需要任何轉帳（上限 0）
    nonzero = sum(1 for v in balances.values() if v != 0)
    assert len(transfers) <= max(nonzero - 1, 0)
