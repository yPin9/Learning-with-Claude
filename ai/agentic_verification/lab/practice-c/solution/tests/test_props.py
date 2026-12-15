"""練習 C 參考解答：tabsplit 的 docstring 規格逐條翻成 property。

命名：test_<條款>_<模式>_<內容>。條款編號沿用 Ch 1（A=allocate、P=parse_amount、F=fx、S=settle、L=parse_line）；
條款後面加 x 的是「原文沒寫、我們從意圖推出來的」。模式：inv、rt（round-trip）、mr（metamorphic）、crash。
F1 的參考實作差分在 test_diff_fx.py。H1（api.py 的 HTTP 格式）不在本練習範圍。

兩處規格歧義（Ch 16）：property 對兩種讀法都要成立。
  P2「小數位數超過就拒絕」：看數值（"1.000" EUR 收）或看字面（拒絕）都行 -> 判斷式寫成「拒絕，或一分不差」
  F2 同幣別、rate != 1：忽略匯率或照乘都行 -> 同幣別只在 rate == 1 時檢查
"""

from decimal import Decimal

from hypothesis import example, given
from hypothesis import strategies as st

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import Expense, parse_line
from tabsplit.settle import settle

CUR = st.sampled_from(sorted(EXPONENT))
# 金額：一般範圍，加上超過 28 位有效數字（Decimal 預設精度）的大數：Ch 31 找到的洞在那裡
MINOR = st.one_of(st.integers(-10**6, 10**6), st.integers(-10**40, 10**40))
WEIGHTS = st.lists(st.integers(0, 5), min_size=1, max_size=8).filter(lambda ws: sum(ws) > 0)


def fair(shares: list[int], weights: list[int]) -> bool:
    """A2：權重相同的人，金額最多差 1。"""
    for w in set(weights):
        group = [s for s, wi in zip(shares, weights) if wi == w]
        if max(group) - min(group) > 1:
            return False
    return True


# ---------- allocate：A1、A2、A3 ----------

@given(MINOR, CUR, WEIGHTS)
def test_A1_inv_sum_preserved(minor, cur, weights):
    assert sum(s.minor for s in allocate(Money(minor, cur), weights)) == minor


@given(MINOR, CUR, WEIGHTS)
def test_A2_inv_equal_weights_within_1(minor, cur, weights):
    assert fair([s.minor for s in allocate(Money(minor, cur), weights)], weights)


@given(st.integers(-10**6, -1), CUR, WEIGHTS)
def test_A3_inv_negative_total(minor, cur, weights):
    """A3：金額是負的（退款）時，A1、A2 一樣成立。"""
    shares = [s.minor for s in allocate(Money(minor, cur), weights)]
    assert sum(shares) == minor
    assert fair(shares, weights)


# ---------- parse_amount：P1、P2，以及推論 Px ----------

# 一般長度的十進位字串，加上整數部分 29–40 位的長字串（同樣是為了 28 位那個洞）
DEC_TEXT = st.one_of(st.from_regex(r"-?[0-9]{1,6}(\.[0-9]{0,5})?", fullmatch=True),
                     st.from_regex(r"-?[1-9][0-9]{28,39}\.[0-9]{1,5}", fullmatch=True))


@given(MINOR, CUR)
def test_P1_rt_money_text_money(minor, cur):
    """P1：Money -> 文字 -> parse_amount -> 同一個 Money。"""
    m = Money(minor, cur)
    assert parse_amount(str(m).split()[0], cur) == m


@given(DEC_TEXT, CUR)
def test_P2_rt_text_money_text(text, cur):
    """P2：要嘛 ValueError，要嘛數值一分不差地回得來（兩種讀法都滿足這個析取）。"""
    try:
        m = parse_amount(text, cur)
    except ValueError:
        return
    assert Decimal(str(m).split()[0]) == Decimal(text)


@given(st.decimals().map(str), CUR)
def test_Px_crash_decimal_strings(text, cur):
    """推論：parse_amount 只會回傳 Money 或丟 ValueError（它自己的錯誤都是 ValueError）。"""
    try:
        parse_amount(text, cur)
    except ValueError:
        pass


def test_Px_inv_range_limit_boundary():
    """我們自己加的範圍限定（money.MAX_MINOR_DIGITS = 4300 位）的邊界：剛好 4300 位收、4301 位拒絕。
    規格沒寫這條，是修 B8／DoS 時做的決定；決定了就要有測試釘住它。"""
    assert len(str(parse_amount("9" * 4298, "USD").minor)) == 4300
    try:
        parse_amount("1" + "0" * 4298, "USD")
    except ValueError:
        return
    raise AssertionError("4301 位的金額應該被拒絕")


# ---------- fx.convert：F1（另見 test_diff_fx.py）、F2 ----------

PAIR = st.tuples(CUR, CUR).filter(lambda p: p[0] != p[1])
RATE = st.integers(1, 10**8).map(lambda n: Decimal(n) / 10000)   # 0.0001 ~ 10000，最多 4 位小數
# 參考實作只保證 100 位以內（Ch 20），蛻變關係沒有這個限制，所以這裡放到 120 位
FX_MINOR = st.one_of(st.integers(-10**6, 10**6), st.integers(-10**120, 10**120))


@given(FX_MINOR, st.sampled_from(["USD", "JPY"]), RATE)
def test_F1_mr_finer_currency(minor, frm, rate):
    """F1 推出的蛻變關係（Ch 16）：KWD（3 位）和 EUR（2 位）都是捨入到最近，細的結果和粗的 x10 最多差 5。"""
    coarse = convert(Money(minor, frm), "EUR", rate).minor
    fine = convert(Money(minor, frm), "KWD", rate).minor
    assert abs(fine - 10 * coarse) <= 5


@given(PAIR, st.integers(0, 10**6), st.sampled_from([1, -1]))
def test_F1_inv_ties_go_to_even(pair, k, sign):
    """F1 的「五成雙」本身：構造剛好落在 k + 0.5 的輸入，結果必須是兩個鄰居裡的偶數。
    隨機的匯率幾乎不會剛好落在 .5 上，所以平手要自己造：1 單位來源幣別 x 匯率 (2k+1)/2 個目標最小單位。"""
    frm, to = pair
    rate = (Decimal(2 * k + 1) / 2).scaleb(-EXPONENT[to])
    got = convert(Money(sign * 10 ** EXPONENT[frm], frm), to, rate).minor
    assert got in (sign * k, sign * (k + 1)) and got % 2 == 0


@given(PAIR, st.integers(1, 10**6))
def test_F2_inv_one_unit_is_rate_units(pair, k):
    """F2：1 單位 m.currency = rate 單位 to。rate 的小數位數不超過目標幣別時，1 單位剛好換到 rate，不必捨入。"""
    frm, to = pair
    rate = Decimal(k).scaleb(-EXPONENT[to])          # k 個目標幣別最小單位
    assert convert(Money(10 ** EXPONENT[frm], frm), to, rate) == Money(k, to)


@given(MINOR, CUR)
def test_F2x_rt_same_currency_rate_1(minor, cur):
    """推論：同幣別、匯率 1，原封不動（而且還是 Money）。rate != 1 是規格歧義，不檢查。"""
    m = Money(minor, cur)
    assert convert(m, cur, Decimal(1)) == m


# ---------- settle：S1、S2、S3 ----------

@st.composite
def balances(draw, lo=-1000, hi=1000, min_size=1):
    vals = draw(st.lists(st.integers(lo, hi), min_size=min_size, max_size=6))
    vals.append(-sum(vals))                       # 規格前提：淨額加總為 0（用建構，不用 filter）
    return {f"p{i}": v for i, v in enumerate(vals)}


def after(bal: dict[str, int]) -> dict[str, int]:
    left = dict(bal)
    for t in settle(bal):
        left[t.src] += t.minor
        left[t.dst] -= t.minor
    return left


# 寬範圍之外再混一份 -3..3 的小淨額：淨額剛好是 1 的債權人只在小範圍裡常見（mutmut 的 settle #13 靠它才殺得掉）
BALANCES = st.one_of(balances(), balances(lo=-3, hi=3, min_size=3))


@given(BALANCES)
def test_S1_inv_all_zero_after(bal):
    assert all(v == 0 for v in after(bal).values())


# B5 的發作條件是「一個債務人和一個債權人同時歸零」，在 -1000..1000 裡罕見（Ch 15：10/50 個 seed）。
# 兩道保險：@example 把已知的形狀釘死（每次都跑、不靠機率）；第二個測試把範圍縮到 -3..3、至少 4 人。
@given(balances())
@example({"a": 100, "b": -100, "c": 50, "d": -50})
def test_S2_inv_each_transfer_positive(bal):
    assert all(t.minor > 0 for t in settle(bal))


@given(balances(lo=-3, hi=3, min_size=3))
def test_S2_inv_each_transfer_positive_small(bal):
    assert all(t.minor > 0 for t in settle(bal))


@given(BALANCES)
def test_S3_inv_transfer_count(bal):
    nonzero = sum(1 for v in bal.values() if v != 0)
    assert len(settle(bal)) <= max(nonzero - 1, 0)


# ---------- parse_line：L1、L2，以及推論 Lx ----------

NAME = st.from_regex(r"[a-z]{1,6}", fullmatch=True)


@st.composite
def expenses(draw, max_weight=3):
    cur = draw(CUR)
    names = draw(st.lists(NAME, min_size=1, max_size=4, unique=True))
    weights = {n: draw(st.integers(1, max_weight)) for n in names}
    return Expense(draw(NAME), Money(draw(st.integers(0, 10**6)), cur), weights)


def render(e: Expense, gaps: list[str] | None = None) -> str:
    """Expense -> 一行帳目（L1、L2 的格式）。gaps[i] 是插在第 i 個參與者前面的空白。"""
    parts = [n if w == 1 else f"{n}*{w}" for n, w in e.weights.items()]
    gaps = gaps or [""] * len(parts)
    return f"{e.payer} paid {e.amount} for " + ",".join(g + p for g, p in zip(gaps, parts))


@given(expenses(max_weight=1))
def test_L1_rt_expense_text_expense(e):
    """L1：照 docstring 的格式印出來再解析，得到同一筆 Expense（權重都是 1）。"""
    assert parse_line(render(e)) == e


@given(expenses(max_weight=9))
def test_L2_rt_weights(e):
    """L2：*N 表示權重 N。"""
    assert parse_line(render(e)).weights == e.weights


@given(expenses(), st.data())
def test_L1x_mr_whitespace_after_comma(e, data):
    """推論：逗號後面多一個空白，不應該變成另一個人。"""
    gaps = data.draw(st.lists(st.sampled_from(["", " "]), min_size=len(e.weights), max_size=len(e.weights)))
    assert parse_line(render(e, gaps)) == parse_line(render(e))


@given(expenses(), st.data())
def test_L1x_inv_mutated_line_wellformed(e, data):
    """推論（Ch 16）：合法帳目隨機刪掉連續幾個字或插入空白後，要嘛 ValueError，要嘛每個名字非空、無前後空白。"""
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


# Ch 19 的文法產生器（指數最多 4 位，避免 1E999997 那種慢輸入）
DECIMAL = r"[+-]?(([0-9]+\.[0-9]*|\.?[0-9]+)([eE][+-]?[0-9]{1,4})?|Inf|Infinity|s?NaN[0-9]*)"
PART = r"( ?[a-z]{1,5}(\*[0-9])?)"
LINE = rf"[a-z]{{1,5}} paid {DECIMAL} (USD|JPY)( for {PART}(,{PART})*)?"


@given(st.from_regex(LINE, fullmatch=True))
def test_Lx_crash_grammar(line):
    """推論（Ch 19 的 fuzz 式預言）：只准回傳 Expense 或丟 ValueError；回傳時名字非空、無前後空白。"""
    try:
        e = parse_line(line)
    except ValueError:
        return
    assert all(n and n == n.strip() for n in e.weights)
