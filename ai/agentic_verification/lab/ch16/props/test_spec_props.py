"""Ch 16：把 tabsplit 的 docstring 規格逐條翻成 property。

命名規則：test_<條款>_<模式>_<內容>。條款編號沿用 Ch 1 的 spec_coverage.py（A=allocate、P=parse_amount、
F=fx、S=settle、L=parse_line）；條款後面加 x 的（例如 Lx）表示「原文沒寫，是我們從意圖推出來的假設」。
模式：inv=invariant、rt=round-trip、idem=idempotence、model=model-based、mr=metamorphic、crash=不 crash。
"""

from decimal import ROUND_HALF_EVEN, Decimal, localcontext

from hypothesis import assume, given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import Expense, parse_line
from tabsplit.settle import settle

CUR = st.sampled_from(sorted(EXPONENT))
MINOR = st.integers(-10**6, 10**6)
# 權重的範圍規格沒寫；程式碼要求非負、不全為零、最多 50 人（MAX_PARTICIPANTS）。我們取 1~8 人、每人 0~5。
WEIGHTS = st.lists(st.integers(0, 5), min_size=1, max_size=8).filter(lambda ws: sum(ws) > 0)


# ---------- allocate：A1、A2（A3 = 負數也成立，所以 MINOR 含負數） ----------

@given(MINOR, CUR, WEIGHTS)
def test_A1_inv_sum_preserved(minor, cur, weights):
    """A1 原文：分出去的總和必須剛好等於原金額。"""
    assert sum(s.minor for s in allocate(Money(minor, cur), weights)) == minor


@given(MINOR, CUR, WEIGHTS)
def test_A2_inv_equal_weights_within_1(minor, cur, weights):
    """A2 原文：權重相同的人，拿到的金額最多差 1 個最小單位。"""
    shares = [s.minor for s in allocate(Money(minor, cur), weights)]
    for w in set(weights):
        group = [s for s, wi in zip(shares, weights) if wi == w]
        assert max(group) - min(group) <= 1


@given(MINOR, CUR, WEIGHTS)
def test_A1x_mr_monotone_in_total(minor, cur, weights):
    """推論（規格沒寫）：總額多 1 個單位，沒有人應該少付。follow-up 輸入 = 總額 + 1。"""
    before = allocate(Money(minor, cur), weights)
    after = allocate(Money(minor + 1, cur), weights)
    assert all(a.minor >= b.minor for a, b in zip(after, before))


@given(MINOR, CUR, st.integers(1, 8))
def test_A2x_mr_monotone_equal_weights(minor, cur, n):
    """同一條蛻變關係，只用在「全部同權重」的輸入上。"""
    before = allocate(Money(minor, cur), [1] * n)
    after = allocate(Money(minor + 1, cur), [1] * n)
    assert all(a.minor >= b.minor for a, b in zip(after, before))


# ---------- parse_amount：P1、P2 ----------

DEC_TEXT = st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{0,5})?", fullmatch=True)


@given(MINOR, CUR)
def test_P1_rt_money_text_money(minor, cur):
    """P1 方向的 round-trip：Money -> str -> parse_amount -> 同一個 Money。"""
    m = Money(minor, cur)
    assert parse_amount(str(m).split()[0], cur) == m


@given(DEC_TEXT, CUR)
def test_P2_rt_text_money_text(text, cur):
    """P2 原文：小數位數超過幣別允許的，必須拒絕。翻成 round-trip：要嘛 ValueError，要嘛數值一分不差地回得來。"""
    try:
        m = parse_amount(text, cur)
    except ValueError:
        return
    assert Decimal(str(m).split()[0]) == Decimal(text)


@given(st.decimals().map(str), CUR)
def test_Px_crash_any_decimal_string(text, cur):
    """推論：parse_amount 對「Decimal 認得的任何字串」只會回傳 Money 或丟 ValueError（它自己的錯誤全是 ValueError）。"""
    try:
        parse_amount(text, cur)
    except ValueError:
        pass


@given(st.text(max_size=20), CUR)
def test_Px_crash_any_text(text, cur):
    """同上，但產生器是任意 Unicode 字串。"""
    try:
        parse_amount(text, cur)
    except ValueError:
        pass


# ---------- fx.convert：F1 ----------

RATE = st.integers(1, 10**8).map(lambda n: Decimal(n) / 10000)   # 0.0001 ~ 10000，最多 4 位小數
PAIR = st.tuples(CUR, CUR).filter(lambda p: p[0] != p[1])


def convert_model(minor: int, frm: str, to: str, rate: Decimal) -> int:
    """參考模型：照 F1 原文用 Decimal 算，五成雙捨入。精度設 100 位，保證中間值不被截斷。"""
    with localcontext() as ctx:
        ctx.prec = 100
        exact = Decimal(minor) * rate * Decimal(10) ** (EXPONENT[to] - EXPONENT[frm])
        return int(exact.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


@given(MINOR, PAIR, RATE)
def test_F1_model_decimal_half_even(minor, pair, rate):
    """F1 原文：結果四捨六入五成雙到目標幣別的最小單位。和 Decimal 參考模型逐一比對。"""
    frm, to = pair
    assert convert(Money(minor, frm), to, rate) == Money(convert_model(minor, frm, to, rate), to)


@given(MINOR, st.sampled_from(["USD", "JPY"]), RATE)
def test_F1_mr_finer_currency(minor, frm, rate):
    """F1 推出的蛻變關係：同一筆錢、同一個匯率，換成 3 位小數（KWD）和 2 位小數（EUR）。
    兩者都是「捨入到最近」，所以細的結果和粗的結果 x10 最多差半個粗單位 = 5 個細單位。"""
    coarse = convert(Money(minor, frm), "EUR", rate).minor
    fine = convert(Money(minor, frm), "KWD", rate).minor
    assert abs(fine - 10 * coarse) <= 5


@given(MINOR, MINOR, PAIR, RATE)
def test_F1_mr_additive(a, b, pair, rate):
    """SPECS 建議的蛻變關係：分開換再加 vs 加起來再換。三次捨入（a、b、a+b）各差最多 0.5，總差最多 1.5，差是整數所以最多 1。"""
    frm, to = pair
    split = convert(Money(a, frm), to, rate).minor + convert(Money(b, frm), to, rate).minor
    assert abs(split - convert(Money(a + b, frm), to, rate).minor) <= 1


@given(MINOR, CUR)
def test_F2x_rt_same_currency_identity(minor, cur):
    """推論：同幣別、匯率 1，換算應該原封不動回來（而且還是 Money）。"""
    m = Money(minor, cur)
    assert convert(m, cur, Decimal(1)) == m


# ---------- settle：S1、S2、S3 ----------

@st.composite
def balances(draw):
    vals = draw(st.lists(st.integers(-1000, 1000), min_size=1, max_size=6))
    vals.append(-sum(vals))                      # 規格前提：淨額加總為 0
    return {f"p{i}": v for i, v in enumerate(vals)}


@given(balances())
def test_S1_inv_all_zero_after(bal):
    """S1 原文：照轉帳清單轉完之後，每個人的淨額都歸零。"""
    left = dict(bal)
    for t in settle(bal):
        left[t.src] += t.minor
        left[t.dst] -= t.minor
    assert all(v == 0 for v in left.values())


@given(balances())
def test_S2_inv_each_transfer_positive(bal):
    """S2 原文：每筆轉帳金額都大於 0。"""
    assert all(t.minor > 0 for t in settle(bal))


@given(balances())
def test_S3_inv_transfer_count(bal):
    """S3 原文：轉帳筆數不超過「非零淨額人數 - 1」。"""
    nonzero = sum(1 for v in bal.values() if v != 0)
    assert len(settle(bal)) <= max(nonzero - 1, 0)


# ---------- parse_line：L1、L2 ----------

NAME = st.from_regex(r"[a-z]{1,6}", fullmatch=True)


@st.composite
def expenses(draw):
    cur = draw(CUR)
    names = draw(st.lists(NAME, min_size=1, max_size=4, unique=True))
    weights = {n: draw(st.integers(1, 3)) for n in names}
    return Expense(draw(NAME), Money(draw(st.integers(0, 10**6)), cur), weights)


def render(e: Expense, gaps: list[str] | None = None) -> str:
    """Expense -> 一行帳目（L1、L2 的格式）。gaps[i] 是插在第 i 個參與者前面的空白。"""
    parts = [n if w == 1 else f"{n}*{w}" for n, w in e.weights.items()]
    gaps = gaps or [""] * len(parts)
    return f"{e.payer} paid {e.amount} for " + ",".join(g + p for g, p in zip(gaps, parts))


@given(expenses())
def test_L1_rt_expense_text_expense(e):
    """L1、L2 原文的兩個例子推廣成 round-trip：用標準格式印出來再解析，應該得到同一筆 Expense。"""
    assert parse_line(render(e)) == e


@given(expenses())
def test_L1_idem_canonicalize(e):
    """冪等：canon = render ∘ parse_line。canon 兩次和一次結果相同。"""
    once = render(parse_line(render(e, [" "] * len(e.weights))))
    assert render(parse_line(once)) == once


@given(expenses(), st.data())
def test_L1x_mr_whitespace_after_comma(e, data):
    """推論（原文例子沒有空白）：逗號後面多一個空白，不應該變成另一個人。follow-up 輸入 = 隨機在名字前加空白。"""
    gaps = data.draw(st.lists(st.sampled_from(["", " "]), min_size=len(e.weights), max_size=len(e.weights)))
    assert parse_line(render(e, gaps)) == parse_line(render(e))


@given(expenses(), st.data())
def test_L1x_inv_mutated_line_wellformed(e, data):
    """推論：把一行合法帳目隨機刪掉連續幾個字（token）或插入空白後，parse_line 要嘛丟 ValueError，
    要嘛回傳的每個名字都非空、前後沒有空白、權重至少 1。"""
    tokens = render(e).split(" ")
    if data.draw(st.booleans()):
        i = data.draw(st.integers(0, len(tokens) - 1))
        j = data.draw(st.integers(i + 1, len(tokens)))
        line = " ".join(tokens[:i] + tokens[j:])
    else:
        line = render(e)
        k = data.draw(st.integers(0, len(line)))
        line = line[:k] + " " + line[k:]
    try:
        got = parse_line(line)
    except ValueError:
        return
    assert got.payer and got.payer == got.payer.strip()
    assert all(n and n == n.strip() and w >= 1 for n, w in got.weights.items())


@given(st.text(max_size=40))
def test_Lx_crash_any_text(line):
    """推論：任意字串進 parse_line，只會回傳 Expense 或丟 ValueError。"""
    try:
        parse_line(line)
    except ValueError:
        pass
