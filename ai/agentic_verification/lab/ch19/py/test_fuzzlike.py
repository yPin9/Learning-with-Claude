"""用 Hypothesis 當 fuzz 式產生器：一條通用預言，三種產生器。

預言（和 Go/Rust 的 fuzz target 相同）：
  parse_line 只准回傳 Expense 或丟 ValueError；回傳時每個參與者名字非空、前後沒有空白。
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from tabsplit.parse import parse_line

# Python 文件 decimal 模組「Decimal(value)」一節列出的字串文法，逐條翻成 regex（大小寫不分那條省略）：
#   numeric-string ::= [sign] numeric-value | [sign] nan
#   numeric-value  ::= decimal-part [exponent-part] | infinity
#   infinity ::= 'Infinity' | 'Inf'      nan ::= 'NaN' [digits] | 'sNaN' [digits]
# 唯一的刪減：指數最多 4 位數。不設上限時 Hypothesis 會產生 1E999997 這種輸入，
# 單一個例子就跑 26 秒（見 slow_probe.py）。超過 Decimal 指數上限的情形另外由 test_huge_exponent 測。
DECIMAL = r"[+-]?(([0-9]+\.[0-9]*|\.?[0-9]+)([eE][+-]?[0-9]{1,4})?|Inf|Infinity|s?NaN[0-9]*)"
NAME = r"[a-z]{1,5}"
PART = rf"( ?{NAME}(\*[0-9])?)"          # 逗號後可能有一個空白：人類手打時常見
LINE = rf"{NAME} paid {DECIMAL} (USD|JPY)( for {PART}(,{PART})*)?"   # for 子句可有可無


def oracle(line: str) -> None:
    try:
        e = parse_line(line)
    except ValueError:
        return
    for name in e.weights:
        assert name, f"empty participant name in {line!r}"
        assert name == name.strip(), f"participant {name!r} has surrounding whitespace"


@settings(max_examples=2000)
@given(st.text(max_size=60))
def test_random_text(line):
    oracle(line)


@settings(max_examples=2000)
@given(st.text(alphabet="abcdeilnoprsuyDJSUY0123456789.,*+- ", max_size=60))
def test_restricted_alphabet(line):
    oracle(line)


@settings(max_examples=2000)
@given(st.from_regex(LINE, fullmatch=True))
def test_grammar(line):
    oracle(line)


@settings(max_examples=200)
@given(st.from_regex(r"[1-9](\.[0-9]{0,3})?[eE]\+?[1-9][0-9]{6}", fullmatch=True))
def test_huge_exponent(amount):
    """指數至少七位數（>= 1000000）：超過 decimal 預設 context 的 Emax=999999。"""
    oracle(f"a paid {amount} USD for a")
