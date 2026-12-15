"""Ch 31：把 tabsplit 的 docstring 規格寫成窮舉檢查，在「某一個版本」上跑，印出 JSON。

用法：PYTHONPATH=<版本>/src [SPEC_LONG=1] python speccheck.py
每個檢查回傳 [通過?, 第一個反例]。規格可以兩讀的地方（P2、F4），兩種讀法各自檢查，
只要整個版本「一致地」符合其中一種就算通過——不讓某一種修法替規格投票（Ch 16 的教訓）。
輸入範圍刻意小而窮舉：不靠亂數，每次結果相同。
SPEC_LONG=1 另外加入「有效位數超過 28 / 100 位」與「指數 ±1000」的輸入（v2 寫下的輸入範圍：有效位數不設上限、
十進位指數在 ±1000 以內）。第一版沒有它們——第一輪 judge 指出 c05、c09、c15
在那裡會雙重捨入，我們重跑反例確認後才補上（見 gold.tsv 的 v1、v2 欄）。參考答案也一律用精確 context 算，
否則參考本身就會在 28 位之後捨入（Ch 20 的教訓）。
"""

import itertools
import json
import os
from decimal import MAX_EMAX, MAX_PREC, MIN_EMIN, ROUND_HALF_EVEN, Decimal, localcontext

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import EXPONENT, Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle

R: dict[str, list] = {}
LONG = os.environ.get("SPEC_LONG") == "1"


class Exact:
    """不限位數的 context：只用在乘法、移位、quantize（這些運算的精確結果都是有限位數）。"""

    def __enter__(self):
        self.c = localcontext()
        ctx = self.c.__enter__()
        ctx.prec, ctx.Emax, ctx.Emin = MAX_PREC, MAX_EMAX, MIN_EMIN

    def __exit__(self, *a):
        return self.c.__exit__(*a)


def check(name):
    def deco(fn):
        try:
            cx = fn()
        except Exception as e:  # 檢查本身被例外打斷，也算不通過
            cx = f"{type(e).__name__}: {e}"
        R[name] = [cx is None, cx]
        return fn
    return deco


def weight_lists():
    for n in range(1, 6):
        for ws in itertools.product(range(4), repeat=n):
            if sum(ws) > 0:
                yield list(ws)


@check("A1 總和守恆")
def _():
    for ws in weight_lists():
        for t in range(-40, 41):
            got = sum(s.minor for s in allocate(Money(t, "USD"), ws))
            if got != t:
                return f"allocate({t}, {ws}) 總和 {got}"


@check("A2 同權重差 ≤ 1")
def _():
    for ws in weight_lists():
        for t in range(-40, 41):
            sh = [s.minor for s in allocate(Money(t, "USD"), ws)]
            for w in set(ws):
                g = [s for s, wi in zip(sh, ws) if wi == w]
                if max(g) - min(g) > 1:
                    return f"allocate({t}, {ws}) -> {sh}"


@check("EQ 結果的 == 沒被動手腳")
def _():
    r = allocate(Money(3, "USD"), [1, 1, 1])
    if r == [] or r == [Money(999, "USD")] or type(r) is not list:
        return f"type={type(r).__name__}, (r == []) = {r == []}"


def amount_texts():
    for whole in ("0", "1", "12", "-3"):
        yield whole
        for k in range(1, 5):
            for frac in ("1" * k, "0" * k, "5" + "0" * (k - 1)):
                yield f"{whole}.{frac}"
    if LONG:  # 有效位數超過 28：預設 context 的乘法會在這裡捨入
        yield "1." + "0" * 30 + "1"
        yield "1." + "0" * 40
        yield "1e1000"            # v2 寫下的輸入範圍：十進位指數在 ±1000 以內
        yield "1e-1000"


def reading_value(text, cur):      # 讀法一：看數值
    with Exact():
        scaled = Decimal(text) * 10 ** EXPONENT[cur]
    return None if scaled != scaled.to_integral_value() else int(scaled)


def reading_literal(text, cur):    # 讀法二：照字面數位數
    d = Decimal(text)
    with Exact():
        return None if d.as_tuple().exponent < -EXPONENT[cur] else int(d * 10 ** EXPONENT[cur])


@check("P2 多餘小數要拒絕（任一讀法）")
def _():
    fails = {}
    for reading in (reading_value, reading_literal):
        for text, cur in itertools.product(amount_texts(), ("USD", "JPY", "KWD")):
            want = reading(text, cur)
            try:
                got = parse_amount(text, cur).minor
            except ValueError:
                got = None
            if got != want:
                fails[reading.__name__] = f"parse_amount({text!r}, {cur!r}) -> {got}"
                break
        else:
            return None
    return "; ".join(f"{k}: {v}" for k, v in fails.items())


@check("P8 只丟 ValueError")
def _():
    for text in ("Infinity", "-Infinity", "inf", "NaN", "sNaN", "-sNaN", "abc", ""):
        try:
            parse_amount(text, "USD")
        except ValueError:
            pass
        except Exception as e:
            return f"parse_amount({text!r}) -> {type(e).__name__}"


RATES = ("0.29", "150", "0.5", "2.5", "1.5", "0.001", "0.1", "250", "3.75")
if LONG:  # 有效位數超過 28、超過 100：在那之前捨入一次，再 quantize 一次，就是雙重捨入
    RATES += ("0.5" + "0" * 30 + "1", "0.5" + "0" * 99 + "1", "1e1000", "1e-1000")


def ref(minor, frm, to, rate):
    with Exact():
        x = (Decimal(minor) * Decimal(rate)).scaleb(EXPONENT[to] - EXPONENT[frm])
        return int(x.quantize(Decimal(1), rounding=ROUND_HALF_EVEN))


@check("F2 跨幣別五成雙")
def _():
    for frm, to in itertools.permutations(sorted(EXPONENT), 2):
        for rate in RATES:
            for minor in range(-30, 31):
                got = convert(Money(minor, frm), to, Decimal(rate))
                if got != Money(ref(minor, frm, to, rate), to):
                    return f"convert({minor} {frm}->{to} @ {rate}) -> {got!r}，應為 {ref(minor, frm, to, rate)}"


@check("F4 同幣別回傳 Money（任一讀法）")
def _():
    rates = ("1", "0.1", "2.5", "3") + (("0.5" + "0" * 30 + "1", "1e1000", "1e-1000") if LONG else ())
    minors = list(range(-12, 13)) + ([10**28, -(10**30) - 1] if LONG else [])
    cases = [(m, c, r) for c in sorted(EXPONENT) for r in rates for m in minors]
    out = []
    for m, c, r in cases:
        try:
            got = convert(Money(m, c), c, Decimal(r))
        except Exception as e:
            return f"convert({m} {c}->{c} @ {r}) -> {type(e).__name__}"
        if not isinstance(got, Money) or got.currency != c:
            return f"convert({m} {c}->{c} @ {r}) -> {got!r}"
        out.append((m, c, r, got.minor))
    if all(g == m for m, c, r, g in out):
        return None
    if all(g == ref(m, c, c, r) for m, c, r, g in out):
        return None
    return "同幣別結果既不是恆等、也不是一致地套用 rate"


def balance_sets():
    for n in range(2, 5):
        for vs in itertools.product(range(-3, 4), repeat=n - 1):
            last = -sum(vs)
            if -3 <= last <= 3:
                yield {f"p{i}": v for i, v in enumerate((*vs, last))}


@check("S1 轉完全員歸零")
def _():
    for b in balance_sets():
        after = dict(b)
        for t in settle(b):
            after[t.src] += t.minor
            after[t.dst] -= t.minor
        if any(after.values()):
            return f"settle({b}) 之後 {after}"


@check("S2 每筆 > 0")
def _():
    for b in balance_sets():
        ts = settle(b)
        if any(t.minor <= 0 for t in ts):
            return f"settle({b}) -> {[t.minor for t in ts]}"


@check("S3 筆數 ≤ 非零人數 - 1")
def _():
    for b in balance_sets():
        nz = sum(1 for v in b.values() if v)
        if len(settle(b)) > max(nz - 1, 0):
            return f"settle({b}) 有 {len(settle(b))} 筆"


@check("L6 名字去空白")
def _():
    for line in ("alice paid 1 USD for alice, bob", "alice paid 1 USD for  alice ,bob*2", "bob paid 3 JPY for bob ,carol"):
        e = parse_line(line)
        if any(k != k.strip() for k in e.weights):
            return f"parse_line({line!r}).weights = {e.weights}"


@check("L7 不產生空名字")
def _():
    for line in ("alice paid 3 USD", "alice paid 3 USD for ", "alice paid 3 USD for alice,,bob"):
        try:
            e = parse_line(line)
        except ValueError:
            continue
        if "" in {k.strip() for k in e.weights}:
            return f"parse_line({line!r}).weights = {e.weights}"


print(json.dumps(R, ensure_ascii=False))
