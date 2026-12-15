"""Ch 13：golden master——把一大片固定輸入的輸出全部記下來，重構前後逐行比對。

用法：python golden.py <tabsplit 副本> <輸出檔>
輸入是確定性的（固定清單 + 固定 seed 的亂數），所以同一份程式每次產生的檔案逐位元組相同。
例外也是「輸出」：記成 raise <例外型別>，這樣「原本會丟例外、重構後不丟」也算行為改變。
"""

import hashlib
import pathlib
import random
import sys
from collections.abc import Callable
from decimal import Decimal

sys.path.insert(0, str(pathlib.Path(sys.argv[1]) / "src"))

from tabsplit.allocate import allocate
from tabsplit.fx import convert
from tabsplit.money import Money, parse_amount
from tabsplit.parse import parse_line
from tabsplit.settle import settle


def outcome(f: Callable[..., object], *args: object) -> str:
    try:
        return repr(f(*args))
    except Exception as e:  # noqa: BLE001 —— golden master 要記錄所有例外
        return f"raise {type(e).__name__}"


def shares(total: int, w: list[int]) -> list[int]:
    return [s.minor for s in allocate(Money(total, "USD"), w)]


def transfers(bal: dict[str, int]) -> list[tuple[str, str, int]]:
    return [(t.src, t.dst, t.minor) for t in settle(bal)]


def weights_of(line: str) -> dict[str, int]:
    return parse_line(line).weights


lines: list[str] = []

# allocate：-30..30 分 × 8 種權重 = 488 行
WEIGHTS = [[1], [1, 1], [1, 1, 1], [2, 1], [1, 2, 3], [1] * 6, [0, 1], [5, 0, 5]]
for total in range(-30, 31):
    for w in WEIGHTS:
        r = outcome(shares, total, w)
        lines.append(f"allocate {total} {w} -> {r}")

# settle：固定 seed 產生 200 組總和為 0 的淨額，2–5 人
rng = random.Random(13)
for _ in range(200):
    n = rng.randint(2, 5)
    vals = [rng.choice([-100, -50, -30, 0, 20, 50, 100]) for _ in range(n - 1)]
    vals.append(-sum(vals))
    bal = {chr(ord("a") + k): v for k, v in enumerate(vals)}
    r = outcome(transfers, bal)
    lines.append(f"settle {bal} -> {r}")

# parse_line：名字前後空白、權重、缺 for 子句
NAMES = ["alice,bob", "alice, bob", "alice*2,bob", " alice ,bob*3", "alice,alice"]
for line in [f"carol paid 10.00 USD for {n}" for n in NAMES] + ["carol paid 10.00 USD"]:
    lines.append(f"parse_line {line!r} -> {outcome(weights_of, line)}")

# parse_amount：多餘小數、特殊數值
for text in ["12.50", "12.345", "-0.01", "1e2", "Infinity", "NaN", "sNaN", "abc"]:
    lines.append(f"parse_amount {text!r} -> {outcome(parse_amount, text, 'USD')}")

# convert：同幣別、整除、需要捨入
for minor, src, dst, rate in [(5, "USD", "USD", "1"), (100, "USD", "EUR", "0.29"), (1, "USD", "JPY", "150"), (1000, "USD", "JPY", "150")]:
    r = outcome(convert, Money(minor, src), dst, Decimal(rate))
    lines.append(f"convert {minor} {src}->{dst} @{rate} -> {r}")

text = "\n".join(lines) + "\n"
pathlib.Path(sys.argv[2]).write_text(text)
print(f"{len(lines)} 行，sha256 {hashlib.sha256(text.encode()).hexdigest()[:16]}")
